"""remember_preference: recordar una preferencia de la persona (f4-memoria-preferencias).

Nivel `usuario`: solo se guarda si la persona lo confirma, y se puede deshacer. La memoria es
local (~/.local/state/soia/memoria.json, 0600), se ve entera en la app y se puede borrar.
"""

from __future__ import annotations

from collections.abc import Mapping

from soia_core.memory import Memory
from soia_core.tool import Outcome, Plan


def plan(args: Mapping[str, object]) -> Plan:
    text = " ".join(str(args["preferencia"]).split())
    return Plan(
        summary=f"Recordar: «{text}».",
        changes=("Se guarda solo en este equipo y lo puedes ver y borrar desde el Asistente.",),
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    item = Memory().add(str(args["preferencia"]))
    # Lo necesario para deshacer solo se sabe al guardar (el id de lo guardado).
    return Outcome(result={"recordado": item.texto}, undo_data={"id": item.id})


def undo(undo_data: Mapping[str, object]) -> None:
    Memory().remove(str(undo_data["id"]))
