"""find_files: encontrar archivos por su nombre, tipo, fecha o carpeta (f10-archivos).

Nivel `leer`: solo mira nombres, tamaños y fechas dentro de la carpeta personal; no abre ningún
archivo. Nada oculto (`soia_core.files`, decisión 75).
"""

from __future__ import annotations

from collections.abc import Mapping

from soia_core import files, phrases
from soia_core.tool import Outcome, Plan

SHOWN = 8
ASKING = phrases.compile_phrase(
    "(busca|buscame|buscar|encuentra|encuentrame|encontrar|localiza|donde (esta|estan|tengo|guarde)"
    "|cual es|que es) {que}",
    lambda _: phrases.TEXT,
)


def understand(request: str) -> dict[str, object] | None:
    """«¿Dónde está la foto de la playa?», sin el modelo. Solo si dice que es un archivo y lo hay:
    «busca la factura de la luz» puede ser algo escrito dentro de un documento."""
    words = phrases.split(request)
    found = ASKING.match(words) if words else None
    if found is None:
        return None
    wanted = files.understand(str(found["que"]))
    if not wanted.named or not (wanted.words or wanted.folder or wanted.latest):
        return None
    return {"que": found["que"]} if files.matches(wanted) else None


def plan(args: Mapping[str, object]) -> Plan:
    return Plan(summary=f"Buscar «{args['que']}» entre tus archivos.")


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    found = files.find(str(args["que"]))
    result: dict[str, object] = {
        "encontrados": len(found),
        "archivos": [files.label(entry.path) for entry in found[:SHOWN]],
    }
    if not found:
        return Outcome(result=result, brief="No hay ningún archivo así en la carpeta personal.")
    if len(found) == 1:
        return Outcome(result=result, brief=f"Es {files.described(found[0])}.")
    lines = "\n".join(f"- {files.described(entry)}" for entry in found[:SHOWN])
    more = f"\nY {len(found) - SHOWN} más." if len(found) > SHOWN else ""
    return Outcome(result=result, brief=f"Hay {len(found)}:\n{lines}{more}")


def undo(undo_data: Mapping[str, object]) -> None:
    """No cambia nada: no hay nada que deshacer."""
