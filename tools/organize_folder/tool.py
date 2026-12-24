"""organize_folder: ordenar los archivos sueltos de una carpeta por tipo (f10-archivos).

Nivel `usuario`, reversible. Solo mueve lo que está suelto: no entra en las subcarpetas que haya ni
toca lo que no sabe qué es, los accesos directos o las descargas a medias (`soia_core.files`,
decisión 75).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from pathlib import Path

from soia_core import files, phrases
from soia_core.tool import ArgumentError, Outcome, Plan

ASKING = phrases.compile_phrase(
    "(ordena|ordename|ordenar|organiza|organizame|organizar|clasifica|clasificar) {carpeta}",
    lambda _: phrases.TEXT,
)


def understand(request: str) -> dict[str, object] | None:
    """«Ordena Descargas», sin el modelo, si es una carpeta que hay."""
    words = phrases.split(request)
    found = ASKING.match(words) if words else None
    if found is None:
        return None
    try:
        _folder(str(found["carpeta"]))
    except ArgumentError:
        return None
    return found


def _folder(text: str) -> Path:
    folder = files.folder(text)
    if folder == files.home():
        raise ArgumentError("la carpeta personal entera no se ordena", "Pregúntale qué carpeta")
    return folder


def plan(args: Mapping[str, object]) -> Plan:
    folder = _folder(str(args["carpeta"]))
    groups = files.by_type(folder)
    planned = files.moves(list(groups), {path: folder / group for path, group in groups.items()})
    counts = Counter(groups.values())
    loose = "un archivo suelto" if len(planned) == 1 else f"{len(planned)} archivos sueltos"
    return Plan(
        summary=f"Ordenar {files.label(folder)}: {loose}, por tipo.",
        changes=tuple(f"{group}: {number}" for group, number in counts.most_common()),
        undo_data=files.undo_data(planned),
        already="" if planned else f"En {files.label(folder)} no hay nada suelto que ordenar.",
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    assert plan.undo_data is not None
    return Outcome(result={"movidos": len(files.move(plan.undo_data))})


def undo(undo_data: Mapping[str, object]) -> None:
    files.undo(undo_data)
