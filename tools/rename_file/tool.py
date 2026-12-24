"""rename_file: cambiar el nombre de un archivo o de una carpeta (f10-archivos).

Nivel `usuario`, reversible. Conserva la extensión («informe final» → «informe final.docx») y no
pisa otro archivo (`soia_core.files`, decisión 75).
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from soia_core import files, phrases
from soia_core.tool import ArgumentError, NothingToDo, Outcome, Plan

ASKING = phrases.compile_phrase(
    "((cambia|cambiale|cambiar|cambiarle) el nombre (a|al|de|del)|renombra|renombrar) {que}"
    " (a|por|como) {nombre}",
    lambda _: phrases.TEXT,
)


def understand(request: str) -> dict[str, object] | None:
    """«Cambia el nombre de informe.docx a informe final», sin el modelo, si está claro cuál."""
    words = phrases.split(request)
    found = ASKING.match(words) if words else None
    if found is None:
        return None
    try:
        files.pick(str(found["que"]), one=True)
    except ArgumentError:
        return None
    return found


def _renamed(path: Path, name: str) -> Path:
    name = files.checked_name(name)
    keeps = path.is_dir() or name.lower().endswith(path.suffix.lower())
    target = path.with_name(name if keeps else files.checked_name(name + path.suffix))
    if target == path:
        raise NothingToDo(f"Ya se llama «{path.name}».")
    if target.exists():
        raise ArgumentError(
            f"en {files.label(path.parent)} ya hay otro que se llama «{target.name}»",
            "Pregúntale otro nombre",
        )
    return target


def plan(args: Mapping[str, object]) -> Plan:
    [path] = files.pick(str(args["que"]), one=True)
    target = _renamed(path, str(args["nombre"]))
    return Plan(
        summary=f"Cambiar el nombre de «{files.listed([path])}» a «{target.name}».",
        changes=(f"En {files.label(path.parent)}",),
        undo_data=files.undo_data([(path, target)]),
        fixed_arguments={"que": files.pinned([path]), "nombre": target.name},
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    assert plan.undo_data is not None
    [target] = files.move(plan.undo_data)
    return Outcome(result={"nombre": target.name, "carpeta": files.label(target.parent)})


def undo(undo_data: Mapping[str, object]) -> None:
    files.undo(undo_data)
