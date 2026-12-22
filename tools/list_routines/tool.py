"""list_routines: qué rutinas hay (f6-automatizaciones). Solo lectura."""

from __future__ import annotations

from collections.abc import Mapping

from soia_core.routines import Routines
from soia_core.tool import Outcome, Plan


def brief(routines: list[dict[str, object]]) -> str:
    """Lo mismo, como se le cuenta al modelo."""
    if not routines:
        return "No hay ninguna rutina."
    return "Rutinas: " + "; ".join(
        f"«{r['nombre']}», {r['cuando']}{' (en pausa)' if r['en_pausa'] else ''}" for r in routines
    )


def plan(args: Mapping[str, object]) -> Plan:
    return Plan(summary="Consultar las rutinas.")


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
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
        for r in Routines().public()
    ]
    return Outcome(result={"rutinas": routines, "total": len(routines)}, brief=brief(routines))


def undo(undo_data: Mapping[str, object]) -> None:
    return None
