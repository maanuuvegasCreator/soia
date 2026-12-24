"""audio_output: por dónde suena el ordenador (f10-sonido).

Cambia la salida predeterminada de PipeWire (`soia_core.sound`), igual que el icono del sonido de la
barra. La instantánea es la salida que había; deshacer la vuelve a elegir, si sigue conectada.
"""

from __future__ import annotations

from collections.abc import Mapping

from soia_core import sound
from soia_core.sound import Output
from soia_core.tool import ArgumentError, Outcome, Plan


def _choose(wanted: str) -> tuple[Output, Output | None]:
    """La salida que ha pedido la persona y la que se usa ahora."""
    available, now = sound.outputs()
    if not available:
        raise sound.SoundError("no hay ninguna salida de sonido conectada")
    names = ", ".join(output.title for output in available)
    found = sound.find(wanted, available)
    if not found:
        raise ArgumentError(f"no hay ninguna salida «{wanted}» conectada. Hay: {names}")
    if len(found) > 1:
        # Si una de las que encajan ya es la que suena, se entiende que quiere la otra.
        others = [output for output in found if output != now]
        if len(others) != 1:
            raise ArgumentError(
                f"«{wanted}» puede ser más de una salida. Hay: {names}. Falta saber cuál"
            )
        found = others
    return found[0], now


def plan(args: Mapping[str, object]) -> Plan:
    output, now = _choose(str(args["salida"]))
    return Plan(
        summary=f"Hacer que suene por «{output.title}».",
        changes=(f"Salida: {now.title if now else 'ninguna'} → {output.title}",),
        undo_data={"salida": now.name if now else output.name},
        already=f"Ya suena por «{output.title}»." if output == now else "",
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    output, now = _choose(str(args["salida"]))
    if output == now:
        return Outcome(result={"salida": output.title, "ya_estaba": True})
    sound.use(output)
    return Outcome(result={"salida": output.title})


def undo(undo_data: Mapping[str, object]) -> None:
    sound.use(sound.by_name(str(undo_data["salida"])))
