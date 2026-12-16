"""Genera el HTML de la página de progreso.

Privacidad: la página no carga NADA externo. La Content-Security-Policy solo permite
hojas de estilo e imágenes del propio sitio y prohíbe scripts, así que el navegador lo
impone aunque alguien añada por error un recurso externo. Los únicos enlaces a GitHub son
enlaces normales que el visitante decide abrir.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from html import escape
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .model import (
    Phase,
    PhaseStatus,
    Roadmap,
    Task,
    current_phase,
    display_percent,
    phase_percent,
    phase_status,
    project_percent,
)
from .sources import Commit, RepoInfo, WorkflowRun

CSP = "default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'"
MONTHS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip
MONTHS_SHORT = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic")

STATUS_CLASS = {
    PhaseStatus.PENDING: "pending",
    PhaseStatus.IN_PROGRESS: "progress",
    PhaseStatus.AWAITING_TEST: "testing",
    PhaseStatus.COMPLETED: "done",
}
# Conclusiones posibles de un job/workflow de GitHub Actions → (texto, clase CSS).
CONCLUSIONS = {
    "success": ("Correcto", "state-ok"),
    "failure": ("Fallido", "state-fail"),
    "timed_out": ("Fallido (tiempo agotado)", "state-fail"),
    "startup_failure": ("Fallido al arrancar", "state-fail"),
    "cancelled": ("Cancelado", "state-unknown"),
    "skipped": ("No se ejecutó", "state-unknown"),
    "neutral": ("Neutral", "state-unknown"),
    "action_required": ("Requiere acción", "state-running"),
}
TASK_LABEL = {"hecho": "Hecha", "en_curso": "En curso", "pendiente": "Pendiente"}

# Iconos en SVG en línea (no son recursos externos: van dentro del HTML).
ICONS = {
    "hecho": '<path d="M5 10.5l3.2 3.2L15 7" fill="none" stroke="currentColor" '
    'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
    "en_curso": '<circle cx="10" cy="10" r="6.5" fill="none" stroke="currentColor" '
    'stroke-width="2"/><path d="M10 3.5a6.5 6.5 0 0 1 0 13z" fill="currentColor"/>',
    "pendiente": '<circle cx="10" cy="10" r="6.5" fill="none" stroke="currentColor" '
    'stroke-width="2"/>',
}


def madrid_tz() -> dt.tzinfo:
    try:
        return ZoneInfo("Europe/Madrid")
    except ZoneInfoNotFoundError:  # p. ej. Windows sin el paquete tzdata
        return dt.UTC


@dataclass(frozen=True)
class BuildStatus:
    """Estado del último build de la ISO (o el motivo de no tenerlo)."""

    label: str
    run: WorkflowRun | None
    error: str | None = None


@dataclass(frozen=True)
class PageData:
    roadmap: Roadmap
    generated_at: dt.datetime
    repo: RepoInfo | None = None
    commits: list[Commit] = field(default_factory=list)
    completion: dict[str, str] = field(default_factory=dict)
    build: BuildStatus | None = None
    roadmap_path: str = "progress/roadmap.yml"


# --- Formato ----------------------------------------------------------------------


def format_date(value: dt.date) -> str:
    return f"{value.day} {MONTHS_SHORT[value.month - 1]} {value.year}"


def format_datetime_long(value: dt.datetime) -> str:
    local = value.astimezone(madrid_tz())
    zone = "hora de Madrid" if local.tzinfo is not dt.UTC else "UTC"
    return (
        f"{local.day} de {MONTHS[local.month - 1]} de {local.year}, "
        f"{local.hour:02d}:{local.minute:02d} ({zone})"
    )


def format_datetime_short(value: dt.datetime) -> str:
    local = value.astimezone(madrid_tz())
    return f"{format_date(local.date())}, {local.hour:02d}:{local.minute:02d}"


def _e(text: object) -> str:
    return escape(str(text), quote=True)


def _link(url: str | None, text: str, cls: str = "") -> str:
    class_attr = f' class="{cls}"' if cls else ""
    if not url:
        return f"<span{class_attr}>{_e(text)}</span>"
    return f'<a{class_attr} href="{_e(url)}">{_e(text)}</a>'


def _progress(percent: int, label: str, cls: str = "") -> str:
    class_attr = f' class="{cls}"' if cls else ""
    return (
        f'<progress{class_attr} max="100" value="{percent}" aria-label="{_e(label)}">'
        f"{percent} %</progress>"
    )


def _icon(state: str) -> str:
    return (
        f'<svg class="icon icon-{state}" viewBox="0 0 20 20" width="20" height="20" '
        f'aria-hidden="true" focusable="false">{ICONS[state]}</svg>'
    )


# --- Bloques ----------------------------------------------------------------------


def _phase_label(index: int, phase: Phase) -> str:
    return f"Fase {index} · {phase.name}"


def _task_reference(task: Task, data: PageData) -> str:
    """Enlace al PR o commit que terminó la tarea (fijado a mano o detectado en git)."""
    repo = data.repo
    if task.pr is not None:
        return _link(repo.pr_url(task.pr) if repo else None, f"PR #{task.pr}", "ref")
    sha = task.commit or data.completion.get(task.id)
    if sha:
        return _link(repo.commit_url(sha) if repo else None, sha[:7], "ref mono")
    return ""


def _task_item(task: Task, data: PageData) -> str:
    meta: list[str] = []
    if task.state == "hecho" and task.date:
        meta.append(f'<time datetime="{task.date.isoformat()}">{format_date(task.date)}</time>')
    reference = _task_reference(task, data) if task.state == "hecho" else ""
    if reference:
        meta.append(reference)
    meta_html = f'<span class="task-meta">{" · ".join(meta)}</span>' if meta else ""
    note_html = f'<span class="task-note">{_e(task.note)}</span>' if task.note else ""
    return (
        f'<li class="task task-{task.state}">{_icon(task.state)}'
        f'<span class="task-body"><span class="sr-only">{TASK_LABEL[task.state]}: </span>'
        f'<span class="task-title">{_e(task.title)}</span>{meta_html}{note_html}</span></li>'
    )


def _validation_text(phase: Phase) -> str:
    v = phase.validation
    if v.validated and v.by and v.date:
        return f"Validada por {_e(v.by)} el {format_date(v.date)}"
    return "Sin validar por el equipo"


def _phase_card(index: int, phase: Phase, data: PageData, is_current: bool) -> str:
    status = phase_status(phase)
    percent = display_percent(phase_percent(phase))
    done = sum(1 for t in phase.tasks if t.state == "hecho")
    total = len(phase.tasks)
    label = _phase_label(index, phase)
    current_tag = '<span class="tag-current">Fase actual</span>' if is_current else ""
    classes = f"card phase status-{STATUS_CLASS[status]}" + (" is-current" if is_current else "")
    tasks_html = "".join(_task_item(t, data) for t in phase.tasks)
    heading_id = f"fase-{_e(phase.id)}-titulo"
    return f"""
<article class="{classes}" id="fase-{_e(phase.id)}" aria-labelledby="{heading_id}">
  <div class="phase-head">
    <h3 id="{heading_id}">{_e(label)}</h3>
    <span class="badge">{status.value}</span>
  </div>
  {current_tag}
  <p class="phase-desc">{_e(phase.description)}</p>
  <div class="phase-progress">
    {_progress(percent, f"Progreso de la {label}")}
    <span class="phase-percent">{percent} %</span>
  </div>
  <p class="phase-meta">Peso {phase.weight} % del proyecto · {_validation_text(phase)}</p>
  <details{" open" if is_current else ""}>
    <summary>Tareas: {done} de {total} hechas</summary>
    <ul class="tasks">{tasks_html}</ul>
  </details>
</article>"""


def _build_block(build: BuildStatus | None) -> str:
    if build is None:
        return ""
    run = build.run
    if run is None:
        reason = _e(build.error or "Sin datos.")
        body = f'<p class="build-state state-unknown">Sin datos</p><p class="muted">{reason}</p>'
    else:
        if run.status != "completed":
            text, cls = "En ejecución", "state-running"
        else:
            text, cls = CONCLUSIONS.get(run.conclusion or "", ("Desconocido", "state-unknown"))
        when = f'<time datetime="{run.date.isoformat()}">{format_datetime_short(run.date)}</time>'
        sha = f' · commit <span class="mono">{_e(run.sha[:7])}</span>' if run.sha else ""
        body = (
            f'<p class="build-state {cls}">{text}</p>'
            f'<p class="muted">{_e(run.workflow_name)} · {when}{sha}</p>'
            f"<p>{_link(run.url, 'Ver la ejecución en GitHub')}</p>"
        )
    return f"""
<section class="card build" aria-labelledby="build-titulo">
  <h2 id="build-titulo">{_e(build.label)}</h2>
  {body}
</section>"""


def _commits_block(data: PageData) -> str:
    if not data.commits:
        items = '<li class="muted">Todavía no hay commits en main.</li>'
    else:
        rows = []
        for c in data.commits:
            url = data.repo.commit_url(c.sha) if data.repo else None
            when = f'<time datetime="{c.date.isoformat()}">{format_datetime_short(c.date)}</time>'
            rows.append(
                f'<li><span class="commit-date">{when}</span>'
                f'<span class="commit-msg">{_link(url, c.subject)}</span>'
                f'<span class="commit-sha mono">{_e(c.sha[:7])}</span></li>'
            )
        items = "".join(rows)
    return f"""
<section class="card commits" aria-labelledby="cambios-titulo">
  <h2 id="cambios-titulo">Cambios recientes</h2>
  <ol class="commit-list">{items}</ol>
</section>"""


def _team_text(data: PageData) -> str:
    people = [f"{_e(m.name)} ({_e(m.role)})" if m.role else _e(m.name) for m in data.roadmap.team]
    if len(people) > 1:
        return ", ".join(people[:-1]) + " y " + people[-1]
    return people[0] if people else ""


def render_page(data: PageData) -> str:
    roadmap = data.roadmap
    total = display_percent(project_percent(roadmap))
    tasks = [t for p in roadmap.phases for t in p.tasks]
    done = sum(1 for t in tasks if t.state == "hecho")
    ongoing = sum(1 for t in tasks if t.state == "en_curso")
    current = current_phase(roadmap)

    if current is not None:
        index = roadmap.phases.index(current)
        current_pct = display_percent(phase_percent(current))
        current_html = (
            f'<p class="now">Ahora: <a href="#fase-{_e(current.id)}">'
            f"{_e(_phase_label(index, current))}</a> · {current_pct} % · "
            f"{phase_status(current).value}</p>"
        )
    else:
        current_html = '<p class="now">Todas las fases están completadas y validadas.</p>'

    cards = "".join(_phase_card(i, p, data, p is current) for i, p in enumerate(roadmap.phases))
    updated = data.generated_at
    source_link = (
        _link(f"{data.repo.url}/blob/main/{data.roadmap_path}", data.roadmap_path)
        if data.repo
        else _e(data.roadmap_path)
    )
    repo_link = f" · {_link(data.repo.url, 'Código fuente')}" if data.repo else ""
    title = f"{roadmap.name} — {roadmap.tagline}"

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="referrer" content="no-referrer">
<meta name="color-scheme" content="light dark">
<meta name="description" content="Progreso de {_e(roadmap.name)}: {total} % completado.">
<title>Progreso · {_e(title)}</title>
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="style.css">
</head>
<body>
<a class="skip" href="#contenido">Saltar al contenido</a>
<header class="hero">
  <div class="wrap">
    <p class="eyebrow">Progreso del proyecto</p>
    <h1>{_e(title)}</h1>
    <div class="total">
      <p class="total-figure" aria-hidden="true">{total}<span>%</span></p>
      <div class="total-bar">
        {_progress(total, "Progreso total del proyecto", "big")}
        <p class="total-sub">{done} de {len(tasks)} tareas hechas · {ongoing} en curso</p>
      </div>
    </div>
    {current_html}
    <p class="updated">Última actualización:
      <time datetime="{updated.isoformat()}">{format_datetime_long(updated)}</time></p>
  </div>
</header>
<main id="contenido" class="wrap">
  <section aria-labelledby="fases-titulo">
    <h2 id="fases-titulo">Fases</h2>
    <div class="phases">{cards}
    </div>
  </section>
  <div class="lower">{_build_block(data.build)}{_commits_block(data)}
  </div>
</main>
<footer class="wrap footer">
  <p><strong>Equipo:</strong> {_team_text(data)}.</p>
  <p>Cálculo: tarea hecha = 100 %, en curso = 50 %, pendiente = 0 %. Cada fase es la media de
    sus tareas y el total es la media ponderada por el peso de cada fase. Una fase solo cuenta
    como «Completada» cuando una persona del equipo la ha probado y validado.</p>
  <p>Esta página no carga nada externo: sin cookies, sin analítica, sin fuentes ni scripts de
    terceros. Se genera a partir de {source_link}{repo_link}.</p>
</footer>
</body>
</html>
"""
