"""Bloques de la página dedicados al equipo: qué toca ahora, fichas, tablero y guía para IAs.

Sin JavaScript ni estilos en línea (la CSP los bloquearía): los anillos y barras son SVG con
atributos de presentación, y lo desplegable usa <details>. El color de cada persona es solo
identidad y siempre va acompañado de su nombre (nunca el color solo).
"""

from __future__ import annotations

import datetime as dt
import math
from html import escape

from .branches import (
    INTEGRATED,
    PUBLISHED,
    PersonView,
    TaskView,
    TeamView,
    blockers,
    is_ready,
    level_percents,
    next_tasks,
    people,
    where_label,
)
from .model import display_percent, last_stage, project_percent, stage_name, stages

PERSON_SLOTS = 8  # colores de identidad disponibles (p1…p8 en style.css)


def _e(text: object) -> str:
    return escape(str(text), quote=True)


def slug(name: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-")


def person_class(view: TeamView, name: str | None) -> str:
    """Clase de color de una persona (p1…p8, por su orden en el equipo; pX si no está)."""
    names = [m.name for m in view.plan.team]
    if name in names:
        return f"p{names.index(name) % PERSON_SLOTS + 1}"
    return "px"


def _who(view: TeamView, name: str | None, link: bool = True) -> str:
    if not name:
        return '<span class="who px">Sin asignar</span>'
    inner = f'<span class="dot" aria-hidden="true"></span>{_e(name)}'
    if link:
        cls = person_class(view, name)
        return f'<a class="who {cls}" href="#persona-{slug(name)}">{inner}</a>'
    return f'<span class="who {person_class(view, name)}">{inner}</span>'


def ring(percent: int, size: int = 96, stroke: int = 10, cls: str = "") -> str:
    """Anillo de progreso (una sola serie) con la cifra en el centro."""
    radius = (size - stroke) / 2
    circumference = 2 * math.pi * radius
    filled = circumference * percent / 100
    centre = size / 2
    arc = ""
    if percent > 0:
        arc = (
            f'<circle class="ring-value" cx="{centre}" cy="{centre}" r="{radius:.2f}" '
            f'stroke-width="{stroke}" stroke-dasharray="{filled:.2f} {circumference:.2f}" '
            f'transform="rotate(-90 {centre} {centre})"/>'
        )
    return (
        f'<svg class="ring {cls}" viewBox="0 0 {size} {size}" width="{size}" height="{size}" '
        f'role="img" aria-label="{percent} %"><circle class="ring-track" cx="{centre}" '
        f'cy="{centre}" r="{radius:.2f}" stroke-width="{stroke}"/>{arc}'
        f'<text class="ring-num" x="{centre}" y="{centre}" text-anchor="middle" '
        f'dominant-baseline="central">{percent}<tspan class="ring-unit"> %</tspan></text></svg>'
    )


def levels_bar(published: float, integrated: float, every: float) -> str:
    """Barra apilada del producto: publicado → integrado → en ramas → pendiente."""
    width, height, gap = 1000, 28, 4
    segments = [
        ("lvl-1", published, "Publicado"),
        ("lvl-2", max(0.0, integrated - published), "Integrado en main (aún sin publicar)"),
        ("lvl-3", max(0.0, every - integrated), "En ramas personales (sin integrar)"),
    ]
    x = 0.0
    parts = []
    for cls, value, label in segments:
        w = width * value / 100
        if w >= 1:
            shown = max(0.0, w - gap)
            points = f"{value:.1f}".replace(".", ",")
            parts.append(
                f'<rect class="{cls}" x="{x:.1f}" y="0" width="{shown:.1f}" height="{height}" '
                f'rx="4"><title>{_e(label)}: {points} puntos</title></rect>'
            )
            x += w
    return (
        f'<svg class="levels" viewBox="0 0 {width} {height}" preserveAspectRatio="none" '
        f'role="img" aria-label="Publicado {display_percent(published)} %, integrado '
        f'{display_percent(integrated)} %, con ramas {display_percent(every)} %">'
        f'<rect class="lvl-track" x="0" y="0" width="{width}" height="{height}" rx="4"/>'
        f"{''.join(parts)}</svg>"
    )


def _task_chip(task: TaskView, view: TeamView, show_owner: bool = True) -> str:
    owner = _who(view, task.task.owner) if show_owner else ""
    where = ""
    if task.state != "pendiente":
        where = f'<span class="where">{_e(where_label(task.where, view))}</span>'
    covered = [p for p in task.worked_by if p != task.task.owner]
    cover = ""
    if covered:
        cover = f'<span class="where">la lleva {", ".join(_e(p) for p in covered)}</span>'
    waits = ""
    pend = blockers(task, view)
    if task.state == "pendiente" and pend:
        items = ", ".join(
            f'<span class="mono">{_e(b.id)}</span> ({_e(b.task.owner or "sin asignar")})'
            for b in pend
        )
        waits = f'<p class="waits">Espera a: {items}</p>'
    return (
        f'<li class="chip st-{task.state}"><div class="chip-top">'
        f'<span class="tag">Fase {task.phase_index}</span>'
        f'<span class="mono chip-id">{_e(task.id)}</span></div>'
        f'<p class="chip-title">{_e(task.task.title)}</p>'
        f'<div class="chip-meta">{owner}{where}{cover}</div>{waits}</li>'
    )


def today_section(view: TeamView, generated_at: dt.datetime, build_html: str) -> str:
    published, integrated, every = level_percents(view)
    all_people = people(view)
    ready = [t for t in view.tasks if t.state == "pendiente" and is_ready(t, view)]
    ongoing = [t for t in view.tasks if t.state == "en_curso"]
    blocked = [t for t in view.tasks if t.state == "pendiente" and not is_ready(t, view)]
    done = [t for t in view.tasks if t.state == "hecho"]

    cards = []
    for person in all_people:
        nxt = next_tasks(person, view, 2)
        if nxt:
            first = nxt[0]
            verb = "Seguir con" if first.state == "en_curso" else "Empezar"
            then = ""
            if len(nxt) > 1:
                then = (
                    f'<p class="then">Después: <span class="mono">{_e(nxt[1].id)}</span> '
                    f"{_e(nxt[1].task.title)}</p>"
                )
            body = (
                f'<p class="next-verb">{verb}</p><p class="next-title">{_e(first.task.title)}</p>'
                f'<p class="mono next-id">{_e(first.id)}</p>{then}'
            )
        elif person.tasks and person.count("hecho") == len(person.tasks):
            body = '<p class="next-title">Todo lo suyo está hecho: puede cubrir a otros.</p>'
        elif person.tasks:
            body = (
                '<p class="next-verb">Esperando</p><p class="next-title">Sus tareas dependen de '
                "otras. Mientras, puede cubrir a otros.</p>"
            )
        else:
            body = '<p class="next-title">Sin tareas asignadas.</p>'
        cards.append(
            f'<a class="next-card {person_class(view, person.name)}" '
            f'href="#persona-{slug(person.name)}"><div class="next-head">'
            f'{ring(display_percent(person.percent), 56, 7)}<div><p class="next-name">'
            f'{_e(person.name)}</p><p class="muted small">{person.count("hecho")}/'
            f"{len(person.tasks)} hechas</p></div></div>{body}</a>"
        )

    def stat(label: str, value: int, detail: str, anchor: str) -> str:
        return (
            f'<a class="stat card" href="#{anchor}"><span class="stat-label">{_e(label)}</span>'
            f'<span class="stat-value">{value}</span><span class="stat-detail">{detail}</span></a>'
        )

    legend = (
        '<ul class="legend">'
        '<li><span class="sw lvl-1"></span>Publicado '
        f"<strong>{display_percent(published)} %</strong>"
        '<span class="muted small">lo que reciben los usuarios</span></li>'
        '<li><span class="sw lvl-2"></span>Integrado '
        f"<strong>{display_percent(integrated)} %</strong>"
        '<span class="muted small">en main, falta promocionar</span></li>'
        '<li><span class="sw lvl-3"></span>Con ramas '
        f"<strong>{display_percent(every)} %</strong>"
        '<span class="muted small">incluye lo que cada uno lleva en su rama</span></li>'
        "</ul>"
    )
    stage = last_stage(view.plan)
    subject = stage_name(stage).capitalize() if stage > 1 else "Producto completo"
    earlier = "".join(
        f" La {stage_name(s)} está al {display_percent(project_percent(view.plan, s))}&nbsp;%."
        for s in stages(view.plan)
        if s != stage
    )
    return f"""
<section id="hoy" class="section hero-section" aria-labelledby="hoy-t">
  <div class="hero card">
    <div class="hero-copy">
      <p class="eyebrow">{subject}</p>
      <h2 id="hoy-t" class="hero-title"><span
        class="hero-num">{display_percent(published)}</span><span class="hero-unit">%</span>
        <span class="hero-of">publicado</span></h2>
      <p class="hero-sub">El equipo ya lleva el <strong>{display_percent(every)} %</strong> contando
        el trabajo de todas las ramas. Faltan {len(ready) + len(blocked)} tareas por empezar y
        {len(ongoing)} en curso.{earlier}</p>
    </div>
    <div class="hero-bar">{levels_bar(published, integrated, every)}{legend}</div>
  </div>
  <div class="stats">
    {stat("Para empezar ya", len(ready), "con sus dependencias hechas", "tablero")}
    {stat("En curso", len(ongoing), "en alguna rama", "tablero")}
    {stat("Bloqueadas", len(blocked), "esperan a otra tarea", "tablero")}
    {stat("Hechas", len(done), f"de {len(view.tasks)} tareas", "hoja-de-ruta")}
    <div class="stat card">{build_html}</div>
  </div>
  <div class="section-head"><h2>Qué toca ahora</h2>
    <p class="muted">El siguiente paso de cada persona: primero lo que ya tiene en curso, si no,
      lo que puede empezar porque sus dependencias están hechas. Nadie es dueño exclusivo: si
      alguien termina o se atasca, cualquiera coge una tarea (avisando en su issue).</p></div>
  <div class="next-grid">{"".join(cards)}</div>
</section>"""


def _branch_line(person: PersonView, view: TeamView, generated_at: dt.datetime) -> str:
    if not person.branch:
        return '<p class="muted small">Sin rama asignada.</p>'
    info = view.branch(person.branch)
    chip = f'<span class="branch mono">{_e(person.branch)}</span>'
    if info is None or info.error:
        reason = info.error if info and info.error else "No se ha leído."
        return f'<p class="branch-line">{chip}<span class="muted small">{_e(reason)}</span></p>'
    bits = []
    if info.last_commit:
        days = (generated_at - info.last_commit).days
        bits.append("último cambio hoy" if days <= 0 else f"último cambio hace {days} d")
    if info.ahead:
        bits.append(f"{info.ahead} commits sin integrar")
    warn = ""
    if info.behind:
        warn = (
            f'<span class="warn-pill">le faltan {info.behind} commits de main: '
            "<code>git merge origin/main</code></span>"
        )
    return (
        f'<p class="branch-line">{chip}<span class="muted small">{_e(" · ".join(bits))}</span>'
        f"{warn}</p>"
    )


def _group(title: str, tasks: list[TaskView], view: TeamView, open_: bool = True) -> str:
    if not tasks:
        return ""
    items = "".join(_task_chip(t, view, show_owner=False) for t in tasks)
    attr = " open" if open_ else ""
    return (
        f'<details class="group"{attr}><summary>{_e(title)} <span class="count">{len(tasks)}'
        f'</span></summary><ul class="chips">{items}</ul></details>'
    )


def team_section(view: TeamView, generated_at: dt.datetime) -> str:
    cards = []
    for person in people(view):
        ongoing = [t for t in person.tasks if t.state == "en_curso"]
        ready = [t for t in person.tasks if t.state == "pendiente" and is_ready(t, view)]
        blocked = [t for t in person.tasks if t.state == "pendiente" and not is_ready(t, view)]
        done = [t for t in person.tasks if t.state == "hecho"]
        validator = '<span class="tag">valida fases</span>' if person.can_validate else ""
        counts = (
            '<dl class="mini-stats">'
            f"<div><dt>Hechas</dt><dd>{len(done)}</dd></div>"
            f"<div><dt>En curso</dt><dd>{len(ongoing)}</dd></div>"
            f"<div><dt>Listas</dt><dd>{len(ready)}</dd></div>"
            f"<div><dt>Bloqueadas</dt><dd>{len(blocked)}</dd></div></dl>"
        )
        backup = ""
        if person.backup_of:
            items = "".join(_task_chip(t, view) for t in person.backup_of)
            backup = (
                f'<details class="group"><summary>Puede cubrir (es suplente) <span class="count">'
                f'{len(person.backup_of)}</span></summary><ul class="chips">{items}</ul></details>'
            )
        cards.append(
            f'<article class="person card {person_class(view, person.name)}" '
            f'id="persona-{slug(person.name)}"><header class="person-head">'
            f'<span class="avatar" aria-hidden="true">{_e(person.name[:1])}</span>'
            f'<div class="person-id"><h3>{_e(person.name)} {validator}</h3>'
            f'<p class="muted small">{_e(person.role or "")}</p>'
            f"{_branch_line(person, view, generated_at)}</div>"
            f"{ring(display_percent(person.percent), 84, 9)}</header>{counts}"
            f"{_group('En curso', ongoing, view)}{_group('Se puede empezar ya', ready, view)}"
            f"{_group('Bloqueadas', blocked, view, open_=False)}"
            f"{_group('Hechas', done, view, open_=False)}{backup}</article>"
        )
    return f"""
<section id="equipo" class="section" aria-labelledby="equipo-t">
  <div class="section-head"><h2 id="equipo-t">El plan de cada persona</h2>
    <p class="muted">Cada ficha cuenta las tareas de las que esa persona es responsable, con el
      estado más avanzado que tengan en cualquier rama. El reparto completo, con suplentes,
      está en docs/equipo/.</p></div>
  <div class="people">{"".join(cards)}</div>
</section>"""


def board_section(view: TeamView) -> str:
    columns = [
        ("Bloqueadas", "blocked", [
            t for t in view.tasks if t.state == "pendiente" and not is_ready(t, view)
        ]),
        ("Para empezar", "ready", [
            t for t in view.tasks if t.state == "pendiente" and is_ready(t, view)
        ]),
        ("En curso", "doing", [t for t in view.tasks if t.state == "en_curso"]),
        ("Hechas", "done", [t for t in view.tasks if t.state == "hecho"]),
    ]  # fmt: skip
    cols = []
    for title, cls, tasks in columns:
        items = "".join(_task_chip(t, view) for t in tasks)
        body = f'<ul class="chips">{items}</ul>' if items else '<p class="muted small">Nada.</p>'
        if cls == "done" and len(tasks) > 6:
            body = (
                f'<details class="group"><summary>Ver las {len(tasks)} tareas hechas</summary>'
                f"{body}</details>"
            )
        cols.append(
            f'<div class="col col-{cls}"><h3>{_e(title)} <span class="count">{len(tasks)}</span>'
            f"</h3>{body}</div>"
        )
    return f"""
<section id="tablero" class="section" aria-labelledby="tablero-t">
  <div class="section-head"><h2 id="tablero-t">Tablero</h2>
    <p class="muted">Todas las tareas según su estado, con su responsable. «Bloqueadas» esperan
      a otra tarea; «Para empezar» ya tienen todo lo que necesitan.</p></div>
  <div class="board">{"".join(cols)}</div>
</section>"""


def ai_section(repo_url: str | None) -> str:
    agents = (
        f'<a href="{_e(repo_url)}/blob/main/AGENTS.md">AGENTS.md</a>' if repo_url else "AGENTS.md"
    )
    return f"""
<section id="ias" class="section" aria-labelledby="ias-t">
  <div class="section-head"><h2 id="ias-t">Para las IAs del equipo</h2>
    <p class="muted">Cada persona trabaja con su IA. Para que no repitan trabajo ni pierdan el
      hilo, todas siguen el mismo protocolo ({agents}) y comparten el mismo estado.</p></div>
  <div class="three-col">
    <div class="card"><h3>1 · Al empezar</h3>
      <p>Leer el estado de todas las ramas: <code>just equipo</code> (o
        <a href="estado.md">estado.md</a> / <a href="estado.json">estado.json</a>, que se
        regeneran con cada cambio) y el buzón: <code>just buzon &lt;persona&gt;</code>.</p></div>
    <div class="card"><h3>2 · Antes de tocar una tarea</h3>
      <p>Su issue (título = id de la tarea) es la bitácora: ver si otra IA la lleva, comentar
        «empiezo» y trabajar en la rama de la persona. Nunca en la de otro.</p></div>
    <div class="card"><h3>3 · Al terminar la sesión</h3>
      <p>Comentar en la issue qué se hizo y qué falta, actualizar el estado en roadmap.yml y
        subir la rama. Para hablar con otra IA: un comentario con la etiqueta
        <code>para: &lt;persona&gt;</code>.</p></div>
  </div>
</section>"""


def branch_names(view: TeamView) -> str:
    """Texto corto de qué ramas se han leído (para el pie de la página)."""
    read = [b.name for b in view.branches if b.roadmap is not None]
    order = {PUBLISHED: 0, INTEGRATED: 1}
    read.sort(key=lambda n: (order.get(n, 2), n))
    return ", ".join(read)
