"""volume: subir, bajar, silenciar o poner el volumen (f10-sonido).

Cambia la salida que se está usando, con PipeWire (`soia_core.sound`). La instantánea es el volumen
y el silencio de esa salida; deshacer los vuelve a poner en ella, aunque ya no sea la que suena.
"""

from __future__ import annotations

from collections.abc import Mapping

from soia_core import sound
from soia_core.sound import Level
from soia_core.tool import Outcome, Plan

STEP = 10  # lo que sube o baja «sube el volumen»: dos pulsaciones de la tecla, se nota


def _wanted(args: Mapping[str, object], now: Level) -> Level:
    match args["accion"]:
        case "subir":
            return Level(max(now.percent, min(100, now.percent + STEP)), muted=False)
        case "bajar":
            return Level(max(0, now.percent - STEP), now.muted)
        case "silenciar":
            return Level(now.percent, muted=True)
        case "quitar_silencio":
            return Level(now.percent, muted=False)
        case _:
            return Level(int(str(args["porcentaje"])), muted=False)


def _text(level: Level) -> str:
    return f"{level.percent} %" + (" (en silencio)" if level.muted else "")


def plan(args: Mapping[str, object]) -> Plan:
    output = sound.current()
    now = sound.level(output)
    wanted = _wanted(args, now)
    match args["accion"]:
        case "silenciar":
            summary = "Silenciar el sonido."
        case "quitar_silencio":
            summary = "Quitar el silencio."
        case _:
            summary = f"Poner el volumen al {wanted.percent} %."
    return Plan(
        summary=summary,
        changes=(f"{output.title}: {_text(now)} → {_text(wanted)}",),
        undo_data={"salida": output.name, "porcentaje": now.percent, "silencio": now.muted},
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    output = sound.current()
    now = sound.level(output)
    wanted = _wanted(args, now)
    if wanted != now:
        sound.set_level(output, wanted)
    result: dict[str, object] = {"volumen": wanted.percent, "silencio": wanted.muted}
    if wanted == now:
        result["ya_estaba"] = True
    return Outcome(result=result)


def undo(undo_data: Mapping[str, object]) -> None:
    before = Level(int(str(undo_data["porcentaje"])), undo_data["silencio"] is True)
    sound.set_level(sound.by_name(str(undo_data["salida"])), before)
