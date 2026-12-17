"""El catálogo cerrado: carga las herramientas, las vigila y restringe lo que dice el modelo.

- `load_catalog(dir)`: cada subcarpeta con `manifest.toml` es una herramienta.
- `forbidden_problems(...)`: lo que NUNCA puede hacer una herramienta (CLAUDE.md, decisión 24):
  cambiar el origen del sistema o la confianza en las firmas, ni ejecutar texto arbitrario.
- `response_schema(catalog)`: el JSON Schema que se pasa a llama.cpp para que el modelo SOLO
  pueda responder con una llamada válida a una herramienta del catálogo, o con texto.
- `parse_call(text, catalog)`: lee la respuesta del modelo como DATOS (JSON), nunca la ejecuta,
  y la valida contra el manifiesto.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .manifest import ManifestError, json_schema_for, load_manifest, validate_arguments
from .tool import Tool, ToolError, load_tool_module

RESPOND = "responder"  # respuesta de texto: no ejecuta nada
CALL_KEYS = {"herramienta", "argumentos"}
MAX_RESPONSE = 20_000  # caracteres: una respuesta más larga se rechaza sin leerla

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
        options.append(
            {
                "type": "object",
                "description": tool.manifest.description,
                "properties": {
                    "herramienta": {"const": tool.name},
                    "argumentos": json_schema_for(tool.manifest),
                },
                "required": ["herramienta", "argumentos"],
                "additionalProperties": False,
            }
        )
    return {"oneOf": options}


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
    errors = validate_arguments(tool.manifest, args)
    if errors:
        raise CallError(errors)
    return Call(tool=tool, arguments=dict(args))
