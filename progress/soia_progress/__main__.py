"""Línea de órdenes del generador de la página de progreso.

    python -m soia_progress check                 # valida roadmap.yml
    python -m soia_progress build --out ../site   # valida y genera el sitio

Se ejecuta desde la carpeta progress/ (o con PYTHONPATH=progress).
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import shutil
import sys
from pathlib import Path

from .model import (
    Roadmap,
    RoadmapError,
    display_percent,
    load_roadmap,
    project_percent,
    warnings_for,
)
from .render import BuildStatus, PageData, render_page
from .sources import completion_commits, detect_repo, latest_build, recent_commits

PACKAGE_DIR = Path(__file__).resolve().parent
PROGRESS_DIR = PACKAGE_DIR.parent
DEFAULT_ROADMAP = PROGRESS_DIR / "roadmap.yml"
STATIC_FILES = ("style.css", "favicon.svg")


def _load(path: Path) -> Roadmap | None:
    """Carga y valida roadmap.yml; si no es válido, muestra los errores y devuelve None."""
    try:
        roadmap = load_roadmap(path)
    except FileNotFoundError:
        print(f"ERROR: no existe {path}", file=sys.stderr)
        return None
    except RoadmapError as exc:
        print(f"ERROR: {path} no es válido:", file=sys.stderr)
        for error in exc.errors:
            print(f"  - {error}", file=sys.stderr)
        return None
    for warning in warnings_for(roadmap):
        print(f"AVISO: {warning}", file=sys.stderr)
    return roadmap


def cmd_check(args: argparse.Namespace) -> int:
    path: Path = args.roadmap
    roadmap = _load(path)
    if roadmap is None:
        return 1
    total = display_percent(project_percent(roadmap))
    print(f"OK: {path} es válido ({len(roadmap.phases)} fases, progreso total {total} %).")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    path: Path = args.roadmap
    roadmap = _load(path)
    if roadmap is None:
        return 1

    repo_dir: Path = args.repo_dir
    repo = detect_repo(repo_dir, args.repo)

    build: BuildStatus | None = None
    if args.workflow:
        if args.offline:
            build = BuildStatus(args.build_label, None, "No consultado (generado sin red).")
        elif repo is None:
            build = BuildStatus(args.build_label, None, "No se conoce el repositorio de GitHub.")
        else:
            run, error = latest_build(repo, args.workflow, args.job, os.environ.get("GITHUB_TOKEN"))
            build = BuildStatus(args.build_label, run, error)
            if error:
                print(f"AVISO: estado del build: {error}", file=sys.stderr)

    try:
        roadmap_rel = path.resolve().relative_to(repo_dir.resolve()).as_posix()
    except ValueError:
        roadmap_rel = path.name

    data = PageData(
        roadmap=roadmap,
        generated_at=dt.datetime.now(dt.UTC),
        repo=repo,
        commits=recent_commits(repo_dir, 20),
        completion=completion_commits(repo_dir, path),
        build=build,
        roadmap_path=roadmap_rel,
    )

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(render_page(data), encoding="utf-8", newline="\n")
    for name in STATIC_FILES:
        shutil.copyfile(PACKAGE_DIR / "static" / name, out / name)
    print(f"OK: sitio generado en {out} ({display_percent(project_percent(roadmap))} %).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="soia_progress", description="Página de progreso de S.O.I.A."
    )
    parser.add_argument("--roadmap", type=Path, default=DEFAULT_ROADMAP, help="ruta de roadmap.yml")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="valida roadmap.yml")
    check.set_defaults(func=cmd_check)

    build = sub.add_parser("build", help="valida roadmap.yml y genera el sitio")
    build.add_argument("--out", type=Path, default=PROGRESS_DIR.parent / "site")
    build.add_argument("--repo-dir", type=Path, default=PROGRESS_DIR.parent)
    build.add_argument("--repo", help="propietario/nombre en GitHub (por defecto, se detecta)")
    build.add_argument(
        "--workflow",
        default=os.environ.get("BUILD_WORKFLOW", ""),
        help="archivo del workflow cuyo último build se muestra (p. ej. build.yml)",
    )
    build.add_argument(
        "--job",
        default=os.environ.get("BUILD_JOB", ""),
        help="nombre del job dentro del workflow (p. ej. «ISO pública»); vacío = workflow entero",
    )
    build.add_argument(
        "--build-label",
        default=os.environ.get("BUILD_LABEL", "Último build de la ISO"),
        help="título del bloque de estado del build",
    )
    build.add_argument("--offline", action="store_true", help="no consultar la API de GitHub")
    build.set_defaults(func=cmd_build)

    # En Windows la consola puede no ser UTF-8; los mensajes llevan tildes.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser.parse_args(argv)
    result: int = args.func(args)
    return result


if __name__ == "__main__":
    sys.exit(main())
