"""El sonido del equipo: qué salidas hay, cuál se usa, su volumen y su silencio (f10-sonido).

Lo usan las herramientas `volume` y `audio_output`. Habla con PipeWire por su socket local con dos
programas del sistema y argumentos fijos, nunca un shell: `pw-dump` (qué salidas hay, en JSON) y
`wpctl` (leer y cambiar). El número con el que `wpctl` conoce una salida cambia cada vez que se
enchufa, así que lo que se guarda para deshacer es su nombre, que no cambia.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import unicodedata
from dataclasses import dataclass

PW_DUMP = "/usr/bin/pw-dump"
WPCTL = "/usr/bin/wpctl"
VOLUME = re.compile(r"^Volume: (\d+(?:\.\d+)?)( \[MUTED\])?$")
UNAVAILABLE = "este equipo no tiene sonido (o el servicio de sonido no responde)"

# Cómo llama la gente a cada clase de salida, y en qué se le reconoce.
KINDS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "bluetooth": (("bluetooth", "inalambric"), ("bluez",)),
    # Unos auriculares bluetooth no siempre dicen que lo son: valen los aparatos bluetooth.
    "auriculares": (("auricular", "cascos"), ("headphone", "headset", "bluez")),
    "altavoces": (("altavo", "speaker", "parlante"), ("speaker", "analog", "altavo")),
    "pantalla": (("monitor", "pantalla", "tele", "tv", "hdmi"), ("hdmi", "displayport")),
}


class SoundError(ValueError):
    """No se puede hacer lo pedido con el sonido; el motivo está en español."""


@dataclass(frozen=True)
class Output:
    """Una salida de sonido: unos altavoces, unos auriculares, un monitor…"""

    id: int
    name: str  # el que le da PipeWire: no cambia al reconectarla
    title: str  # el que ve la persona
    hints: str  # todo lo que ayuda a reconocerla, en minúsculas


@dataclass(frozen=True)
class Level:
    percent: int
    muted: bool


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _environment() -> dict[str, str]:
    # En español, `wpctl` escribe y entiende «0,40»: se le pide siempre con punto.
    return {**os.environ, "LC_ALL": "C.UTF-8"}


def _run(*command: str) -> str:
    try:
        done = subprocess.run(
            command, check=True, capture_output=True, text=True, timeout=15, env=_environment()
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise SoundError(UNAVAILABLE) from exc
    return done.stdout


def _dump() -> list[dict[str, object]]:
    try:
        data = json.loads(_run(PW_DUMP))
    except ValueError as exc:  # SoundError ya es un ValueError: se deja pasar tal cual
        if isinstance(exc, SoundError):
            raise
        raise SoundError(UNAVAILABLE) from exc
    return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []


def _output(item: dict[str, object]) -> Output | None:
    info = item.get("info")
    props = info.get("props") if isinstance(info, dict) else None
    number = item.get("id")
    if not isinstance(props, dict) or not isinstance(number, int):
        return None
    if props.get("media.class") != "Audio/Sink" or not props.get("node.name"):
        return None
    name = str(props["node.name"])
    title = str(props.get("node.description") or props.get("node.nick") or name)
    keys = ("device.api", "device.form-factor", "device.icon-name", "device.profile.name")
    hints = _plain(" ".join([name, title, *(str(props.get(key, "")) for key in keys)]))
    return Output(number, name, title, hints)


def _default_name(items: list[dict[str, object]]) -> str | None:
    for item in items:
        entries = item.get("metadata")
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if isinstance(entry, dict) and entry.get("key") == "default.audio.sink":
                value = entry.get("value")
                if isinstance(value, dict) and value.get("name"):
                    return str(value["name"])
    return None


def outputs() -> tuple[list[Output], Output | None]:
    """Las salidas que hay y la que se está usando (None si PipeWire no lo dice)."""
    items = _dump()
    found = [output for item in items if (output := _output(item)) is not None]
    default = _default_name(items)
    return found, next((o for o in found if o.name == default), None)


def current() -> Output:
    found, default = outputs()
    if not found:
        raise SoundError("no hay ninguna salida de sonido conectada")
    if default is None:
        raise SoundError(UNAVAILABLE)
    return default


def by_name(name: str) -> Output:
    """La salida que se guardó para deshacer, con el número que tiene ahora."""
    for output in outputs()[0]:
        if output.name == name:
            return output
    raise SoundError("esa salida de sonido ya no está conectada")


def find(wanted: str, among: list[Output]) -> list[Output]:
    """Las salidas que encajan con lo que ha dicho la persona («los cascos», «la tele», «JBL»)."""
    text = _plain(wanted)
    words = [w for w in re.findall(r"\w+", text) if len(w) > 2]
    named = [o for o in among if words and all(w in _plain(o.title) for w in words)]
    if named:
        return named
    for spoken, marks in KINDS.values():
        if any(word in text for word in spoken):
            return [o for o in among if any(mark in o.hints for mark in marks)]
    return [o for o in among if any(w in _plain(o.title) for w in words)]


def level(output: Output) -> Level:
    match = VOLUME.match(_run(WPCTL, "get-volume", str(output.id)).strip())
    if not match:
        raise SoundError(UNAVAILABLE)
    return Level(round(float(match.group(1)) * 100), match.group(2) is not None)


def set_level(output: Output, wanted: Level) -> None:
    if not 0 <= wanted.percent <= 150:
        raise SoundError(f"volumen no válido: {wanted.percent}")
    _run(WPCTL, "set-volume", str(output.id), f"{wanted.percent / 100:.2f}")
    _run(WPCTL, "set-mute", str(output.id), "1" if wanted.muted else "0")


def use(output: Output) -> None:
    _run(WPCTL, "set-default", str(output.id))
