"""remember_expression: recordar cómo llama la persona a algo (f6-expresiones-memoria, decisión 53).

Nivel `usuario`: solo se guarda si la persona lo confirma, y se puede deshacer. Se guarda en la
misma memoria local que `remember_preference` (se ve y se borra desde la app), siempre con la
forma «expresión» significa lo que quiere decir. Con esa forma, el agente traduce la expresión
en las peticiones antes de preguntar al modelo (`memory.apply_memory`).
"""

from __future__ import annotations

from collections.abc import Mapping

from soia_core.memory import DEFINITION, Memory, definition_text, same_expression
from soia_core.tool import ArgumentError, Outcome, Plan


def _text(args: Mapping[str, object]) -> str:
    expression = str(args["expresion"])
    meaning = str(args["significado"])
    text = definition_text(expression, meaning)
    if not any(c.isalnum() for c in expression) or DEFINITION.match(text) is None:
        raise ArgumentError(
            "la expresión y su significado tienen que llevar texto, sin comillas angulares"
        )
    return text


def plan(args: Mapping[str, object]) -> Plan:
    text = _text(args)
    return Plan(
        summary=f"Recordar: {text}.",
        changes=(
            "Cuando lo digas, lo entenderé así. Se guarda solo en este equipo y lo puedes ver "
            "y borrar desde el Asistente.",
        ),
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    text = _text(args)
    memory = Memory()
    # Si la expresión ya significaba otra cosa, la nueva la sustituye (si no, ganaría la vieja).
    replaced = [i for i in memory.items() if same_expression(i.texto, text)]
    for old in replaced:
        memory.remove(old.id)
    item = memory.add(text)
    # Lo necesario para deshacer solo se sabe al guardar (el id de lo guardado).
    return Outcome(
        result={"recordado": item.texto},
        undo_data={"id": item.id, "antes": [old.texto for old in replaced]},
    )


def undo(undo_data: Mapping[str, object]) -> None:
    memory = Memory()
    memory.remove(str(undo_data["id"]))
    before = undo_data.get("antes")
    for text in before if isinstance(before, list) else []:
        memory.add(str(text))
