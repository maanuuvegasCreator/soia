"""delete_routine: quitar una rutina (f6-automatizaciones). Deshacer la vuelve a poner."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict

from soia_core.routines import RoutineError, Routines, from_dict
from soia_core.tool import Outcome, Plan


def plan(args: Mapping[str, object]) -> Plan:
    routine = Routines().find(str(args["rutina"]))
    if routine is None:
        raise ValueError(f"no hay ninguna rutina «{args['rutina']}»")
    return Plan(
        summary=f"Quitar la rutina «{routine.nombre}» ({routine.when()}).",
        changes=("Deja de hacerse sola. Lo que ya hizo sigue en el historial.",),
        undo_data=asdict(routine),  # tal como está, para poder volver a ponerla
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    assert plan.undo_data is not None
    removed = Routines().remove(str(plan.undo_data["id"]))
    if removed is None:
        raise ValueError("esa rutina ya no existía")
    return Outcome(result={"quitada": removed.nombre})


def undo(undo_data: Mapping[str, object]) -> None:
    try:
        Routines().add(from_dict(undo_data))
    except RoutineError as exc:
        raise ValueError(str(exc)) from exc
