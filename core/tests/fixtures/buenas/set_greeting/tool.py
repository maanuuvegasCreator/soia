"""Herramienta de ejemplo reversible: plan() lee el estado anterior (la instantánea) sin
tocar nada; el ejecutor lo guarda en el historial ANTES de que apply() cambie el archivo."""

from collections.abc import Mapping
from pathlib import Path

from soia_core.tool import ArgumentError, Outcome, Plan


def plan(args: Mapping[str, object]) -> Plan:
    if args["saludo"] == "Qué tal" and "rechazar" in str(args["archivo"]):
        raise ArgumentError("ese saludo no vale")  # argumentos que la herramienta rechaza
    if args["saludo"] == "Qué tal" and "caido" in str(args["archivo"]):
        raise ValueError("el servicio no responde (simulado)")  # fallo del entorno
    path = Path(str(args["archivo"]))
    previous = path.read_text(encoding="utf-8") if path.exists() else None
    return Plan(
        summary="Cambiar el saludo.",
        changes=(f"Saludo nuevo: {args['saludo']}",),
        undo_data={"archivo": str(path), "antes": previous},
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    if args["saludo"] == "Qué tal" and "fallar" in str(args["archivo"]):
        raise OSError("disco lleno (simulado)")
    Path(str(args["archivo"])).write_text(str(args["saludo"]), encoding="utf-8")
    return Outcome(result={"saludo": args["saludo"]})


def undo(undo_data: Mapping[str, object]) -> None:
    path = Path(str(undo_data["archivo"]))
    before = undo_data["antes"]
    if before is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(str(before), encoding="utf-8")
