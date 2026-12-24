"""create_reminder: avisar de algo a su hora (f10-recordatorios).

Nivel `usuario`: solo se crea si la persona lo confirma, viendo ya el día y la hora exactos.
Deshacer lo quita. El modelo copia el «cuándo» tal como se lo dicen; lo interpreta
`soia_core.when`, porque el modelo no sabe qué día es (decisión 70).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict
from datetime import datetime

from soia_core import phrases
from soia_core.reminders import ReminderError, Reminders, from_dict, new
from soia_core.tool import ArgumentError, Outcome, Plan
from soia_core.when import WhenError, day_text, parse, split

# Cómo se pide un aviso. Lo de dentro lo separa `when.split`.
ASKING = [
    phrases.compile_phrase(phrase, lambda _: phrases.TEXT)
    for phrase in (
        "[que] [me] (recuerdame|recordarme|recordar|recuerdes) {todo}",
        "[que] [me] (avisame|avisarme|avisar|avises) {todo}",
        "(pon|ponme|poner|ponerme|crea|creame|crear) (un recordatorio|un aviso) {todo}",
        "(pon|ponme|poner|ponerme|crea|creame|crear) (una|la) alarma {alarma}",
        "(despiertame|despertarme) {alarma}",
        "{todo} (avisame|recuerdamelo)",
        "{antes} (recuerdame|avisame) {todo}",
    )
]


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def understand(request: str) -> dict[str, object] | None:
    """«Recuérdame a las 6 llamar al médico», sin el modelo. Si falta cuándo, `plan` lo dice."""
    words = phrases.split(request)
    found = next((f for p in ASKING if words and (f := p.match(words))), None)
    if found is None:
        return None
    alarm = "alarma" in found
    said = str(found["alarma" if alarm else "todo"])
    if "antes" in found:  # «todos los lunes a las 9, recuérdame regar»: delante, solo el cuándo
        before = split(str(found["antes"]))
        if before is None or before[1]:
            return None
        said = f"{found['antes']} {said}"
    parts = split(said)
    if parts is None:
        return None
    when, what = parts
    return {"texto": what or ("Alarma" if alarm else "Aviso"), "cuando": when}


def plan(args: Mapping[str, object]) -> Plan:
    if not str(args["cuando"]).strip():
        raise ArgumentError(
            "falta decir cuándo, p. ej. «recuérdame a las 6 llamar al médico»",
            hint="Pregúntale cuándo",
        )
    now = datetime.now()
    try:
        when = parse(str(args["cuando"]), now)
        reminder = new(_capital(str(args["texto"]).strip()), when)
    except WhenError as exc:
        raise ArgumentError(str(exc), hint="Si no lo ha dicho, pregúntale cuándo") from exc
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
