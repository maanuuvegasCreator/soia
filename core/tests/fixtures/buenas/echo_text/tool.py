"""Herramienta de ejemplo de solo lectura."""

from collections.abc import Mapping

from soia_core.tool import Outcome, Plan


def plan(args: Mapping[str, object]) -> Plan:
    return Plan(summary=f"Repetir «{args['texto']}».")


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    veces = args.get("veces", 1)
    assert isinstance(veces, int)
    return Outcome(result={"texto": str(args["texto"]) * veces})


def undo(undo_data: Mapping[str, object]) -> None:
    return None
