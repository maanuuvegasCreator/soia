"""El catálogo cerrado: carga las herramientas, las vigila y restringe lo que dice el modelo.

- `load_catalog(dir)`: cada subcarpeta con `manifest.toml` es una herramienta.
- `forbidden_problems(...)`: lo que NUNCA puede hacer una herramienta (CLAUDE.md, decisión 24):
  cambiar el origen del sistema o la confianza en las firmas, ni ejecutar texto arbitrario.
- `response_schema(catalog)`: el JSON Schema que se pasa a llama.cpp para que el modelo SOLO
  pueda responder con una llamada válida a una herramienta del catálogo, o con texto.
- `repeatable(tool)`: qué herramientas pueden ir dentro de otra que las repite (las rutinas).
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
    ArgType,
    Manifest,
    ManifestError,
    Permission,
    json_schema_for,
    load_manifest,
    validate_arguments,
)
from .tool import Tool, ToolError, load_tool_module

RESPOND = "responder"  # respuesta de texto: no ejecuta nada
CALL_KEYS = {"herramienta", "argumentos"}
MAX_RESPONSE = 20_000  # caracteres: una respuesta más larga se rechaza sin leerla
# Herramientas que no tienen sentido (o no deben) repetirse solas.
NOT_REPEATABLE = frozenset(
    {"create_routine", "delete_routine", "remember_preference", "remember_expression"}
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
    """
    choices: list[list[dict[str, object]]] = []
    conditions = {a.only_if for a in manifest.arguments if a.only_if is not None}
    for spec in manifest.arguments:
        if spec.type is ArgType.TOOL:
            nested = [a.name for a in manifest.arguments if a.of == spec.name]
            choices.append(
                [
                    {spec.name: {"const": t.name}}
                    | {name: json_schema_for(t.manifest) for name in nested}
                    for t in catalog.tools
                    if repeatable(t)
                ]
            )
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
    """JSON Schema de lo único que puede contestar el modelo (llama.cpp lo hace gramática)."""
    options: list[dict[str, object]] = [
        {
            "type": "object",
            "properties": {
                "herramienta": {"const": RESPOND},
                "argumentos": {
                    "type": "object",
                    "properties": {"texto": {"type": "string", "maxLength": 4000}},
                    "required": ["texto"],
                    "additionalProperties": False,
                },
            },
            "required": ["herramienta", "argumentos"],
            "additionalProperties": False,
        }
    ]
    for tool in catalog.tools:
        options += [
            {
                "type": "object",
                "description": tool.manifest.description,
                "properties": {"herramienta": {"const": tool.name}, "argumentos": arguments},
                "required": ["herramienta", "argumentos"],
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
        if inner is None or not repeatable(inner):
            errors.append(f"«{spec.of}»: «{name}» no es una herramienta que se pueda repetir.")
        else:
            errors += [f"«{spec.name}»: {e}" for e in validate_arguments(inner.manifest, nested)]
    return errors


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
    if not isinstance(data, dict) or set(data) != CALL_KEYS:
        raise CallError(["debe ser un objeto con exactamente «herramienta» y «argumentos»."])
    name, args = data["herramienta"], data["argumentos"]
    if not isinstance(args, dict):
        raise CallError(["«argumentos» debe ser un objeto."])
    if name == RESPOND:
        texto = args.get("texto")
        if set(args) != {"texto"} or not isinstance(texto, str):
            raise CallError(["«responder» lleva solo «texto» (una cadena)."])
        return Call(tool=None, text=texto)
    tool = catalog.get(name) if isinstance(name, str) else None
    if tool is None:
        raise CallError([f"«{name}» no es una herramienta del catálogo."])
    errors = call_errors(tool, args, catalog)
    if errors:
        raise CallError(errors)
    return Call(tool=tool, arguments=dict(args))
