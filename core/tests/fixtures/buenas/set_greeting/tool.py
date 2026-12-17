"""Herramienta de ejemplo reversible: guarda el estado anterior ANTES de cambiar."""

from collections.abc import Mapping
from pathlib import Path

from soia_core.tool import Outcome, Plan


def plan(args: Mapping[str, object]) -> Plan:
    return Plan(summary="Cambiar el saludo.", changes=(f"Saludo nuevo: {args['saludo']}",))


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    path = Path(str(args["archivo"]))
    previous = path.read_text(encoding="utf-8") if path.exists() else None
    path.write_text(str(args["saludo"]), encoding="utf-8")
    return Outcome(
        result={"saludo": args["saludo"]}, undo_data={"archivo": str(path), "antes": previous}
    )


def undo(undo_data: Mapping[str, object]) -> None:
    path = Path(str(undo_data["archivo"]))
    before = undo_data["antes"]
    if before is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(str(before), encoding="utf-8")
