"""list_routines: qué rutinas (f6-automatizaciones) y recordatorios hay. Solo lectura."""

from __future__ import annotations

from collections.abc import Mapping

from soia_core.reminders import ReminderError, Reminders
from soia_core.routines import RoutineError, Routines
from soia_core.tool import Outcome, Plan


def brief(routines: list[dict[str, object]], reminders: list[dict[str, object]]) -> str:
    """Lo mismo, como se le cuenta al modelo."""
    if not routines and not reminders:
        return "No hay ninguna rutina ni ningún recordatorio."
    lines = []
    if routines:
        listed = "; ".join(
            f"«{r['nombre']}», {r['cuando']}{' (en pausa)' if r['en_pausa'] else ''}"
            for r in routines
        )
        lines.append(f"Rutinas: {listed}.")
    if reminders:
        listed = "; ".join(f"«{r['nombre']}», {r['cuando']}" for r in reminders)
        lines.append(f"Recordatorios: {listed}.")
    return " ".join(lines)


def plan(args: Mapping[str, object]) -> Plan:
    return Plan(summary="Consultar las rutinas y los recordatorios.")


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    try:
        saved, reminders = Routines().public(), Reminders().public()
    except (RoutineError, ReminderError) as exc:
        raise ValueError(str(exc)) from exc
    routines = [
        {
            "nombre": r["nombre"],
            "herramienta": r["herramienta"],
            "argumentos": r["argumentos"],
            "cuando": r["cuando"],
            "proxima": r["proxima"],
            "ultima": r["ultima"],
            "en_pausa": r["pausada"],
        }
        for r in saved
    ]
    return Outcome(
        result={"rutinas": routines, "recordatorios": reminders, "total": len(routines)},
        brief=brief(routines, reminders),
    )


def undo(undo_data: Mapping[str, object]) -> None:
    return None
