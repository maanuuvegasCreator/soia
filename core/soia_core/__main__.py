"""Línea de órdenes del agente (por ahora, utilidades del catálogo).

    python -m soia_core comprobar [--herramientas DIR]   # valida el catálogo (lo usa el CI)
    python -m soia_core esquema   [--herramientas DIR]   # JSON Schema para llama.cpp
    python -m soia_core hardware                         # detector de hardware (JSON)
    python -m soia_core modelo [--catalogo F]            # qué nivel de modelo cabe (JSON)
    python -m soia_core perfil [--aplicar DIR]           # perfil del equipo (fase 5, JSON)
    python -m soia_core agente [--socket S] [--motor M]  # daemon del agente (socket Unix)
    python -m soia_core preguntar "texto" [--socket S]   # cliente de prueba del daemon
    python -m soia_core confirmar|cancelar|deshacer ID   # fase 4: lo mismo que los botones
    python -m soia_core historial [--borrar]             # historial de acciones del asistente
    python -m soia_core automatizaciones [...]           # rutinas programadas del asistente
    python -m soia_core instalador                       # soia-instalador.service (Flatpak)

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
    modelo = sub.add_parser("modelo", help="qué nivel de modelo cabe en este equipo (JSON)")
    modelo.add_argument("--catalogo", type=Path, default=None, help="modelos.toml")
    perfil = sub.add_parser("perfil", help="perfil del equipo según su hardware (JSON)")
    perfil.add_argument("--aplicar", type=Path, default=None, help="escribe el perfil en DIR")
    perfil.add_argument("--forzar", type=Path, default=None, help=argparse.SUPPRESS)
    agente = sub.add_parser("agente", help="arranca el daemon del agente")
    agente.add_argument("--socket", type=Path, default=None, help="socket del agente")
    agente.add_argument("--motor", type=Path, default=None, help="socket de llama-server")
    agente.add_argument("--herramientas", type=Path, default=DEFAULT_TOOLS)
    preguntar = sub.add_parser("preguntar", help="envía una petición al daemon (pruebas)")
    preguntar.add_argument("texto")
    preguntar.add_argument("--socket", type=Path, default=None)
    for name, help_text in (
        ("confirmar", "confirma una acción pendiente (id)"),
        ("cancelar", "descarta una acción pendiente (id)"),
        ("deshacer", "deshace una acción del historial (id)"),
    ):
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("id")
        cmd.add_argument("--socket", type=Path, default=None)
    historial = sub.add_parser("historial", help="muestra (o borra) el historial de acciones")
    historial.add_argument("--borrar", action="store_true")
    historial.add_argument("--socket", type=Path, default=None)
    autos = sub.add_parser("automatizaciones", help="gestiona las automatizaciones locales")
    auto_group = autos.add_mutually_exclusive_group()
    auto_group.add_argument("--activar", metavar="ID", help="activa una automatización")
    auto_group.add_argument("--pausar", metavar="ID", help="pausa una automatización")
    auto_group.add_argument("--ejecutar", metavar="ID", help="ejecuta una automatización ahora")
    auto_group.add_argument("--borrar", metavar="ID", help="borra una automatización")
    auto_group.add_argument("--borrar-todas", action="store_true", help="borra todas las rutinas")
    autos.add_argument("--socket", type=Path, default=None)
    sub.add_parser("instalador", help="instalador de Flatpak (lo arranca su socket de systemd)")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser.parse_args(argv)
    if args.command == "hardware":
        print(json.dumps(detect(args.raiz).to_dict(), ensure_ascii=False, indent=2))
        return 0
    if args.command == "modelo":
        from .models import DEFAULT_CATALOG, ModelCatalogError, load_tiers, select

        try:
            tiers = load_tiers(args.catalogo or DEFAULT_CATALOG)
        except ModelCatalogError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(select(detect(), tiers).to_dict(), ensure_ascii=False, indent=2))
        return 0
    if args.command == "perfil":
        from .profile import OVERRIDE_FILE, ProfileError, apply, decide, read_override

        try:
            profile = decide(detect(), read_override(args.forzar or OVERRIDE_FILE))
        except ProfileError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        if args.aplicar is not None:
            apply(profile, args.aplicar)
        print(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2))
        return 0
    if args.command in ("confirmar", "cancelar", "deshacer", "historial", "automatizaciones"):
        from .daemon import ACTION_TIMEOUT, default_socket, send

        message: dict[str, object]
        if args.command == "historial":
            message = {"borrar_historial": True} if args.borrar else {"historial": True}
        elif args.command == "automatizaciones":
            if args.activar:
                message = {"activar_automatizacion": args.activar}
            elif args.pausar:
                message = {"pausar_automatizacion": args.pausar}
            elif args.ejecutar:
                message = {"ejecutar_automatizacion": args.ejecutar}
            elif args.borrar:
                message = {"borrar_automatizacion": args.borrar}
            elif args.borrar_todas:
                message = {"borrar_automatizaciones": True}
            else:
                message = {"automatizaciones": True}
        else:
            message = {args.command: args.id}
        slow = args.command in ("confirmar", "deshacer")
        reply = send(args.socket or default_socket(), message, ACTION_TIMEOUT if slow else 330.0)
        print(json.dumps(reply, ensure_ascii=False, indent=2))
        return 0 if reply.get("error") is None else 1
    if args.command == "instalador":
        from .installer import InstallerError, listener_from_systemd
        from .installer import serve as serve_installer

        try:
            listener = listener_from_systemd()
        except InstallerError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        serve_installer(listener)
        return 0
    if args.command == "preguntar":
        from .daemon import ask, default_socket

        reply = ask(args.socket or default_socket(), args.texto)
        print(json.dumps(reply, ensure_ascii=False, indent=2))
        return 0 if reply.get("error") is None else 1
    catalog = _load(args.herramientas)
    if catalog is None:
        return 1
    if args.command == "agente":
        from .agent import Agent
        from .daemon import default_socket, serve
        from .llm import DEFAULT_SOCKET, LlamaClient

        path = args.socket or default_socket()
        print(f"Agente escuchando en {path} (motor: {args.motor or DEFAULT_SOCKET}).", flush=True)
        serve(Agent(catalog, LlamaClient(args.motor or DEFAULT_SOCKET)), path)
        return 0
    if args.command == "esquema":
        print(json.dumps(response_schema(catalog), ensure_ascii=False, indent=2))
        return 0
    names = ", ".join(catalog.names) or "ninguna todavía"
    print(f"OK: catálogo válido ({len(catalog.tools)} herramientas: {names}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
