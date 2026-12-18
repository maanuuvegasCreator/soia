"""Línea de órdenes del generador de la página de progreso.

    python -m soia_progress check                 # valida roadmap.yml
    python -m soia_progress build --out ../site   # valida y genera el sitio
    python -m soia_progress build --out ../site --web ../web   # con la web pública en la raíz
    python -m soia_progress equipo [--persona X]   # estado de todas las ramas (para personas e IAs)

Se ejecuta desde la carpeta progress/ (o con PYTHONPATH=progress).
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import shutil
import sys
from pathlib import Path

from .branches import load_team_view
from .estado import to_json, to_markdown
from .history import progress_history
from .model import (
    Roadmap,
    RoadmapError,
    display_percent,
    load_roadmap,
    project_percent,
    warnings_for,
)
from .render import BuildStatus, PageData, render_page
from .safety import find_secrets
from .sources import (
    RunSummary,
    completion_commits,
    detect_repo,
    latest_build,
    latest_run_summary,
    load_vm_reports,
    recent_commits,
    roadmap_snapshots,
)
from .web import WebError, render_web, web_files

PACKAGE_DIR = Path(__file__).resolve().parent
PROGRESS_DIR = PACKAGE_DIR.parent
DEFAULT_ROADMAP = PROGRESS_DIR / "roadmap.yml"
STATIC_FILES = ("style.css", "favicon.svg")
COMMITS_LIMIT = 300  # suficiente para 30 días de actividad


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

    token = os.environ.get("GITHUB_TOKEN")
    build: BuildStatus | None = None
    ci: RunSummary | None = None
    ci_error: str | None = None
    if args.workflow:
        if args.offline:
            build = BuildStatus(args.build_label, None, "No consultado (generado sin red).")
        elif repo is None:
            build = BuildStatus(args.build_label, None, "No se conoce el repositorio de GitHub.")
        else:
            run, error = latest_build(repo, args.workflow, args.job, token, args.branch)
            build = BuildStatus(args.build_label, run, error)
            if error:
                print(f"AVISO: estado del build: {error}", file=sys.stderr)
            ci, ci_error = latest_run_summary(repo, args.workflow, token, args.branch)
        if build is not None and build.run is None and ci_error is None and ci is None:
            ci_error = build.error

    try:
        roadmap_rel = path.resolve().relative_to(repo_dir.resolve()).as_posix()
    except ValueError:
        roadmap_rel = path.name

    team = (
        None
        if args.no_branches
        else load_team_view(repo_dir, roadmap, roadmap_rel, args.plan_local)
    )
    if team is not None:
        for info in team.branches:
            if info.error:
                print(f"AVISO: rama {info.name}: {info.error}", file=sys.stderr)
    now = dt.datetime.now(dt.UTC)
    data = PageData(
        roadmap=roadmap,
        generated_at=now,
        repo=repo,
        commits=recent_commits(repo_dir, COMMITS_LIMIT),
        completion=completion_commits(repo_dir, path),
        build=build,
        ci=ci,
        ci_error=ci_error,
        history=progress_history(roadmap_snapshots(repo_dir, path)),
        reports=load_vm_reports(repo_dir),
        roadmap_path=roadmap_rel,
        team=team,
    )
    html = render_page(data)
    # Con --web, la web pública va en la raíz y la página de progreso en progreso/.
    web_dir: Path | None = args.web
    page_dir = "progreso/" if web_dir is not None else ""
    outputs = {f"{page_dir}index.html": html}
    copies = {f"{page_dir}{name}": PACKAGE_DIR / "static" / name for name in STATIC_FILES}
    if web_dir is not None:
        try:
            template = (web_dir / "index.html").read_text(encoding="utf-8")
            outputs["index.html"] = render_web(template, roadmap, now)
            copies |= web_files(repo_dir, web_dir)
        except (OSError, WebError) as exc:
            print(f"ERROR: no se puede generar la web: {exc}", file=sys.stderr)
            return 1
        copies["favicon.svg"] = PACKAGE_DIR / "static" / "favicon.svg"
    if team is not None:
        outputs["estado.json"] = to_json(team, now)
        outputs["estado.md"] = to_markdown(team, now)

    # Nunca publicar algo con forma de secreto (ni el GITHUB_TOKEN del propio build).
    secrets = [s for text in outputs.values() for s in find_secrets(text, [token] if token else [])]
    if secrets:
        print(
            "ERROR: la página generada contiene algo que parece un secreto "
            f"({', '.join(sorted(set(secrets)))}). No se publica.",
            file=sys.stderr,
        )
        return 1

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    for name, text in outputs.items():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    for name, source in copies.items():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, out / name)
    print(f"OK: sitio generado en {out} ({display_percent(project_percent(roadmap))} %).")
    return 0


def cmd_equipo(args: argparse.Namespace) -> int:
    """Estado de todas las ramas: lo primero que mira una IA (o una persona) al empezar."""
    path: Path = args.roadmap
    roadmap = _load(path)
    if roadmap is None:
        return 1
    repo_dir: Path = args.repo_dir
    try:
        roadmap_rel = path.resolve().relative_to(repo_dir.resolve()).as_posix()
    except ValueError:
        roadmap_rel = "progress/roadmap.yml"
    team = load_team_view(repo_dir, roadmap, roadmap_rel, args.plan_local)
    now = dt.datetime.now(dt.UTC)
    if args.json:
        print(to_json(team, now), end="")
    else:
        print(to_markdown(team, now, args.persona), end="")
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
        "--branch",
        default=os.environ.get("BUILD_BRANCH", "produccion"),
        help="rama cuyos builds se muestran (por defecto, produccion: la que publica)",
    )
    build.add_argument(
        "--build-label",
        default=os.environ.get("BUILD_LABEL", "Último build de la ISO"),
        help="título del bloque de estado del build",
    )
    build.add_argument("--offline", action="store_true", help="no consultar la API de GitHub")
    build.add_argument(
        "--web",
        type=Path,
        help="carpeta de la web pública (p. ej. ../web): va en la raíz y el progreso en progreso/",
    )
    build.add_argument(
        "--no-branches", action="store_true", help="no leer las ramas del equipo (solo el roadmap)"
    )
    build.add_argument(
        "--plan-local", action="store_true", help="tomar el plan del roadmap.yml local, no de main"
    )
    build.set_defaults(func=cmd_build)

    equipo = sub.add_parser("equipo", help="estado de todas las ramas del equipo")
    equipo.add_argument("--repo-dir", type=Path, default=PROGRESS_DIR.parent)
    equipo.add_argument("--persona", help="solo esta persona (p. ej. Jorge)")
    equipo.add_argument("--json", action="store_true", help="salida en JSON (como estado.json)")
    equipo.add_argument(
        "--plan-local", action="store_true", help="tomar el plan del roadmap.yml local, no de main"
    )
    equipo.set_defaults(func=cmd_equipo)

    # En Windows la consola puede no ser UTF-8; los mensajes llevan tildes.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser.parse_args(argv)
    result: int = args.func(args)
    return result


if __name__ == "__main__":
    sys.exit(main())
