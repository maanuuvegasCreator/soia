"""remove_search_folder: quitar una carpeta de la búsqueda (f6-busqueda-semantica).

Nivel `usuario`: borra del índice lo leído de esa carpeta (los documentos no se tocan).
Deshacer la vuelve a añadir; sus documentos se leen otra vez.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Mapping
from pathlib import Path

from soia_core.search import Index, SearchError, shown
from soia_core.tool import ArgumentError, Outcome, Plan


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold().strip().strip("/"))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def choose(requested: str, folders: list[str]) -> str:
    """La carpeta de la búsqueda a la que se refiere: ruta, «~/…» o su nombre."""
    if not folders:
        raise ArgumentError("no hay ninguna carpeta en la búsqueda")
    wanted = _plain(requested.removeprefix("~"))
    keys: list[Callable[[str], str]] = [
        _plain,
        lambda f: _plain(shown(f).removeprefix("~")),
        lambda f: _plain(Path(f).name),
    ]
    for key in keys:
        found = [f for f in folders if key(f) == wanted]
        if len(found) == 1:
            return found[0]
    names = ", ".join(f"«{shown(f)}»" for f in folders)
    raise ArgumentError(f"«{requested}» no está en la búsqueda. Las carpetas son: {names}")


def plan(args: Mapping[str, object]) -> Plan:
    try:
        folder = choose(str(args["carpeta"]), Index().folders())
    except SearchError as exc:
        raise ValueError(str(exc)) from exc
    return Plan(
        summary=f"Quitar «{shown(folder)}» de la búsqueda de documentos.",
        changes=("Se borra lo que se había leído de ella. Los documentos no se tocan.",),
        undo_data={"carpeta": folder},
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    assert plan.undo_data is not None
    folder = str(plan.undo_data["carpeta"])
    try:
        removed = Index().remove_folder(folder)
    except SearchError as exc:
        raise ValueError(str(exc)) from exc
    if not removed:
        raise ValueError("esa carpeta ya no estaba en la búsqueda")
    return Outcome(result={"quitada": shown(folder)})


def undo(undo_data: Mapping[str, object]) -> None:
    try:
        Index().add_folder(Path(str(undo_data["carpeta"])))
    except SearchError as exc:
        raise ValueError(str(exc)) from exc
