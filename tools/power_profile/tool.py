"""power_profile: perfil de energía del equipo (f4-herramienta-energia).

Habla con el servicio de perfiles de energía por D-Bus (`busctl`, con una lista de
argumentos fija, nunca un shell). Lo implementan power-profiles-daemon y tuned-ppd, y polkit
deja cambiarlo a la persona con la sesión activa, sin contraseña, igual que el applet de
batería de KDE. La instantánea es el perfil actual; deshacer lo vuelve a poner.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Mapping

from soia_core.tool import Outcome, Plan

PROFILES = {"ahorro": "power-saver", "equilibrado": "balanced", "rendimiento": "performance"}
NAMES = {value: key for key, value in PROFILES.items()}
BUSCTL = "/usr/bin/busctl"
SERVICE = "org.freedesktop.UPower.PowerProfiles"
OBJECT = "/org/freedesktop/UPower/PowerProfiles"
VALUE = re.compile(r'^s "([a-z-]+)"$')


def _busctl(*args: str) -> str:
    done = subprocess.run(
        [BUSCTL, "--system", *args], check=True, capture_output=True, text=True, timeout=15
    )
    return done.stdout.strip()


def current_profile() -> str:
    try:
        raw = _busctl("get-property", SERVICE, OBJECT, SERVICE, "ActiveProfile")
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "este equipo no tiene perfiles de energía (o el servicio no responde)"
        ) from exc
    match = VALUE.match(raw)
    if not match or match.group(1) not in NAMES:
        raise ValueError(f"perfil de energía desconocido: {raw!r}")
    return match.group(1)


def set_profile(profile: str) -> None:
    if profile not in NAMES:
        raise ValueError(f"perfil de energía no válido: {profile!r}")
    try:
        _busctl("set-property", SERVICE, OBJECT, SERVICE, "ActiveProfile", "s", profile)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip().rsplit(":", 1)[-1].strip() or "sin detalle"
        raise ValueError(
            "el sistema no ha dejado cambiar el perfil de energía "
            f"({detail}; solo se permite desde la sesión del escritorio)"
        ) from exc


def plan(args: Mapping[str, object]) -> Plan:
    before = current_profile()
    return Plan(
        summary=f"Poner el perfil de energía «{args['perfil']}».",
        changes=(f"Perfil de energía: {NAMES[before]} → {args['perfil']}",),
        undo_data={"perfil": before},
        already=(
            f"Ya está puesto el perfil de energía «{args['perfil']}»."
            if before == PROFILES[str(args["perfil"])]
            else ""
        ),
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    wanted = PROFILES[str(args["perfil"])]
    if current_profile() == wanted:
        return Outcome(result={"perfil": args["perfil"], "ya_estaba": True})
    set_profile(wanted)
    return Outcome(result={"perfil": args["perfil"]})


def undo(undo_data: Mapping[str, object]) -> None:
    before = str(undo_data["perfil"])
    if current_profile() != before:
        set_profile(before)
