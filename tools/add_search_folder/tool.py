"""add_search_folder: añadir una carpeta a la búsqueda de documentos (f6-busqueda-semantica).

Nivel `usuario`: solo con permiso de la persona. Nada se indexa por defecto. Deshacer quita
la carpeta y borra lo que se había leído de ella. Si la búsqueda no está activada (su modelo
se descarga solo cuando la persona lo pide), la carpeta queda apuntada y se avisa de cómo
activarla: no se lee nada hasta entonces.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from soia_core.search import MAX_FILES, Index, SearchError, resolve_folder, shown, walk
from soia_core.search_model import HOW_TO_ENABLE, installed
from soia_core.tool import ArgumentError, Outcome, Plan


def ready() -> bool:
    return installed()


def _folder(args: Mapping[str, object]) -> Path:
    try:
        return resolve_folder(str(args["carpeta"]))
    except SearchError as exc:
        raise ArgumentError(str(exc)) from exc


def plan(args: Mapping[str, object]) -> Plan:
    folder = _folder(args)
    count = sum(1 for _ in walk(folder, MAX_FILES))
    return Plan(
        summary=f"Añadir «{shown(str(folder))}» a la búsqueda de documentos.",
        changes=(
            f"Se leerán sus documentos ({count}; de texto, Markdown, LibreOffice, Word y PDF) "
            "y se guardará un índice privado en tu carpeta personal. Nada sale del equipo.",
            "Puedes quitarla cuando quieras: se borra lo que se haya leído de ella.",
        ),
        undo_data={"carpeta": str(folder)},
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    folder = _folder(args)
    try:
        added = Index().add_folder(folder)
    except SearchError as exc:
        raise ValueError(str(exc)) from exc
    if not added:
        return Outcome(
            result={"carpeta": shown(str(folder)), "ya_estaba": True},
            undo_data={"carpeta": str(folder), "ya_estaba": True},
        )
    notice = "Sus documentos se leen poco a poco." if ready() else HOW_TO_ENABLE
    return Outcome(
        result={"carpeta": shown(str(folder)), "aviso": notice},
        undo_data={"carpeta": str(folder)},
    )


def undo(undo_data: Mapping[str, object]) -> None:
    if undo_data.get("ya_estaba"):
        return
    try:
        Index().remove_folder(str(undo_data["carpeta"]))
    except SearchError as exc:
        raise ValueError(str(exc)) from exc
