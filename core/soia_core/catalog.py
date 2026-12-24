"""El catálogo cerrado: carga las herramientas, las vigila y restringe lo que dice el modelo.

- `load_catalog(dir)`: cada subcarpeta con `manifest.toml` es una herramienta.
- `forbidden_problems(...)`: lo que NUNCA puede hacer una herramienta (CLAUDE.md, decisión 24):
  cambiar el origen del sistema o la confianza en las firmas, ni ejecutar texto arbitrario.
- `response_schema(catalog)`: el JSON Schema que se pasa a llama.cpp para que el modelo SOLO
  pueda responder con una llamada válida a una herramienta del catálogo, o con texto.
- `repeatable(tool)`: qué herramientas pueden ir dentro de otra que las repite (las rutinas).
- `shortcut_call(request, catalog)`: la llamada de una petición tan clara que no hace falta
  preguntarle al modelo (los `[[atajos]]` de los manifiestos).
- `parse_call(text, catalog)`: lee la respuesta del modelo como DATOS (JSON), nunca la ejecuta,
  y la valida contra el manifiesto.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from itertools import product
from pathlib import Path

from .manifest import (
    LEVELS,
    ArgType,
    Manifest,
    ManifestError,
    Permission,
    json_schema_for,
    load_manifest,
    validate_arguments,
)
from .phrases import Words, split
from .tool import ArgumentError, Tool, ToolError, load_tool_module

RESPOND = "responder"  # respuesta de texto: no ejecuta nada
MAX_RESPONSE = 20_000  # caracteres: una respuesta más larga se rechaza sin leerla
MAX_NAME = 48  # caracteres del nombre de una herramienta (como NAME_PATTERN del manifiesto)
NO_ARGUMENTS: dict[str, object] = {
    "type": "object",
    "properties": {},
    "required": [],
    "additionalProperties": False,
}
# Herramientas que no tienen sentido (o no deben) repetirse solas.
NOT_REPEATABLE = frozenset(
    {
        "create_routine",
        "create_reminder",
        "delete_routine",
        "remember_preference",
        "remember_expression",
        "add_search_folder",
        "remove_search_folder",
        "move_files",
        "rename_file",
    }
)

# Lo que no puede aparecer en ninguna herramienta (código ni manifiesto). Es una red de
# seguridad del repositorio, no la frontera de seguridad: esa la ponen el catálogo cerrado,
# la validación y los permisos de systemd.
FORBIDDEN = [
    (re.compile(r"bootc\W+(switch|rebase)|rpm-ostree\W+rebase"), "cambiar el origen del sistema"),
    (re.compile(r"policy\.json|registries\.d|/etc/pki/containers"), "tocar la confianza en firmas"),
    (re.compile(r"shell\s*=\s*True"), "ejecutar a través de un shell"),
    (re.compile(r"\bos\.(system|popen)\s*\("), "ejecutar a través de un shell"),
    (re.compile(r"(?<![\w.])(eval|exec)\s*\("), "ejecutar texto como código"),
]


# Marcas de la plantilla de chat que un modelo pequeño cuela a veces en un argumento.
TEMPLATE_MARKS = ("<think>", "</think>", "<|im_")


class CatalogError(Exception):
    def __init__(self, errors: list[str]) -> None:
        super().__init__("\n".join(errors))
        self.errors = errors


@dataclass(frozen=True)
class Catalog:
    tools: tuple[Tool, ...]

    def get(self, name: str) -> Tool | None:
        return next((t for t in self.tools if t.name == name), None)

    @property
    def names(self) -> list[str]:
        return [t.name for t in self.tools]

    def for_level(self, level: str | None) -> Catalog:
        """Las herramientas que se le ofrecen a un modelo de ese nivel (decisión 67). Sin saber
        cuál es, todas."""
        if level not in LEVELS:
            return self
        fits = LEVELS.index(level)
        return Catalog(tuple(t for t in self.tools if LEVELS.index(t.manifest.min_level) <= fits))


@dataclass(frozen=True)
class Call:
    """Una respuesta del modelo ya validada. `tool` es None si solo responde con texto."""

    tool: Tool | None
    arguments: dict[str, object] = field(default_factory=dict)
    text: str | None = None


class CallError(Exception):
    """La respuesta del modelo no es una llamada válida (no se ejecuta nada)."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


def forbidden_problems(path: Path) -> list[str]:
    problems = []
    for name in ("tool.py", "manifest.toml"):
        file = path / name
        if not file.is_file():
            continue
        text = file.read_text(encoding="utf-8")
        for pattern, what in FORBIDDEN:
            if pattern.search(text):
                problems.append(f"{file}: prohibido {what} («{pattern.pattern}»).")
    return problems


def load_catalog(directory: Path) -> Catalog:
    """Carga y valida todas las herramientas. Si alguna falla, no se carga ninguna."""
    errors: list[str] = []
    tools: list[Tool] = []
    if not directory.is_dir():
        raise CatalogError([f"{directory}: no existe."])
    for path in sorted(p for p in directory.iterdir() if (p / "manifest.toml").is_file()):
        problems = forbidden_problems(path)
        if problems:
            errors += problems
            continue
        try:
            manifest = load_manifest(path / "manifest.toml")
        except ManifestError as exc:
            errors += exc.errors
            continue
        if manifest.name == RESPOND:
            errors.append(f"{path}: «{RESPOND}» está reservado para las respuestas de texto.")
            continue
        try:
            tools.append(load_tool_module(manifest, path))
        except ToolError as exc:
            errors.append(str(exc))
    names = [t.name for t in tools]
    errors += [
        f"herramienta repetida: «{n}»." for n in sorted({n for n in names if names.count(n) > 1})
    ]
    if errors:
        raise CatalogError(errors)
    return Catalog(tuple(tools))


def repeatable(tool: Tool) -> bool:
    """Si puede ir en una rutina: un cambio de la persona, reversible y sin red."""
    manifest = tool.manifest
    return (
        tool.name not in NOT_REPEATABLE
        and manifest.permission is Permission.USER
        and manifest.reversible
        and not manifest.network
    )


def argument_schemas(manifest: Manifest, catalog: Catalog) -> list[dict[str, object]]:
    """Los JSON Schema de los argumentos: uno normalmente, o uno por combinación.

    La gramática de llama.cpp no sabe decir «si es cada mes, hace falta qué día» ni «los
    argumentos son los de la herramienta elegida». Por eso hay una alternativa por cada
    herramienta que se puede repetir y por cada valor del que depende otro argumento: en cada
    una, lo que hace falta es obligatorio y nada más cabe.

    Y otra con un nombre libre y sin argumentos, que nunca se ejecuta: si no es una de esas
    herramientas, la rechaza `plan()`. Sin ella, el modelo tenía que elegir una de las que hay
    aunque ninguna sirviera («apaga el ordenador cada noche» → modo batería); así dice la que le
    falta, recibe el motivo y contesta que no puede.
    """
    choices: list[list[dict[str, object]]] = []
    conditions = {a.only_if for a in manifest.arguments if a.only_if is not None}
    for spec in manifest.arguments:
        if spec.type is ArgType.TOOL:
            nested = [a.name for a in manifest.arguments if a.of == spec.name]
            tools: list[dict[str, object]] = []
            for tool in filter(repeatable, catalog.tools):
                # Una por cada forma de llamarla («volume» con porcentaje o sin él).
                tools += [
                    {spec.name: {"const": tool.name}, **dict.fromkeys(nested, own)}
                    for own in argument_schemas(tool.manifest, catalog)
                ]
            free_name = {"type": "string", "maxLength": MAX_NAME}
            tools.append({spec.name: free_name, **dict.fromkeys(nested, NO_ARGUMENTS)})
            choices.append(tools)
        elif values := [o for o in spec.options if (spec.name, o) in conditions]:
            schemas: list[dict[str, object]] = [{spec.name: {"const": v}} for v in values]
            rest = [o for o in spec.options if o not in values]  # de estos no depende nada
            if rest:
                schemas.insert(0, {spec.name: {"enum": rest}})
            choices.append(schemas)
    return [
        json_schema_for(manifest, {k: v for part in parts for k, v in part.items()})
        for parts in product(*choices)
    ]


def response_schema(catalog: Catalog) -> dict[str, object]:
    """JSON Schema de lo único que puede contestar el modelo (llama.cpp lo hace gramática).

    Una sola clave: `{"responder": "texto"}` o `{"<herramienta>": {argumentos}}`. En un equipo
    sin GPU cada ficha de más se nota (decisión 58): así la respuesta empieza unas 9 antes que
    con `{"herramienta": …, "argumentos": …}`.
    """
    options: list[dict[str, object]] = [
        {
            "type": "object",
            "properties": {RESPOND: {"type": "string", "maxLength": 4000}},
            "required": [RESPOND],
            "additionalProperties": False,
        }
    ]
    for tool in catalog.tools:
        options += [
            {
                "type": "object",
                "description": tool.manifest.description,
                "properties": {tool.name: arguments},
                "required": [tool.name],
                "additionalProperties": False,
            }
            for arguments in argument_schemas(tool.manifest, catalog)
        ]
    return {"oneOf": options}


def call_errors(tool: Tool, arguments: Mapping[str, object], catalog: Catalog) -> list[str]:
    """Errores de los argumentos de una llamada, también los de la herramienta que repite."""
    errors = validate_arguments(tool.manifest, dict(arguments))
    for spec in tool.manifest.arguments:
        nested = arguments.get(spec.name)
        if spec.of is None or spec.of not in arguments or not isinstance(nested, dict):
            continue  # lo que falta o no es un objeto ya está entre los errores
        name = arguments.get(spec.of)
        inner = catalog.get(name) if isinstance(name, str) else None
        # Si no existe o no se puede repetir, lo rechaza `plan()` (routines.check_call) con el
        # motivo, que es lo que el modelo necesita para contestar que no puede.
        if inner is not None and repeatable(inner):
            errors += [f"«{spec.name}»: {e}" for e in validate_arguments(inner.manifest, nested)]
    return errors


def _understood(tool: Tool, request: str, words: Words, free: bool) -> dict[str, object] | None:
    found = tool.manifest.understand(words, free)
    if found is None and free and tool.understand is not None:
        try:
            return tool.understand(request)
        except (ArgumentError, OSError):  # nombra algo que no existe: que lo explique el modelo
            return None
    return found


def shortcut_call(request: str, catalog: Catalog) -> Call | None:
    """La llamada que pide la petición, si es una de las frases del catálogo (decisión 72). Pasa la
    misma validación que las del modelo. Si dos herramientas la entienden, o algún argumento no
    vale («el volumen al 300»), None: que lo decida el modelo."""
    words = split(request)
    if words is None:
        return None
    for free in (False, True):  # lo exacto manda sobre lo que lleva un texto cualquiera
        found = [
            (tool, arguments)
            for tool in catalog.tools
            if (arguments := _understood(tool, request, words, free)) is not None
        ]
        if found:
            valid = len(found) == 1 and not call_errors(*found[0], catalog)
            return Call(*found[0]) if valid else None
    return None


def _reject_constant(value: str) -> object:
    raise ValueError(f"valor no válido: {value}")


def parse_call(text: str, catalog: Catalog) -> Call:
    """Lee la respuesta del modelo como datos y la valida. Nunca la ejecuta."""
    if len(text) > MAX_RESPONSE:
        raise CallError([f"respuesta demasiado larga ({len(text)} caracteres)."])
    try:
        data = json.loads(text, parse_constant=_reject_constant)
    except ValueError as exc:
        raise CallError([f"no es JSON válido ({exc})."]) from exc
    if not isinstance(data, dict) or len(data) != 1:
        raise CallError(["debe ser un objeto con una sola clave: «responder» o una herramienta."])
    ((name, args),) = data.items()
    if name == RESPOND:
        if not isinstance(args, str):
            raise CallError(["«responder» lleva un texto."])
        return Call(tool=None, text=args)
    tool = catalog.get(name)
    if tool is None:
        raise CallError([f"«{name}» no es una herramienta del catálogo."])
    if not isinstance(args, dict):
        raise CallError([f"los argumentos de «{name}» deben ser un objeto."])
    if any(mark in text for mark in TEMPLATE_MARKS):
        raise CallError(["un argumento lleva marcas internas del modelo; si es opcional, quítalo."])
    errors = call_errors(tool, args, catalog)
    if errors:
        raise CallError(errors)
    return Call(tool=tool, arguments=dict(args))
