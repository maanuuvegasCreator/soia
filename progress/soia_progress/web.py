"""Web pública de S.O.I.A. (f7-web-publica), en la raíz del mismo GitHub Pages.

La web es HTML estático escrito a mano en `web/` (raíz del repo). El generador solo:
- rellena tres huecos de `web/index.html` con datos del roadmap publicado (`{{progreso}}`,
  `{{fases}}` y `{{fecha}}`) y la Content-Security-Policy (`{{csp}}`, la misma que el
  progreso: las barras son SVG, sin estilos en línea), y
- reúne sus archivos: los de `web/`, el icono de la página de progreso y las imágenes del
  README (`docs/readme/`), para no tener dos copias de cada captura.

La página de progreso pasa a `progreso/`; `estado.json` y `estado.md` siguen en la raíz.
Misma regla de privacidad que el progreso: nada externo y sin JavaScript (lo comprueban
las pruebas).
"""

from __future__ import annotations

import datetime as dt
import html
from pathlib import Path

from .model import (
    PhaseStatus,
    Roadmap,
    display_percent,
    phase_percent,
    phase_status,
    project_percent,
    stage_name,
    stages,
)
from .render import CSP, local

PLACEHOLDERS = ("{{csp}}", "{{progreso}}", "{{fases}}", "{{fecha}}")
# Imágenes del README que usa la web: origen (relativo al repo) → destino en el sitio.
README_IMAGES = {
    "docs/readme/asistente.svg": "img/asistente.svg",
    "docs/readme/capturas/escritorio.png": "img/escritorio.png",
    "docs/readme/capturas/inicio-sesion.png": "img/inicio-sesion.png",
    "docs/readme/capturas/writer.png": "img/writer.png",
    "docs/readme/capturas/firefox.png": "img/firefox.png",
}
MONTHS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip


class WebError(Exception):
    """La web no se puede generar (falta un archivo o la plantilla está mal)."""


def _phase_item(number: int, roadmap: Roadmap) -> str:
    phase = roadmap.phases[number]
    percent = display_percent(phase_percent(phase))
    status = phase_status(phase)
    done = status in (PhaseStatus.COMPLETED, PhaseStatus.AWAITING_TEST)
    # Al 100 % pero sin la validación a mano de Manu o Jorge: hecha, pero aún en pruebas.
    labels = {PhaseStatus.COMPLETED: "Hecha", PhaseStatus.AWAITING_TEST: "Hecha · en pruebas"}
    label = labels.get(status, f"{status.value} · {percent} %")
    return (
        '      <li class="fase">'
        f'<span class="fase-nombre">{number} · {html.escape(phase.name)}'
        f"<small>{html.escape(phase.description)}</small></span>"
        f'<svg class="barra" viewBox="0 0 100 10" preserveAspectRatio="none" role="img" '
        f'aria-label="{percent} % hecho"><rect class="pista" width="100" height="10"/>'
        f'<rect class="relleno" width="{percent}" height="10"/></svg>'
        f'<span class="fase-estado{" hecha" if done else ""}">{html.escape(label)}</span>'
        "</li>"
    )


def _progress_text(roadmap: Roadmap) -> str:
    """«70 % hecho» o, si hay varias, el porcentaje de cada etapa."""
    percents = {s: display_percent(project_percent(roadmap, s)) for s in stages(roadmap)}
    if len(percents) == 1:
        return f"{next(iter(percents.values()))} % hecho"
    return " · ".join(f"{stage_name(s)}, {percent} %" for s, percent in percents.items())


def _phase_list(roadmap: Roadmap) -> str:
    """Las fases y, si hay varias etapas, un rótulo delante de cada una."""
    several = len(stages(roadmap)) > 1
    items = []
    stage = 0
    for number, phase in enumerate(roadmap.phases):
        if several and phase.stage != stage:
            stage = phase.stage
            percent = display_percent(project_percent(roadmap, stage))
            name = html.escape(stage_name(stage).capitalize())
            items.append(f'      <li class="etapa">{name} · {percent} %</li>')
        items.append(_phase_item(number, roadmap))
    return "\n".join(items)


def render_web(template: str, roadmap: Roadmap, now: dt.datetime) -> str:
    """Rellena la plantilla de la web con el estado del roadmap (el publicado)."""
    missing = [p for p in PLACEHOLDERS if p not in template]
    if missing:
        raise WebError(f"a web/index.html le faltan los huecos {', '.join(missing)}.")
    today = local(now).date()  # la fecha en España, como la página de progreso
    return (
        template.replace("{{csp}}", html.escape(CSP))
        .replace("{{progreso}}", html.escape(_progress_text(roadmap)))
        .replace("{{fases}}", _phase_list(roadmap))
        .replace("{{fecha}}", f"{today.day} de {MONTHS[today.month - 1]} de {today.year}")
    )


def web_files(repo_dir: Path, web_dir: Path) -> dict[str, Path]:
    """Archivos de la web que se copian tal cual: destino en el sitio → origen."""
    files: dict[str, Path] = {}
    for path in sorted(web_dir.rglob("*")):
        if path.is_file() and path.name != "index.html":
            files[path.relative_to(web_dir).as_posix()] = path
    for source, target in README_IMAGES.items():
        files[target] = repo_dir / source
    absent = [str(p) for p in files.values() if not p.is_file()]
    if absent:
        raise WebError(f"faltan archivos de la web: {', '.join(absent)}.")
    return files
