"""create_reminder: avisar de algo a su hora (f10-recordatorios).

Nivel `usuario`: solo se crea si la persona lo confirma, viendo ya el día y la hora exactos.
Deshacer lo quita. El modelo copia el «cuándo» tal como se lo dicen; lo interpreta
`soia_core.when`, porque el modelo no sabe qué día es (decisión 70).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict
from datetime import datetime

from soia_core.reminders import ReminderError, Reminders, from_dict, new
from soia_core.tool import ArgumentError, Outcome, Plan
from soia_core.when import WhenError, day_text, parse


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def plan(args: Mapping[str, object]) -> Plan:
    now = datetime.now()
    try:
        when = parse(str(args["cuando"]), now)
        reminder = new(_capital(str(args["texto"]).strip()), when)
    except WhenError as exc:
        raise ArgumentError(f"{exc}. Si no lo ha dicho, pregúntale cuándo") from exc
    except ReminderError as exc:
        raise ArgumentError(str(exc)) from exc
    # Al confirmar vale lo que se ha enseñado: «en 20 minutos» no se corre mientras se decide.
    fixed = reminder.when(now) if when.frequency else f"{when.moment:%Y-%m-%d %H:%M}"
    changes = ["Saldrá un aviso en la pantalla. Con el equipo apagado, saldrá al encenderlo."]
    if when.frequency:
        changes.insert(0, f"La primera vez, {day_text(when.moment, now)}.")
    return Plan(
        summary=f"Recordarte «{reminder.texto}» {reminder.when(now)}.",
        changes=tuple(changes),
        undo_data=asdict(reminder),
        fixed_arguments={"texto": reminder.texto, "cuando": fixed},
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    assert plan.undo_data is not None
    reminder = from_dict(plan.undo_data)
    try:
        Reminders().add(reminder)
    except ReminderError as exc:
        raise ValueError(str(exc)) from exc
    return Outcome(
        result={"recordatorio": reminder.texto, "cuando": reminder.when()},
        undo_data={"id": reminder.id},
    )


def undo(undo_data: Mapping[str, object]) -> None:
    Reminders().remove(str(undo_data["id"]))
