"""Línea de órdenes del agente (por ahora, utilidades del catálogo).

    python -m soia_core comprobar [--herramientas DIR]   # valida el catálogo (lo usa el CI)
    python -m soia_core esquema   [--herramientas DIR]   # JSON Schema para llama.cpp
    python -m soia_core hardware                         # detector de hardware (JSON)

Se ejecuta desde la carpeta core/ (o con PYTHONPATH=core).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .catalog import Catalog, CatalogError, load_catalog, response_schema
from .hardware import detect

DEFAULT_TOOLS = Path(__file__).resolve().parents[2] / "tools"


def _load(directory: Path) -> Catalog | None:
    try:
        return load_catalog(directory)
    except CatalogError as exc:
        print(f"ERROR: el catálogo de {directory} no es válido:", file=sys.stderr)
        for error in exc.errors:
            print(f"  - {error}", file=sys.stderr)
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="soia_core", description="Agente de S.O.I.A.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("comprobar", "valida el catálogo de herramientas"),
        ("esquema", "imprime el JSON Schema de las respuestas del modelo"),
    ):
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("--herramientas", type=Path, default=DEFAULT_TOOLS)
    hardware = sub.add_parser("hardware", help="qué tiene el equipo, en JSON (sin identificadores)")
    hardware.add_argument("--raiz", type=Path, default=Path("/"), help=argparse.SUPPRESS)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser.parse_args(argv)
    if args.command == "hardware":
        print(json.dumps(detect(args.raiz).to_dict(), ensure_ascii=False, indent=2))
        return 0
    catalog = _load(args.herramientas)
    if catalog is None:
        return 1
    if args.command == "esquema":
        print(json.dumps(response_schema(catalog), ensure_ascii=False, indent=2))
        return 0
    names = ", ".join(catalog.names) or "ninguna todavía"
    print(f"OK: catálogo válido ({len(catalog.tools)} herramientas: {names}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
