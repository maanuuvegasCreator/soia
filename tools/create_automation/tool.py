"""create_automation: crear una rutina local con herramientas del catálogo (f6-automatizaciones).

Nivel `usuario`: solo se guarda si la persona la confirma, y se puede deshacer (borrando la
rutina). Valida contra el `manifest.toml` de la herramienta destino que exista, sea segura
(leer o usuario reversible) y sus argumentos cumplan el esquema.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from pathlib import Path

from soia_core.automations import (
    Automations,
    check_manifest_automatable,
    schedule_text,
    validate_schedule,
)
from soia_core.manifest import ArgType, Manifest, ManifestError, load_manifest, validate_arguments
from soia_core.tool import Outcome, Plan


def _tools_dir() -> Path:
    custom = os.environ.get("SOIA_TOOLS_DIR")
    if custom:
        return Path(custom)
    return Path(__file__).resolve().parents[1]


def _load_target_manifest(tool_name: str) -> Manifest:
    tools_dir = _tools_dir()
    if "/" in tool_name or "\\" in tool_name or ".." in tool_name:
        raise ValueError(f"nombre de herramienta no válido: «{tool_name}»")
    manifest_path = tools_dir / tool_name / "manifest.toml"
    if not manifest_path.is_file():
        raise ValueError(f"la herramienta «{tool_name}» no existe en el catálogo")
    try:
        return load_manifest(manifest_path)
    except ManifestError as exc:
        raise ValueError(f"el manifiesto de «{tool_name}» no es válido: {exc}") from exc


def _coerce_value(manifest: Manifest, key: str, raw_value: str) -> object:
    spec = manifest.argument(key)
    if spec is None or spec.type is ArgType.TEXT:
        return raw_value
    low = raw_value.lower()
    if spec.type is ArgType.BOOLEAN:
        if low in ("true", "si", "sí", "1"):
            return True
        if low in ("false", "no", "0"):
            return False
        return raw_value
    if spec.type is ArgType.INTEGER:
        try:
            return int(raw_value)
        except ValueError:
            return raw_value
    try:
        return float(raw_value)
    except ValueError:
        return raw_value


def _parse_tool_args(raw: object, manifest: Manifest) -> dict[str, object]:
    """Acepta tanto pares `clave=valor` (evita escapes JSON en modelos pequeños) como JSON."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return {}
    if not isinstance(raw, str):
        raise ValueError("«argumentos» debe ser texto")
    text = raw.strip()
    if text.startswith("{"):
        try:
            parsed = json.loads(text)
        except ValueError as exc:
            raise ValueError(f"«argumentos» no es JSON válido ({exc})") from exc
        if not isinstance(parsed, dict):
            raise ValueError(
                '«argumentos» debe ser pares clave=valor o un objeto JSON (p. ej. "modo=oscuro")'
            )
        return parsed
    result: dict[str, object] = {}
    for part in text.split(","):
        piece = part.strip()
        if not piece:
            continue
        if "=" not in piece:
            raise ValueError(
                f"formato de argumentos no válido («{piece}»); usa clave=valor (p. ej. modo=oscuro)"
            )
        key, val = piece.split("=", 1)
        clean_key = key.strip()
        clean_val = val.strip().strip('"').strip("'")
        result[clean_key] = _coerce_value(manifest, clean_key, clean_val)
    return result


def _validated_inputs(
    args: Mapping[str, object],
) -> tuple[str, Manifest, dict[str, object], str, str | None, str | None]:
    name = " ".join(str(args["nombre"]).split())
    if not name:
        raise ValueError("el nombre de la automatización no puede estar vacío")
    tool_name = str(args["herramienta"]).strip()
    manifest = _load_target_manifest(tool_name)
    check_manifest_automatable(manifest)
    tool_args = _parse_tool_args(args.get("argumentos"), manifest)
    arg_errors = validate_arguments(manifest, tool_args)
    if arg_errors:
        raise ValueError("; ".join(arg_errors))
    day = str(args["dia"]) if args.get("dia") is not None else None
    time_of_day = str(args["hora"]) if args.get("hora") is not None else None
    freq, clean_day, clean_time = validate_schedule(str(args["frecuencia"]), day, time_of_day)
    return name, manifest, tool_args, freq, clean_day, clean_time


def plan(args: Mapping[str, object]) -> Plan:
    name, manifest, tool_args, freq, day, time_of_day = _validated_inputs(args)
    when = schedule_text(freq, day, time_of_day)
    args_text = json.dumps(tool_args, ensure_ascii=False) if tool_args else "sin argumentos"
    return Plan(
        summary=f"Crear la automatización «{name}» ({when}).",
        changes=(
            f"Ejecutará la herramienta {manifest.name} ({args_text}).",
            "Se guarda solo en este equipo y puedes pausarla, borrarla o deshacer cada ejecución.",
        ),
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    name, manifest, tool_args, freq, day, time_of_day = _validated_inputs(args)
    item = Automations().add(
        name=name,
        tool=manifest.name,
        arguments=tool_args,
        frequency=freq,
        day=day,
        time_of_day=time_of_day,
        manifest=manifest,
    )
    return Outcome(result={"automatizacion": item.public()}, undo_data={"id": item.id})


def undo(undo_data: Mapping[str, object]) -> None:
    Automations().remove(str(undo_data["id"]))
