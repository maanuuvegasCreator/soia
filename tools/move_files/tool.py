"""move_files: mover archivos a otra carpeta (f10-archivos).

Nivel `usuario`, reversible: no pisa ni borra ningún archivo, y deshacer devuelve cada uno a su
sitio. Se mueven justo los que se han enseñado, aunque mientras tanto llegue otro
(`soia_core.files`, decisión 75).
"""

from __future__ import annotations

from collections.abc import Mapping

from soia_core import files, phrases
from soia_core.tool import ArgumentError, NothingToDo, Outcome, Plan

ASKING = phrases.compile_phrase(
    "(mueve|mueveme|mover|pasa|pasame|pasar|lleva|llevar|mete|meter|guarda|guardar) {que}"
    " (a|al|en|dentro de) {destino}",
    lambda _: phrases.TEXT,
)


def understand(request: str) -> dict[str, object] | None:
    """«Mueve las fotos de Descargas a Imágenes», sin el modelo, si está claro cuáles y adónde."""
    words = phrases.split(request)
    found = ASKING.match(words) if words else None
    if found is None:
        return None
    try:
        files.folder(str(found["destino"]))
        files.pick(str(found["que"]))
    except ArgumentError:
        return None
    return found


def plan(args: Mapping[str, object]) -> Plan:
    into = files.folder(str(args["destino"]), create=True)
    chosen = files.pick(str(args["que"]))
    planned = files.moves(chosen, into)
    if not planned:
        raise NothingToDo(f"Ya está en {files.label(into)}.")
    sources = [source for source, _ in planned]
    changes = [f"De {files.label(p)}" for p in dict.fromkeys(s.parent for s in sources)][:5]
    if len(sources) > 1:
        changes.append(files.listed(sources))
    if not into.exists():
        changes.append(f"Se crea la carpeta {files.label(into)}")
    if renamed := [target for source, target in planned if source.name != target.name]:
        changes.append(f"Ya hay otros con ese nombre: se llamarán {files.listed(renamed)}")
    return Plan(
        summary=f"Mover {files.counted(sources)} a {files.label(into)}.",
        changes=tuple(changes),
        undo_data=files.undo_data(planned),
        fixed_arguments={"que": files.pinned(sources), "destino": files.pinned([into])},
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    assert plan.undo_data is not None
    done = files.move(plan.undo_data)
    return Outcome(result={"movidos": len(done), "carpeta": files.label(done[0].parent)})


def undo(undo_data: Mapping[str, object]) -> None:
    files.undo(undo_data)
