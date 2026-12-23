"""Genera el HTML de la página de progreso.

Estructura (pensada para que al entrar quede claro qué hay que hacer):
  1. Hoy: progreso del producto (publicado, integrado, con ramas) y el siguiente paso de cada
     persona.
  2. Equipo: la ficha de cada persona con su plan y su porcentaje.
  3. Tablero: todas las tareas por estado (bloqueadas, para empezar, en curso, hechas).
  4. Hoja de ruta: todas las fases y sus tareas.
  5. Evolución y novedades: diario agrupado por día.
  6. Calidad: estado de cada job del último build.
  7. Para las IAs, metodología y privacidad.
Sin datos de ramas (p. ej. en las pruebas) se muestra el resumen clásico en lugar de 1-3.

Privacidad: la página no carga NADA externo ni lleva JavaScript. La Content-Security-Policy
solo permite la hoja de estilos y las imágenes del propio sitio, así que el navegador lo
impone. Los gráficos son SVG generados aquí; sus tooltips son <title> nativos.
"""

from __future__ import annotations

import datetime as dt
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from html import escape
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .branches import TeamView
from .history import HistoryPoint, percent_at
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
    stage_name,
    stages,
)
from .safety import EMAIL, clean_text
from .sources import Commit, RepoInfo, RunSummary, VmReport, WorkflowRun
from .team_render import _who as who_html
from .team_render import (
    ai_section,
    board_section,
    branch_names,
    team_section,
    today_section,
)

CSP = "default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'"
MONTHS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip
MONTHS_SHORT = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic")
WEEKDAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")

NEWS_DAYS = 14  # días con actividad que se muestran en «Novedades»
ACTIVITY_DAYS = 30  # ventana del gráfico de actividad

AREAS = {
    "imagen": "Imagen",
    "ci": "CI",
    "docs": "Documentación",
    "progreso": "Progreso",
    "core": "Agente",
    "tools": "Herramientas",
}
AREA_PREFIX = re.compile(r"^([a-z]+):\s+(.*)$")

# Estados → tono. El color va siempre acompañado de icono y texto.
PHASE_TONE = {
    PhaseStatus.PENDING: "neutral",
    PhaseStatus.IN_PROGRESS: "warning",
    PhaseStatus.AWAITING_TEST: "serious",
    PhaseStatus.COMPLETED: "good",
}
TASK_TONE = {"hecho": "good", "en_curso": "warning", "pendiente": "neutral"}
TASK_LABEL = {"hecho": "Hecha", "en_curso": "En curso", "pendiente": "Pendiente"}
CONCLUSIONS = {
    "success": ("Correcto", "good"),
    "failure": ("Fallido", "critical"),
    "timed_out": ("Fallido (tiempo agotado)", "critical"),
    "startup_failure": ("Fallido al arrancar", "critical"),
    "cancelled": ("Cancelado", "neutral"),
    "skipped": ("No se ejecutó", "neutral"),
    "neutral": ("Neutral", "neutral"),
    "action_required": ("Requiere acción", "warning"),
}

# Iconos SVG en línea (forman parte del HTML: no son recursos externos).
ICONS = {
    "good": '<path d="M5 10.5l3.2 3.2L15 7" fill="none" stroke="currentColor" '
    'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
    "warning": '<circle cx="10" cy="10" r="6.5" fill="none" stroke="currentColor" '
    'stroke-width="2"/><path d="M10 3.5a6.5 6.5 0 0 1 0 13z" fill="currentColor"/>',
    "serious": '<path d="M6 16V4.5h8l-2 3 2 3H6" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linejoin="round"/>',
    "critical": '<path d="M6 6l8 8M14 6l-8 8" fill="none" stroke="currentColor" '
    'stroke-width="2.2" stroke-linecap="round"/>',
    "neutral": '<circle cx="10" cy="10" r="6.5" fill="none" stroke="currentColor" '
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
    ci: RunSummary | None = None
    ci_error: str | None = None
    history: list[HistoryPoint] = field(default_factory=list)
    reports: list[VmReport] = field(default_factory=list)
    roadmap_path: str = "progress/roadmap.yml"
    team: TeamView | None = None


# --- Formato -------------------------------------------------------------------------


def local(value: dt.datetime) -> dt.datetime:
    return value.astimezone(madrid_tz())


def format_date(value: dt.date) -> str:
    return f"{value.day} {MONTHS_SHORT[value.month - 1]} {value.year}"


def format_day_long(value: dt.date) -> str:
    return f"{WEEKDAYS[value.weekday()]}, {value.day} de {MONTHS[value.month - 1]} de {value.year}"


def format_datetime_long(value: dt.datetime) -> str:
    moment = local(value)
    zone = "hora de Madrid" if moment.tzinfo is not dt.UTC else "UTC"
    return (
        f"{moment.day} de {MONTHS[moment.month - 1]} de {moment.year}, "
        f"{moment.hour:02d}:{moment.minute:02d} ({zone})"
    )


def format_datetime_short(value: dt.datetime) -> str:
    moment = local(value)
    return f"{format_date(moment.date())}, {moment.hour:02d}:{moment.minute:02d}"


def format_date_of(value: dt.datetime) -> str:
    return format_date(local(value).date())


def format_time(value: dt.datetime) -> str:
    moment = local(value)
    return f"{moment.hour:02d}:{moment.minute:02d}"


def format_duration(start: dt.datetime | None, end: dt.datetime | None) -> str:
    if start is None or end is None:
        return ""
    seconds = max(0, int((end - start).total_seconds()))
    minutes, sec = divmod(seconds, 60)
    return f"{minutes} min {sec:02d} s" if minutes else f"{sec} s"


def plural(count: int, singular: str, plural_form: str) -> str:
    return f"{count} {singular if count == 1 else plural_form}"


def _e(text: object) -> str:
    return escape(str(text), quote=True)


def _public(text: str) -> str:
    """Texto de origen externo (commits) listo para publicar y escapado."""
    return _e(EMAIL.sub("[correo]", text))


def _link(url: str | None, text: str, cls: str = "") -> str:
    class_attr = f' class="{cls}"' if cls else ""
    if not url:
        return f"<span{class_attr}>{_e(text)}</span>"
    return f'<a{class_attr} href="{_e(url)}">{_e(text)}</a>'


def _time(value: dt.datetime, text: str) -> str:
    return f'<time datetime="{value.isoformat()}">{_e(text)}</time>'


def _progress(percent: int, label: str, cls: str = "") -> str:
    class_attr = f' class="{cls}"' if cls else ""
    return (
        f'<progress{class_attr} max="100" value="{percent}" aria-label="{_e(label)}">'
        f"{percent} %</progress>"
    )


def _icon(tone: str) -> str:
    return (
        f'<svg class="icon tone-{tone}" viewBox="0 0 20 20" width="18" height="18" '
        f'aria-hidden="true" focusable="false">{ICONS[tone]}</svg>'
    )


def _status(tone: str, label: str) -> str:
    """Estado: icono de color + texto (nunca el color solo)."""
    return f'<span class="status">{_icon(tone)}<span>{_e(label)}</span></span>'


def _phase_label(index: int, phase: Phase) -> str:
    return f"Fase {index} · {phase.name}"


# --- Gráficos (SVG generado en el build) ------------------------------------------------


def _nice_max(value: float) -> int:
    """Techo «redondo» para el eje Y (múltiplo de 10, entre 10 y 100)."""
    return int(min(100, max(10, math.ceil(value * 1.25 / 10) * 10)))


def progress_chart(points: list[HistoryPoint], now: dt.datetime) -> str:
    """Evolución del progreso total: línea escalonada, una sola serie (sin leyenda)."""
    if not points:
        return '<p class="muted">Aún no hay historial de progreso.</p>'
    width, height = 720, 220
    left, right, top, bottom = 52, 16, 14, 30
    plot_w, plot_h = width - left - right, height - top - bottom
    start = points[0].date
    end = max(now, points[-1].date)
    if end <= start:
        start = end - dt.timedelta(hours=1)
    span = (end - start).total_seconds()
    y_max = _nice_max(max(p.percent for p in points))

    def x(moment: dt.datetime) -> float:
        return left + plot_w * (moment - start).total_seconds() / span

    def y(percent: float) -> float:
        return top + plot_h * (1 - percent / y_max)

    grid = []
    for tick in (0, y_max // 2, y_max):
        ty = y(tick)
        grid.append(
            f'<line class="viz-grid" x1="{left}" x2="{width - right}" y1="{ty:.1f}" '
            f'y2="{ty:.1f}"/><text class="viz-axis" x="{left - 8}" y="{ty + 4:.1f}" '
            f'text-anchor="end">{tick} %</text>'
        )
    path = [f"M{x(points[0].date):.1f},{y(points[0].percent):.1f}"]
    for point in points[1:]:
        path.append(f"H{x(point.date):.1f}V{y(point.percent):.1f}")
    path.append(f"H{x(end):.1f}")
    marks = []
    for point in points:
        label = f"{format_datetime_short(point.date)}: {display_percent(point.percent)} %"
        cx, cy = x(point.date), y(point.percent)
        marks.append(
            f'<g class="viz-hit"><title>{_e(label)} (commit {_e(point.sha[:7])})</title>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="12" class="viz-target"/>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" class="viz-dot"/></g>'
        )
    fmt = format_datetime_short if (end - start) < dt.timedelta(days=2) else format_date_of
    last = points[-1]
    return f"""
<svg class="viz" viewBox="0 0 {width} {height}" role="img" aria-labelledby="evo-t evo-d">
  <title id="evo-t">Evolución del progreso total</title>
  <desc id="evo-d">De {display_percent(points[0].percent)} % ({_e(fmt(points[0].date))}) a
    {display_percent(last.percent)} % ({_e(fmt(last.date))}).</desc>
  {"".join(grid)}
  <path class="viz-line" d="{"".join(path)}"/>
  {"".join(marks)}
  <text class="viz-axis" x="{left}" y="{height - 8}">{_e(fmt(start))}</text>
  <text class="viz-axis" x="{width - right}" y="{height - 8}"
    text-anchor="end">{_e(fmt(end))}</text>
  <text class="viz-label" x="{x(end) - 4:.1f}" y="{y(last.percent) - 10:.1f}"
    text-anchor="end">{display_percent(last.percent)} %</text>
</svg>"""


def _bar_path(x0: float, y0: float, w: float, baseline: float, r: float = 4) -> str:
    """Barra con el extremo de datos redondeado y la base recta."""
    h = baseline - y0
    if h <= 0:
        return ""
    r = min(r, w / 2, h)
    return (
        f"M{x0:.1f},{baseline:.1f}V{y0 + r:.1f}Q{x0:.1f},{y0:.1f} {x0 + r:.1f},{y0:.1f}"
        f"H{x0 + w - r:.1f}Q{x0 + w:.1f},{y0:.1f} {x0 + w:.1f},{y0 + r:.1f}"
        f"V{baseline:.1f}Z"
    )


def daily_counts(commits: list[Commit], today: dt.date, days: int) -> list[tuple[dt.date, int]]:
    """Cambios por día (hora de Madrid) en los `days` días que terminan en `today`."""
    counts: dict[dt.date, int] = defaultdict(int)
    for commit in commits:
        counts[local(commit.date).date()] += 1
    first = today - dt.timedelta(days=days - 1)
    return [(day, counts[day]) for day in (first + dt.timedelta(days=i) for i in range(days))]


def activity_chart(series: list[tuple[dt.date, int]]) -> str:
    """Cambios por día: barras, una sola serie (sin leyenda)."""
    width, height = 720, 150
    left, right, top, bottom = 40, 8, 14, 26
    plot_w, plot_h = width - left - right, height - top - bottom
    baseline = top + plot_h
    peak = max((n for _, n in series), default=0)
    y_max = max(1, peak)
    slot = plot_w / len(series)
    bar_w = max(2.0, slot - 2)  # 2 px de separación entre barras
    bars = []
    for i, (day, count) in enumerate(series):
        x0 = left + i * slot + (slot - bar_w) / 2
        label = f"{format_date(day)}: {plural(count, 'cambio', 'cambios')}"
        bar = _bar_path(x0, baseline - plot_h * count / y_max, bar_w, baseline)
        bar_html = f'<path class="viz-bar" d="{bar}"/>' if bar else ""
        bars.append(
            f'<g class="viz-hit"><title>{_e(label)}</title>'
            f'<rect x="{left + i * slot:.1f}" y="{top}" width="{slot:.1f}" height="{plot_h}" '
            f'class="viz-target"/>{bar_html}</g>'
        )
    return f"""
<svg class="viz" viewBox="0 0 {width} {height}" role="img" aria-labelledby="act-t act-d">
  <title id="act-t">Cambios por día en los últimos {len(series)} días</title>
  <desc id="act-d">Máximo: {plural(peak, "cambio", "cambios")} en un día.</desc>
  <line class="viz-grid" x1="{left}" x2="{width - right}" y1="{top}" y2="{top}"/>
  <text class="viz-axis" x="{left - 6}" y="{top + 4}" text-anchor="end">{y_max}</text>
  <line class="viz-baseline" x1="{left}" x2="{width - right}" y1="{baseline}" y2="{baseline}"/>
  <text class="viz-axis" x="{left - 6}" y="{baseline + 4}" text-anchor="end">0</text>
  {"".join(bars)}
  <text class="viz-axis" x="{left}" y="{height - 6}">{_e(format_date(series[0][0]))}</text>
  <text class="viz-axis" x="{width - right}" y="{height - 6}"
    text-anchor="end">{_e(format_date(series[-1][0]))}</text>
</svg>"""


def _table_view(caption: str, headers: tuple[str, str], rows: list[tuple[str, str]]) -> str:
    """Los datos de un gráfico como tabla (accesibilidad)."""
    body = "".join(f'<tr><td>{a}</td><td class="num">{b}</td></tr>' for a, b in rows)
    return (
        '<details class="table-view"><summary>Ver los datos como tabla</summary>'
        f'<div class="table-wrap"><table><caption>{_e(caption)}</caption>'
        f'<thead><tr><th scope="col">{headers[0]}</th><th scope="col" class="num">'
        f"{headers[1]}</th></tr></thead><tbody>{body}</tbody></table></div></details>"
    )


# --- Bloques ---------------------------------------------------------------------------


def _task_reference(task: Task, data: PageData) -> str:
    """Enlace al PR o commit que terminó la tarea (fijado a mano o detectado en git)."""
    repo = data.repo
    if task.pr is not None:
        return _link(repo.pr_url(task.pr) if repo else None, f"PR #{task.pr}", "mono")
    sha = task.commit or data.completion.get(task.id)
    if sha:
        return _link(repo.commit_url(sha) if repo else None, sha[:7], "mono")
    return ""


def split_area(subject: str) -> tuple[str, str]:
    """«imagen: algo» → («Imagen», «algo»). Sin prefijo conocido → («Otros», asunto)."""
    match = AREA_PREFIX.match(subject)
    if match and match.group(1) in AREAS:
        return AREAS[match.group(1)], match.group(2)
    return "Otros", subject


def render_body(body: str) -> str:
    """Cuerpo de un commit (ya limpio con clean_text) como párrafos y listas."""
    html = []
    for block in re.split(r"\n\s*\n", body):
        lines = [line for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        if lines[0].lstrip().startswith("- "):
            items: list[str] = []
            for line in lines:
                if line.lstrip().startswith("- "):
                    items.append(line.lstrip()[2:])
                elif items:
                    items[-1] += " " + line.strip()
            html.append("<ul>" + "".join(f"<li>{_e(i)}</li>" for i in items) + "</ul>")
        else:
            html.append(f"<p>{_e(' '.join(line.strip() for line in lines))}</p>")
    return "".join(html)


def _kpi(label: str, value: str, detail: str = "") -> str:
    detail_html = f'<span class="kpi-detail">{detail}</span>' if detail else ""
    return (
        f'<div class="kpi card"><span class="kpi-label">{_e(label)}</span>'
        f'<span class="kpi-value">{value}</span>{detail_html}</div>'
    )


def _build_text(build: BuildStatus | None) -> tuple[str, str]:
    """(tono, texto) del último build de la ISO."""
    if build is None or build.run is None:
        return "neutral", "Sin datos"
    run = build.run
    if run.status != "completed":
        return "warning", "En ejecución"
    label, tone = CONCLUSIONS.get(run.conclusion or "", ("Desconocido", "neutral"))
    return tone, label


def _summary(data: PageData, tasks: list[Task], current: Phase | None) -> str:
    roadmap = data.roadmap
    total = display_percent(project_percent(roadmap))
    done = sum(1 for t in tasks if t.state == "hecho")
    ongoing = sum(1 for t in tasks if t.state == "en_curso")
    pending = len(tasks) - done - ongoing
    week_ago = data.generated_at - dt.timedelta(days=7)
    delta = project_percent(roadmap) - percent_at(data.history, week_ago)
    delta_text = (
        f"+{delta:.1f} puntos en 7 días".replace(".", ",")
        if delta > 0.05
        else "Sin cambios en 7 días"
    )
    commits_week = sum(1 for c in data.commits if c.date >= week_ago)

    if current is not None:
        index = roadmap.phases.index(current)
        phase_value = f'<a href="#fase-{_e(current.id)}">{_e(_phase_label(index, current))}</a>'
        phase_detail = (
            f"{display_percent(phase_percent(current))} % · {_e(phase_status(current).value)}"
        )
    else:
        phase_value, phase_detail = "Todas completadas", ""
    tone, build_label = _build_text(data.build)
    build_detail = ""
    if data.build and data.build.run:
        build_detail = _time(data.build.run.date, format_datetime_short(data.build.run.date))
    elif data.build and data.build.error:
        build_detail = _e(data.build.error)
    tasks_value = f"{done} <small>de {len(tasks)}</small>"
    history_rows = [
        (_e(format_datetime_short(p.date)), f"{display_percent(p.percent)} %") for p in data.history
    ]
    return f"""
<section id="resumen" class="section" aria-labelledby="resumen-t">
  <div class="summary">
    <div class="summary-main card">
      <h2 id="resumen-t" class="eyebrow">Progreso total</h2>
      <p class="hero-figure"><span class="hero-num">{total}</span><span
        class="hero-unit">%</span></p>
      {_progress(total, "Progreso total del proyecto", "big")}
      <p class="hero-sub"><span class="delta">{_e(delta_text)}</span></p>
    </div>
    <div class="kpis">
      {_kpi("Fase actual", phase_value, phase_detail)}
      {_kpi("Tareas hechas", tasks_value, f"{ongoing} en curso · {pending} pendientes")}
      {_kpi("Cambios en 7 días", str(commits_week), "commits en main")}
      {_kpi("Último build de la ISO", _status(tone, build_label), build_detail)}
    </div>
  </div>
  <div class="card chart-card">
    <div class="card-head"><h3>Evolución del progreso</h3>
      <p class="muted">Calculado con cada versión de roadmap.yml del historial.</p></div>
    {progress_chart(data.history, data.generated_at)}
    {_table_view("Progreso total por versión de roadmap.yml", ("Fecha", "Progreso"), history_rows)}
  </div>
</section>"""


def _evolution(data: PageData) -> str:
    history_rows = [
        (_e(format_datetime_short(p.date)), f"{display_percent(p.percent)} %") for p in data.history
    ]
    return f"""
<div class="card chart-card">
  <div class="card-head"><h3>Evolución del progreso publicado</h3>
    <p class="muted">Calculado con cada versión de roadmap.yml del historial.</p></div>
  {progress_chart(data.history, data.generated_at)}
  {_table_view("Progreso total por versión de roadmap.yml", ("Fecha", "Progreso"), history_rows)}
</div>"""


def _build_stat(build: BuildStatus | None) -> str:
    tone, label = _build_text(build)
    detail = ""
    if build and build.run:
        detail = _time(build.run.date, format_datetime_short(build.run.date))
    elif build and build.error:
        detail = _e(build.error)
    title = build.label if build else "Último build de la ISO"
    return (
        f'<span class="stat-label">{_e(title)}</span>'
        f'<span class="stat-value stat-status">{_status(tone, label)}</span>'
        f'<span class="stat-detail">{detail}</span>'
    )


def _day_title(day: dt.date, today: dt.date) -> str:
    if day == today:
        return f"Hoy · {format_day_long(day)}"
    if day == today - dt.timedelta(days=1):
        return f"Ayer · {format_day_long(day)}"
    long = format_day_long(day)
    return long[0].upper() + long[1:]


def _news(data: PageData) -> str:
    today = local(data.generated_at).date()
    by_day: dict[dt.date, list[Commit]] = defaultdict(list)
    for commit in data.commits:
        by_day[local(commit.date).date()].append(commit)
    finished: dict[dt.date, list[tuple[str, Task]]] = defaultdict(list)
    for index, phase in enumerate(data.roadmap.phases):
        for task in phase.tasks:
            if task.state == "hecho" and task.date:
                finished[task.date].append((f"Fase {index}", task))
    days = sorted(set(by_day) | set(finished), reverse=True)[:NEWS_DAYS]

    series = daily_counts(data.commits, today, ACTIVITY_DAYS)
    rows = [(_e(format_date(d)), str(n)) for d, n in reversed(series) if n]
    activity = (
        '<div class="card chart-card"><div class="card-head"><h3>Actividad</h3>'
        f'<p class="muted">Cambios en main por día, últimos {ACTIVITY_DAYS} días.</p></div>'
        f"{activity_chart(series)}{_table_view('Cambios por día', ('Día', 'Cambios'), rows)}"
        "</div>"
    )

    blocks = []
    for day in days:
        commits = sorted(by_day.get(day, []), key=lambda c: c.date, reverse=True)
        done = finished.get(day, [])
        counts = []
        if done:
            counts.append(plural(len(done), "tarea terminada", "tareas terminadas"))
        if commits:
            counts.append(plural(len(commits), "cambio", "cambios"))
        done_html = ""
        if done:
            items = "".join(
                f'<li>{_icon("good")}<span>{_e(task.title)} <span class="tag">'
                f"{_e(label)}</span></span></li>"
                for label, task in done
            )
            done_html = f'<div class="day-done"><h4>Tareas terminadas</h4><ul>{items}</ul></div>'
        entries = []
        for commit in commits:
            area, title_text = split_area(commit.subject)
            body = render_body(clean_text(commit.body))
            url = data.repo.commit_url(commit.sha) if data.repo else None
            entries.append(
                '<li class="change"><div class="change-meta">'
                f"{_time(commit.date, format_time(commit.date))}"
                f'<span class="area">{_e(area)}</span>'
                f"{_link(url, commit.sha[:7], 'mono')}</div>"
                f'<div class="change-body"><p class="change-title">{_public(title_text)}</p>'
                f"{body}</div></li>"
            )
        changes_html = ""
        if entries:
            changes_html = f'<h4>Cambios</h4><ol class="changes">{"".join(entries)}</ol>'
        blocks.append(
            f'<article class="day card"><header class="day-head">'
            f"<h3>{_e(_day_title(day, today))}</h3>"
            f'<p class="muted">{_e(" · ".join(counts))}</p></header>'
            f"{done_html}{changes_html}</article>"
        )
    if not blocks:
        blocks.append('<p class="muted">Todavía no hay cambios registrados.</p>')
    more = ""
    if data.repo:
        history_link = _link(f"{data.repo.url}/commits/main", "Historial completo en GitHub")
        more = f'<p class="more">{history_link}</p>'
    return f"""
<section id="novedades" class="section" aria-labelledby="novedades-t">
  <div class="section-head"><h2 id="novedades-t">Novedades</h2>
    <p class="muted">Lo que ha cambiado cada día: tareas terminadas y cada cambio con su
      explicación. Los días sin actividad no aparecen.</p></div>
  {_evolution(data) if data.team is not None else ""}
  {activity}
  {"".join(blocks)}
  {more}
</section>"""


def _ongoing(data: PageData, current: Phase | None) -> str:
    rows = []
    for index, phase in enumerate(data.roadmap.phases):
        for task in phase.tasks:
            if task.state == "en_curso":
                note = f'<p class="note">{_e(task.note)}</p>' if task.note else ""
                rows.append(
                    f'<li>{_icon("warning")}<div><p class="task-name">{_e(task.title)} '
                    f'<span class="tag">Fase {index}</span></p>{note}</div></li>'
                )
    ongoing = (
        f'<ul class="worklist">{"".join(rows)}</ul>'
        if rows
        else '<p class="muted">No hay tareas en curso.</p>'
    )
    next_html = ""
    if current is not None:
        pending = [t for t in current.tasks if t.state == "pendiente"]
        items = "".join(
            f'<li>{_icon("neutral")}<div><p class="task-name">{_e(t.title)}</p></div></li>'
            for t in pending
        )
        body = (
            f'<ul class="worklist">{items}</ul>'
            if items
            else '<p class="muted">Nada pendiente sin empezar.</p>'
        )
        next_html = f'<div class="card"><h3>Pendiente en la fase actual</h3>{body}</div>'
    return f"""
<section id="en-curso" class="section" aria-labelledby="en-curso-t">
  <div class="section-head"><h2 id="en-curso-t">Trabajo en curso</h2>
    <p class="muted">Qué se está haciendo ahora y qué le falta a cada tarea para darla por
      hecha (construida y probada).</p></div>
  <div class="two-col">
    <div class="card"><h3>En curso ({len(rows)})</h3>{ongoing}</div>
    {next_html}
  </div>
</section>"""


def _validation_text(phase: Phase) -> str:
    v = phase.validation
    if v.validated and v.by and v.date:
        return f"Validada por {_e(v.by)} el {format_date(v.date)}"
    return "Sin validar"


def _phase_detail(index: int, phase: Phase, data: PageData, is_current: bool) -> str:
    status = phase_status(phase)
    percent = display_percent(phase_percent(phase))
    label = _phase_label(index, phase)
    current_tag = ' <span class="tag tag-accent">Fase actual</span>' if is_current else ""
    task_rows = []
    for task in phase.tasks:
        date = format_date(task.date) if task.state == "hecho" and task.date else ""
        ref = _task_reference(task, data) if task.state == "hecho" else ""
        note = f'<p class="note">{_e(task.note)}</p>' if task.note else ""
        owner = ""
        if data.team is not None and task.owner:
            owner = who_html(data.team, task.owner)
        task_rows.append(
            f"<tr><td>{_status(TASK_TONE[task.state], TASK_LABEL[task.state])}</td>"
            f'<td>{_e(task.title)}{note}</td><td>{owner}</td><td class="nowrap">{date}</td>'
            f"<td>{ref}</td></tr>"
        )
    return (
        f'<details class="phase card" id="fase-{_e(phase.id)}"{" open" if is_current else ""}>'
        f'<summary><span class="phase-title">{_e(label)}{current_tag}</span>'
        f'<span class="phase-sum">{_status(PHASE_TONE[status], status.value)}'
        f'<span class="num">{percent} %</span></span></summary>'
        f'<p class="muted">{_e(phase.description)} · Peso {phase.weight} % · '
        f"{_validation_text(phase)}</p>"
        '<div class="table-wrap"><table class="tasks"><thead><tr><th scope="col">Estado</th>'
        '<th scope="col">Tarea</th><th scope="col">Responsable</th>'
        '<th scope="col">Terminada</th><th scope="col">Commit</th>'
        f"</tr></thead><tbody>{''.join(task_rows)}</tbody></table></div></details>"
    )


def _roadmap(data: PageData, current: Phase | None) -> str:
    rows = []
    several = len(stages(data.roadmap)) > 1
    stage = 0
    for index, phase in enumerate(data.roadmap.phases):
        if several and phase.stage != stage:
            stage = phase.stage
            stage_percent = display_percent(project_percent(data.roadmap, stage))
            rows.append(
                f'<tr class="stage-row"><th scope="rowgroup" colspan="6">'
                f"{_e(stage_name(stage).capitalize())} · {stage_percent} %</th></tr>"
            )
        status = phase_status(phase)
        percent = display_percent(phase_percent(phase))
        done = sum(1 for t in phase.tasks if t.state == "hecho")
        label = _phase_label(index, phase)
        row_class = ' class="is-current"' if phase is current else ""
        rows.append(
            f"<tr{row_class}>"
            f'<th scope="row"><a href="#fase-{_e(phase.id)}">{_e(label)}</a></th>'
            f"<td>{_status(PHASE_TONE[status], status.value)}</td>"
            f'<td class="bar-cell"><div class="bar">{_progress(percent, f"Progreso de la {label}")}'
            f'<span class="num">{percent} %</span></div></td>'
            f'<td class="num">{done}/{len(phase.tasks)}</td>'
            f'<td class="num">{phase.weight} %</td>'
            f"<td>{_validation_text(phase)}</td></tr>"
        )
    details = "".join(
        _phase_detail(i, p, data, p is current) for i, p in enumerate(data.roadmap.phases)
    )
    return f"""
<section id="hoja-de-ruta" class="section" aria-labelledby="hoja-t">
  <div class="section-head"><h2 id="hoja-t">Hoja de ruta</h2>
    <p class="muted">Todas las fases y sus tareas. Pulsa en una fase para ver el detalle.</p></div>
  <div class="card table-wrap">
    <table class="phases">
      <thead><tr><th scope="col">Fase</th><th scope="col">Estado</th><th scope="col">Progreso</th>
        <th scope="col" class="num">Tareas</th><th scope="col" class="num">Peso</th>
        <th scope="col">Validación</th></tr></thead>
      <tbody>{"".join(rows)}</tbody>
    </table>
  </div>
  {details}
</section>"""


def _quality(data: PageData) -> str:
    build = data.build
    tone, label = _build_text(build)
    iso_detail = ""
    if build and build.run:
        when = _time(build.run.date, format_datetime_short(build.run.date))
        iso_detail = (
            f'<p class="muted">{_e(build.run.workflow_name)} · {when}</p>'
            f"<p>{_link(build.run.url, 'Ver la ejecución en GitHub')}</p>"
        )
    elif build and build.error:
        iso_detail = f'<p class="muted">{_e(build.error)}</p>'
    iso_title = build.label if build else "Último build de la ISO"
    iso_card = (
        f'<div class="card"><h3>{_e(iso_title)}</h3>'
        f'<p class="big-status">{_status(tone, label)}</p>{iso_detail}</div>'
    )
    if data.ci is not None:
        ci = data.ci
        job_rows = []
        for job in ci.jobs:
            if job.status != "completed":
                job_label, job_tone = "En ejecución", "warning"
            else:
                job_label, job_tone = CONCLUSIONS.get(
                    job.conclusion or "", ("Desconocido", "neutral")
                )
            job_rows.append(
                f"<tr><td>{_link(job.url or None, job.name)}</td>"
                f"<td>{_status(job_tone, job_label)}</td>"
                f'<td class="num">{_e(format_duration(job.started, job.completed))}</td></tr>'
            )
        when = _time(ci.date, format_datetime_short(ci.date))
        ci_body = (
            f'<p class="muted">{_e(ci.workflow_name)} · {when} · commit '
            f'<span class="mono">{_e(ci.sha[:7])}</span> · '
            f"{_link(ci.url, 'ver en GitHub')}</p>"
            '<div class="table-wrap"><table><thead><tr><th scope="col">Job</th>'
            '<th scope="col">Resultado</th><th scope="col" class="num">Duración</th></tr>'
            f"</thead><tbody>{''.join(job_rows)}</tbody></table></div>"
        )
    else:
        ci_body = f'<p class="muted">{_e(data.ci_error or "Sin datos del CI.")}</p>'
    ci_card = f'<div class="card"><h3>Último build en main</h3>{ci_body}</div>'
    reports_card = _reports_card(data)
    return f"""
<section id="calidad" class="section" aria-labelledby="calidad-t">
  <div class="section-head"><h2 id="calidad-t">Calidad y CI</h2>
    <p class="muted">Cada cambio en main construye la imagen, pasa la prueba de humo, la
      publica firmada y genera la ISO.</p></div>
  <div class="two-col">{iso_card}{ci_card}</div>
  {reports_card}
</section>"""


def _reports_card(data: PageData) -> str:
    """Informes de pruebas en máquina virtual (docs/pruebas/)."""
    guide = "docs/pruebas-virtualbox.md"
    guide_link = (
        _link(f"{data.repo.url}/blob/main/{guide}", "lista de comprobación")
        if data.repo
        else _e(guide)
    )
    if not data.reports:
        body = '<p class="muted">Todavía no hay informes de pruebas.</p>'
    else:
        items = []
        for report in data.reports:
            url = f"{data.repo.url}/blob/main/{report.path}" if data.repo else None
            summary = f'<p class="note">{_e(report.summary)}</p>' if report.summary else ""
            items.append(
                f'<li><span class="report-date">{format_date(report.date)}</span>'
                f"<div>{_link(url, report.title)}{summary}</div></li>"
            )
        body = f'<ul class="reports">{"".join(items)}</ul>'
    return (
        '<div class="card"><h3>Pruebas en máquina virtual</h3>'
        f'<p class="muted">Instalación real desde la ISO y pruebas automáticas siguiendo la '
        f"{guide_link}. La validación final de cada fase la hacen Manu o Jorge.</p>"
        f"{body}</div>"
    )


def _team(roadmap: Roadmap) -> str:
    items = []
    for member in roadmap.team:
        role = f'<span class="muted">{_e(member.role)}</span>' if member.role else ""
        items.append(f"<li><strong>{_e(member.name)}</strong>{role}</li>")
    return "".join(items)


def render_page(data: PageData) -> str:
    roadmap = data.roadmap
    total = display_percent(project_percent(roadmap))
    tasks = [t for p in roadmap.phases for t in p.tasks]
    current = current_phase(roadmap)
    updated = data.generated_at
    source_link = (
        _link(f"{data.repo.url}/blob/main/{data.roadmap_path}", data.roadmap_path)
        if data.repo
        else _e(data.roadmap_path)
    )
    repo_link = f"<p>{_link(data.repo.url, 'Código fuente en GitHub')}</p>" if data.repo else ""
    title = f"{roadmap.name} — {roadmap.tagline}"
    team = data.team
    if team is not None:
        nav = (
            '<a href="#hoy">Hoy</a><a href="#equipo">Equipo</a><a href="#tablero">Tablero</a>'
            '<a href="#hoja-de-ruta">Hoja de ruta</a><a href="#novedades">Novedades</a>'
            '<a href="#calidad">Calidad</a><a href="#ias">Para IAs</a>'
        )
        top = (
            today_section(team, updated, _build_stat(data.build))
            + team_section(team, updated)
            + board_section(team)
            + _roadmap(data, current)
        )
        middle = _news(data) + _quality(data) + ai_section(data.repo.url if data.repo else None)
        sources = f" Ramas leídas: {_e(branch_names(team))}."
        home = "#hoy"
    else:
        nav = (
            '<a href="#resumen">Resumen</a><a href="#novedades">Novedades</a>'
            '<a href="#en-curso">En curso</a><a href="#hoja-de-ruta">Hoja de ruta</a>'
            '<a href="#calidad">Calidad</a><a href="#metodologia">Metodología</a>'
        )
        top = _summary(data, tasks, current)
        middle = _news(data) + _ongoing(data, current) + _roadmap(data, current) + _quality(data)
        sources = ""
        home = "#resumen"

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
<header class="topbar">
  <div class="wrap topbar-inner">
    <a class="brand" href="{home}"><img src="favicon.svg" alt="" width="28" height="28">
      <span class="brand-text"><strong>{_e(roadmap.name)}</strong>
        <span class="brand-sub">{_e(roadmap.tagline)}</span></span></a>
    <nav aria-label="Secciones">{nav}</nav>
  </div>
</header>
<main id="contenido" class="wrap">
  <div class="page-head">
    <h1>Progreso del proyecto</h1>
    <p class="muted">Actualizado el {_time(updated, format_datetime_long(updated))}.
      Se regenera con cada cambio en cualquier rama del equipo y cada hora.{sources}</p>
  </div>
  {top}
  {middle}
  <section id="metodologia" class="section" aria-labelledby="metodologia-t">
    <div class="section-head"><h2 id="metodologia-t">Metodología, privacidad y equipo</h2></div>
    <div class="three-col">
      <div class="card"><h3>Cómo se calcula</h3>
        <p>Tarea hecha = 100 %, en curso = 50 %, pendiente = 0 %. Cada fase es la media de sus
          tareas y el de cada etapa, la media de sus fases ponderada por su peso. El número
          grande es el de la última etapa.</p>
        <p>«Hecha» significa construida y probada. Una fase solo cuenta como
          <strong>Completada</strong> cuando una persona del equipo la ha probado y la ha
          validado; al 100 % sin validar aparece como «Pendiente de prueba».</p>
        <p>Fuente única: {source_link}.</p></div>
      <div class="card"><h3>Privacidad de esta página</h3>
        <p>No carga nada externo: sin cookies, sin analítica, sin fuentes ni scripts de
          terceros, y sin JavaScript. Lo impone una Content-Security-Policy y lo comprueba
          una prueba automática. Los datos de GitHub se piden al generarla, nunca desde tu
          navegador.</p>
        <p>Los mensajes de los cambios se publican sin direcciones de correo.</p></div>
      <div class="card"><h3>Equipo</h3><ul class="team">{_team(roadmap)}</ul>{repo_link}</div>
    </div>
  </section>
</main>
<footer class="wrap footer"><p>{_e(roadmap.name)} · software libre (Apache-2.0)</p></footer>
</body>
</html>
"""
