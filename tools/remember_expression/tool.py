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

# Palabras demasiado comunes para ser una expresión propia (se traducirían en cualquier frase).
TOO_COMMON = frozenset(
    {"del", "las", "los", "una", "uno", "que", "con", "por", "para", "mis", "sus", "pon"}
)


def _text(args: Mapping[str, object]) -> str:
    expression = str(args["expresion"])
    meaning = str(args["significado"])
    text = definition_text(expression, meaning)
    if DEFINITION.match(text) is None:
        raise ArgumentError("la expresión y su significado tienen que llevar texto")
    plain = " ".join(expression.casefold().split()).strip(" .«»")
    if sum(c.isalnum() for c in plain) < 3 or plain in TOO_COMMON:
        raise ArgumentError("la expresión es demasiado corta o demasiado común para recordarla")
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
    if not memory.remove(str(undo_data["id"])):
        return  # ya se había olvidado desde la app: no se resucita lo anterior
    before = undo_data.get("antes")
    for text in before if isinstance(before, list) else []:
        # Solo si nadie ha vuelto a definir esa expresión entre medias (si no, se contradicen).
        if not any(same_expression(i.texto, str(text)) for i in memory.items()):
            memory.add(str(text))
