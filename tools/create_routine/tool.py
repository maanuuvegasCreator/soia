"""create_routine: crear una rutina (f6-automatizaciones).

Nivel `usuario`: solo se crea si la persona confirma, y se puede deshacer (se quita). La
herramienta que se repite tiene que ser de nivel `usuario`, reversible y sin red; se valida
con el mismo catálogo que usa el agente. Las ejecuta el agente (`daemon.Scheduler`).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from soia_core.catalog import CatalogError, load_catalog
from soia_core.routines import RoutineError, Routines, check_call, schedule
from soia_core.tool import TOOL_FAILURES, ArgumentError, Outcome, Plan

TOOLS = Path(__file__).resolve().parents[1]


def _parse(
    args: Mapping[str, object],
) -> tuple[str, str, dict[str, object], tuple[str, int | None, str]]:
    name = " ".join(str(args["nombre"]).split())
    tool_name = str(args["herramienta"]).strip()
    raw = str(args.get("argumentos") or "").strip() or "{}"
    try:
        arguments = json.loads(raw)
    except ValueError as exc:
        raise ArgumentError(f"los argumentos no son JSON válido: {exc}") from exc
    if not isinstance(arguments, dict):
        raise ArgumentError('los argumentos tienen que ser un objeto JSON, p. ej. {"dias": 30}')
    weekday = args.get("dia_semana")
    month_day = args.get("dia_mes")
    try:
        when = schedule(
            str(args["frecuencia"]),
            str(weekday) if weekday is not None else None,
            month_day if isinstance(month_day, int) else None,
            str(args["hora"]),
        )
        catalog = load_catalog(TOOLS)
        check_call(catalog, tool_name, arguments)
    except (RoutineError, CatalogError) as exc:
        raise ArgumentError(str(exc)) from exc
    return name, tool_name, arguments, when


def plan(args: Mapping[str, object]) -> Plan:
    name, tool_name, arguments, when = _parse(args)
    routine = Routines().new(name, tool_name, arguments, when)
    changes = [f"Cuándo: {routine.when()}."]
    tool = load_catalog(TOOLS).get(tool_name)
    assert tool is not None
    try:
        changes.append(f"Qué hará (si fuera ahora): {tool.plan(arguments).summary}")
    except TOOL_FAILURES:
        changes.append(f"Qué hará: {tool_name} {json.dumps(arguments, ensure_ascii=False)}")
    changes.append(
        "Cada vez queda en el historial, se puede deshacer y te avisa con una notificación."
    )
    return Plan(summary=f"Crear la rutina «{name}».", changes=tuple(changes))


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    name, tool_name, arguments, when = _parse(args)
    store = Routines()
    try:
        routine = store.add(store.new(name, tool_name, arguments, when))
    except RoutineError as exc:
        raise ValueError(str(exc)) from exc
    return Outcome(
        result={"rutina": routine.nombre, "cuando": routine.when()},
        undo_data={"id": routine.id},
    )


def undo(undo_data: Mapping[str, object]) -> None:
    Routines().remove(str(undo_data["id"]))
