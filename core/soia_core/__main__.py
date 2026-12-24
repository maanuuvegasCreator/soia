"""Línea de órdenes del agente (por ahora, utilidades del catálogo).

    python -m soia_core comprobar [--herramientas DIR]   # valida el catálogo (lo usa el CI)
    python -m soia_core esquema   [--herramientas DIR]   # JSON Schema para llama.cpp
    python -m soia_core hardware                         # detector de hardware (JSON)
    python -m soia_core modelo [--catalogo F]            # qué nivel de modelo cabe (JSON)
    python -m soia_core perfil [--aplicar DIR]           # perfil del equipo (fase 5, JSON)
    python -m soia_core voz [--catalogo F]               # qué voz cabe (JSON)
    python -m soia_core decir "texto" [--salida F.wav]   # lo dice en voz alta (o a un WAV)
    python -m soia_core escucha [--catalogo F]           # qué modelo de escucha cabe (JSON)
    python -m soia_core escuchar [--archivo F]           # graba y escribe lo que se dice
    python -m soia_core agente [--socket S] [--motor M]  # daemon del agente (socket Unix)
    python -m soia_core evaluar [--motor M] [--json]     # ¿elige bien la herramienta? (nota)
    python -m soia_core comparar ANTES DESPUES           # dos notas de evaluar --json
    python -m soia_core preguntar "texto" [--socket S]   # cliente de prueba del daemon
    python -m soia_core confirmar|cancelar|deshacer ID   # fase 4: lo mismo que los botones
    python -m soia_core historial [--borrar]             # historial de acciones del asistente
    python -m soia_core instalador                       # soia-instalador.service (Flatpak)
    python -m soia_core busqueda estado|borrar           # índice de la búsqueda de documentos
    python -m soia_core busqueda anadir|quitar CARPETA   # carpetas en las que busca
    python -m soia_core busqueda modelo [--catalogo F]   # qué modelo de búsqueda cabe (JSON)
    python -m soia_core privacidad                       # quién usa la red y si la IA está aislada

Se ejecuta desde la carpeta core/ (o con PYTHONPATH=core).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .catalog import Catalog, CatalogError, load_catalog, response_schema
from .hardware import detect
from .manifest import LEVELS

DEFAULT_TOOLS = Path(__file__).resolve().parents[2] / "tools"


def _load(directory: Path) -> Catalog | None:
    try:
        return load_catalog(directory)
    except CatalogError as exc:
        print(f"ERROR: el catálogo de {directory} no es válido:", file=sys.stderr)
        for error in exc.errors:
            print(f"  - {error}", file=sys.stderr)
        return None


def _seconds(value: str) -> float:
    seconds = float(value)
    if not 1 <= seconds <= 120:
        raise argparse.ArgumentTypeError("entre 1 y 120 segundos")
    return seconds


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
    voz = sub.add_parser("voz", help="qué voz cabe en este equipo (JSON)")
    voz.add_argument("--catalogo", type=Path, default=None, help="voz.toml")
    decir = sub.add_parser("decir", help="lee un texto en voz alta (- o nada: entrada estándar)")
    decir.add_argument("texto", nargs="*")
    decir.add_argument("--socket", type=Path, default=None, help="socket del servicio de voz")
    decir.add_argument("--catalogo", type=Path, default=None, help="voz.toml")
    decir.add_argument("--salida", type=Path, default=None, help="guardar en un WAV")
    decir.add_argument(
        "--texto", dest="texto_solo", action="store_true", help="solo mostrar lo que diría"
    )
    escucha = sub.add_parser("escucha", help="qué modelo de escucha cabe en este equipo (JSON)")
    escucha.add_argument("--catalogo", type=Path, default=None, help="escucha.toml")
    escuchar = sub.add_parser("escuchar", help="graba el micrófono y escribe lo que se dice")
    escuchar.add_argument("--archivo", type=Path, default=None, help="transcribir un audio")
    escuchar.add_argument("--fuente", default=None, help="micrófono (nodo de PipeWire)")
    escuchar.add_argument(
        "--segundos", type=_seconds, default=30.0, help="máximo de grabación (1-120)"
    )
    escuchar.add_argument("--socket", type=Path, default=None, help="socket del servicio")
    escuchar.add_argument("--catalogo", type=Path, default=None, help="escucha.toml")
    agente = sub.add_parser("agente", help="arranca el daemon del agente")
    agente.add_argument("--socket", type=Path, default=None, help="socket del agente")
    agente.add_argument("--motor", type=Path, default=None, help="socket de llama-server")
    agente.add_argument("--herramientas", type=Path, default=DEFAULT_TOOLS)
    evaluar = sub.add_parser(
        "evaluar", help="¿elige bien el modelo la herramienta? (no ejecuta nada)"
    )
    evaluar.add_argument("--motor", type=Path, default=None, help="socket de llama-server")
    evaluar.add_argument("--herramientas", type=Path, default=DEFAULT_TOOLS)
    evaluar.add_argument("--casos", type=Path, default=None, help="evaluacion.toml")
    evaluar.add_argument(
        "--nivel", choices=LEVELS, default=None, help="el del modelo (el instalado si no se dice)"
    )
    evaluar.add_argument("--json", action="store_true", help="resultado completo en JSON")
    evaluar.add_argument(
        "--anterior",
        type=Path,
        default=None,
        help="otro resultado con el mismo motor: lo que el modelo ve igual no se repite",
    )
    comparar = sub.add_parser(
        "comparar", help="compara dos resultados de «evaluar --json»; 1 si el cambio empeora"
    )
    comparar.add_argument("antes", type=Path)
    comparar.add_argument("despues", type=Path)
    comparar.add_argument("--titulo", default="Acierto", help="p. ej. el nombre del modelo")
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
    sub.add_parser("instalador", help="instalador de Flatpak (lo arranca su socket de systemd)")
    sub.add_parser("privacidad", help="quién usa la red y si la IA está aislada (JSON)")
    busqueda = sub.add_parser(
        "busqueda", help="búsqueda de documentos: ver o borrar el índice, o qué modelo cabe"
    )
    busqueda.add_argument("accion", choices=["estado", "borrar", "modelo", "anadir", "quitar"])
    busqueda.add_argument("carpeta", nargs="?", default=None, help="para anadir o quitar")
    busqueda.add_argument("--catalogo", type=Path, default=None, help="busqueda.toml")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser.parse_args(argv)
    if args.command == "hardware":
        print(json.dumps(detect(args.raiz).to_dict(), ensure_ascii=False, indent=2))
        return 0
    if args.command == "comparar":
        from .evaluation import compare_command

        return compare_command(args.antes, args.despues, args.titulo)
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
    if args.command in ("confirmar", "cancelar", "deshacer", "historial"):
        from .daemon import ACTION_TIMEOUT, REPLY_TIMEOUT, default_socket, send

        message: dict[str, object]
        if args.command == "historial":
            message = {"borrar_historial": True} if args.borrar else {"historial": True}
        else:
            message = {args.command: args.id}
        slow = args.command in ("confirmar", "deshacer")
        reply = send(
            args.socket or default_socket(), message, ACTION_TIMEOUT if slow else REPLY_TIMEOUT
        )
        print(json.dumps(reply, ensure_ascii=False, indent=2))
        return 0 if reply.get("error") is None else 1
    if args.command == "busqueda" and args.accion == "modelo":
        from .search_model import DEFAULT_CATALOG as SEARCH_CATALOG
        from .search_model import SearchModelError
        from .search_model import choose as choose_search

        try:
            selection = choose_search(detect(), args.catalogo or SEARCH_CATALOG)
        except SearchModelError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(selection.to_dict(), ensure_ascii=False, indent=2))
        return 0
    if args.command == "busqueda":
        from .search import SearchError, command

        try:
            done = command(args.accion, folder=args.carpeta)
            print(json.dumps(done, ensure_ascii=False, indent=2))
        except SearchError as exc:
            print(f"No se puede: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.command in ("voz", "decir"):
        from .voice import voice_command

        return voice_command(args)
    if args.command in ("escucha", "escuchar"):
        from .listen import listen_command

        return listen_command(args)
    if args.command == "privacidad":
        from .privacy import report

        print(json.dumps(report(), ensure_ascii=False, indent=2))
        return 0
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
        from .models import installed_level

        path = args.socket or default_socket()
        print(f"Agente escuchando en {path} (motor: {args.motor or DEFAULT_SOCKET}).", flush=True)
        engine = LlamaClient(args.motor or DEFAULT_SOCKET)
        serve(Agent(catalog, engine, level=installed_level), path)
        return 0
    if args.command == "esquema":
        print(json.dumps(response_schema(catalog), ensure_ascii=False, indent=2))
        return 0
    from .evaluation import CASES_FILE, EvaluationError, load_cases, uncovered_tools

    if args.command == "evaluar":
        from .evaluation import evaluate_command
        from .llm import DEFAULT_SOCKET, LlamaClient
        from .models import installed_level

        model = LlamaClient(args.motor or DEFAULT_SOCKET, temperature=0.0)
        cases_path = args.casos or args.herramientas / CASES_FILE
        level = args.nivel or installed_level()
        return evaluate_command(catalog, cases_path, model, args.json, level, args.anterior)
    names = ", ".join(catalog.names) or "ninguna todavía"
    print(f"OK: catálogo válido ({len(catalog.tools)} herramientas: {names}).")
    cases_path = args.herramientas / CASES_FILE
    if catalog.tools and cases_path.is_file():
        try:
            cases = load_cases(cases_path, catalog)
        except EvaluationError as exc:
            print(f"ERROR: {cases_path} no es válido:", file=sys.stderr)
            for error in exc.errors:
                print(f"  - {error}", file=sys.stderr)
            return 1
        missing = uncovered_tools(cases, catalog)
        if missing:
            print(f"ERROR: sin casos en {CASES_FILE}: {', '.join(missing)}.", file=sys.stderr)
            return 1
        print(f"OK: {len(cases)} casos de la prueba de elección de herramientas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
