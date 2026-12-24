"""night_light: la luz nocturna de la pantalla (f10-luz-nocturna).

Nivel `usuario`: cambia dos claves de la configuración de KWin de la persona (~/.config/kwinrc) con
las órdenes oficiales de KDE, llamadas con una lista de argumentos fija (nunca un shell). KWin se
entera al momento. La instantánea es lo que había en esas dos claves; deshacer lo vuelve a poner.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Mapping

from soia_core.tool import Outcome, Plan

READ, WRITE = "/usr/bin/kreadconfig6", "/usr/bin/kwriteconfig6"
# Lo que se escribe en cada clave de [NightColor]. Vacío: la que trae KDE (de noche).
WANTED = {
    "noche": {"Active": "true", "Mode": ""},
    "siempre": {"Active": "true", "Mode": "Constant"},
    "nunca": {"Active": "false"},
}
ALREADY = {
    "noche": "La luz nocturna ya se pone sola cada noche.",
    "siempre": "La luz nocturna ya está puesta todo el día.",
    "nunca": "La luz nocturna ya está quitada.",
}
TIME = re.compile(r"(\d{1,2}):(\d\d)(?::\d\d)?")


def _run(*order: str) -> str:
    try:
        done = subprocess.run(order, check=True, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("no puedo leer o cambiar la configuración de la pantalla") from exc
    return done.stdout.strip()


def read(file: str, group: str, key: str) -> str:
    return _run(READ, "--file", file, "--group", group, "--key", key)


def write(key: str, value: str) -> None:
    what = (value,) if value else ("--delete", "")
    _run(WRITE, "--file", "kwinrc", "--group", "NightColor", "--key", key, "--notify", *what)


def current() -> dict[str, str]:
    return {key: read("kwinrc", "NightColor", key) for key in ("Active", "Mode")}


def mode(values: Mapping[str, str]) -> str:
    """Cómo está la luz nocturna, con las palabras del argumento."""
    if values["Active"] != "true":
        return "nunca"
    return "siempre" if values["Mode"] == "Constant" else "noche"


def hours() -> str:
    """Cuándo es de noche para KDE: por horario (decisión 79) o por la ubicación."""
    if read("knighttimerc", "General", "Source") != "Times":
        return "desde que anochece hasta que amanece"
    found = [
        TIME.match(read("knighttimerc", "Times", key) or default)
        for key, default in (("SunsetStart", "18:00"), ("SunriseStart", "6:00"))
    ]
    start, end = (f"{int(t[1])}:{t[2]}" if t else "?" for t in found)
    return f"de {start} a {end}"


def plan(args: Mapping[str, object]) -> Plan:
    wanted, before = str(args["cuando"]), current()
    summary = {
        "noche": f"Poner la luz nocturna cada noche, {hours()}.",
        "siempre": "Poner la luz nocturna todo el día.",
        "nunca": "Quitar la luz nocturna.",
    }[wanted]
    return Plan(
        summary=summary,
        undo_data=dict(before),
        already=ALREADY[wanted] if mode(before) == wanted else "",
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    for key, value in WANTED[str(args["cuando"])].items():
        write(key, value)
    return Outcome(result={"luz_nocturna": args["cuando"]})


def undo(undo_data: Mapping[str, object]) -> None:
    for key in ("Mode", "Active"):
        write(key, str(undo_data[key]))
