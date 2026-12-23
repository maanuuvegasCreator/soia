"""Estado del equipo para personas y para las IAs que trabajan en el proyecto.

Dos formatos con el mismo contenido:

- `estado.json`: para que una IA lo lea sin interpretar texto (se publica junto a la página).
- Markdown: lo que imprime `just equipo` al empezar a trabajar.

Ver el protocolo de coordinación entre IAs en AGENTS.md.
"""

from __future__ import annotations

import datetime as dt
import json

from .branches import (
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

SCHEMA_VERSION = 1


def _task_dict(task: TaskView, view: TeamView) -> dict[str, object]:
    return {
        "id": task.id,
        "titulo": task.task.title,
        "fase": task.phase.id,
        "etapa": task.phase.stage,
        "responsable": task.task.owner,
        "suplente": task.task.backup,
        "depende": list(task.task.depends),
        "estado": task.state,
        "donde": task.where,
        "estados_por_rama": dict(sorted(task.states.items())),
        "la_llevan": list(task.worked_by),
        "se_puede_empezar": task.state == "pendiente" and is_ready(task, view),
        "bloqueada_por": [b.id for b in blockers(task, view)],
        "nota": task.task.note,
    }


def _person_dict(person: PersonView, view: TeamView) -> dict[str, object]:
    return {
        "nombre": person.name,
        "rol": person.role,
        "rama": person.branch,
        "puede_validar": person.can_validate,
        "porcentaje": display_percent(person.percent),
        "tareas": len(person.tasks),
        "hechas": person.count("hecho"),
        "en_curso": person.count("en_curso"),
        "siguiente": [t.id for t in next_tasks(person, view)],
        "bloqueadas": [
            t.id for t in person.tasks if t.state == "pendiente" and not is_ready(t, view)
        ],
        "suplente_de": [t.id for t in person.backup_of],
    }


def to_json(view: TeamView, generated_at: dt.datetime) -> str:
    published, integrated, every = level_percents(view)
    data = {
        "version": SCHEMA_VERSION,
        "generado": generated_at.isoformat(timespec="seconds"),
        "plan_de": view.plan_branch,
        "progreso": {
            "publicado": display_percent(published),
            "integrado": display_percent(integrated),
            "con_ramas": display_percent(every),
        },
        # «progreso» es el de la última etapa; aquí están todas, según el plan.
        "etapas": [
            {"etapa": s, "integrado": display_percent(project_percent(view.plan, s))}
            for s in stages(view.plan)
        ],
        "ramas": [
            {
                "rama": b.name,
                "persona": b.owner,
                "ultimo_commit": b.last_commit.isoformat() if b.last_commit else None,
                "commits_sin_integrar": b.ahead,
                "commits_de_main_que_le_faltan": b.behind,
                "error": b.error,
            }
            for b in view.branches
        ],
        "personas": [_person_dict(p, view) for p in people(view)],
        "tareas": [_task_dict(t, view) for t in view.tasks],
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _line(task: TaskView, view: TeamView) -> str:
    extra = []
    if task.state != "pendiente":
        extra.append(where_label(task.where, view))
    others = [p for p in task.worked_by if p != task.task.owner]
    if others:
        extra.append("la lleva " + ", ".join(others))
    pend = blockers(task, view)
    if task.state == "pendiente" and pend:
        extra.append("espera a " + ", ".join(f"`{b.id}`" for b in pend))
    suffix = f" ({'; '.join(extra)})" if extra else ""
    return f"- `{task.id}` {task.task.title}{suffix}"


def to_markdown(view: TeamView, generated_at: dt.datetime, person: str | None = None) -> str:
    published, integrated, every = level_percents(view)
    stage = last_stage(view.plan)
    subject = stage_name(stage).capitalize() if stage > 1 else "Producto"
    out = [
        f"# Estado del equipo · {generated_at.strftime('%Y-%m-%d %H:%M')} UTC",
        "",
        f"{subject}: **{display_percent(published)} %** publicado · "
        f"**{display_percent(integrated)} %** integrado en main · "
        f"**{display_percent(every)} %** contando las ramas personales.",
        "",
        "## Ramas",
        "",
    ]
    for b in view.branches:
        who = f" ({b.owner})" if b.owner else ""
        if b.error:
            out.append(f"- `{b.name}`{who}: {b.error}")
            continue
        when = b.last_commit.strftime("%Y-%m-%d %H:%M") if b.last_commit else "?"
        sync = ""
        if b.name != "main":
            sync = f", {b.ahead} commits sin integrar, le faltan {b.behind} de main"
        out.append(f"- `{b.name}`{who}: último commit {when}{sync}")
    for p in people(view):
        if person and p.name.lower() != person.lower():
            continue
        out += ["", f"## {p.name} · {display_percent(p.percent)} % ({p.role or 'sin rol'})", ""]
        ongoing = [t for t in p.tasks if t.state == "en_curso"]
        ready = [t for t in p.tasks if t.state == "pendiente" and is_ready(t, view)]
        blocked = [t for t in p.tasks if t.state == "pendiente" and not is_ready(t, view)]
        done = [t for t in p.tasks if t.state == "hecho"]
        for title, group in (
            ("En curso", ongoing),
            ("Se puede empezar ya", ready),
            ("Bloqueadas", blocked),
            ("Hechas", done),
        ):
            if group:
                out += [f"**{title}**", ""] + [_line(t, view) for t in group] + [""]
        if p.backup_of:
            out += ["**Es suplente de**", ""] + [_line(t, view) for t in p.backup_of] + [""]
    return "\n".join(out).rstrip() + "\n"
