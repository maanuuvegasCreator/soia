"""device_mode: modo juego y modo batería (f5-modos).

Un modo es un conjunto de cambios pequeños y reversibles, todos por D-Bus con `busctl`
(lista de argumentos fija, nunca un shell):

- perfil de energía: `rendimiento` en juego, `ahorro` en batería (el mismo servicio que
  `power_profile`; polkit lo permite desde la sesión del escritorio);
- Baloo (el indexador de archivos de KDE) en pausa, para que no gaste CPU ni disco.

La instantánea guarda cómo estaba cada cosa; deshacer solo devuelve lo que se cambió.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Mapping

from soia_core.tool import Outcome, Plan

MODES = {"juego": "performance", "bateria": "power-saver"}
PROFILE_NAMES = {"power-saver": "ahorro", "balanced": "equilibrado", "performance": "rendimiento"}
BUSCTL = "/usr/bin/busctl"
POWER = "org.freedesktop.UPower.PowerProfiles"
POWER_OBJECT = "/org/freedesktop/UPower/PowerProfiles"
BALOO = "org.kde.baloo"
BALOO_OBJECT = "/scheduler"
BALOO_IFACE = "org.kde.baloo.scheduler"
BALOO_SUSPENDED = 1  # Baloo::IndexerState::Suspended
STRING = re.compile(r'^s "([a-z-]+)"$')
INT = re.compile(r"^i (-?\d+)$")


def _busctl(bus: str, *args: str) -> str:
    done = subprocess.run(
        [BUSCTL, bus, *args], check=True, capture_output=True, text=True, timeout=15
    )
    return done.stdout.strip()


def current_profile() -> str:
    try:
        raw = _busctl("--system", "get-property", POWER, POWER_OBJECT, POWER, "ActiveProfile")
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "este equipo no tiene perfiles de energía (o el servicio no responde)"
        ) from exc
    match = STRING.match(raw)
    if not match or match.group(1) not in PROFILE_NAMES:
        raise ValueError(f"perfil de energía desconocido: {raw!r}")
    return match.group(1)


def set_profile(profile: str) -> None:
    if profile not in PROFILE_NAMES:
        raise ValueError(f"perfil de energía no válido: {profile!r}")
    try:
        _busctl(
            "--system", "set-property", POWER, POWER_OBJECT, POWER, "ActiveProfile", "s", profile
        )
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip().rsplit(":", 1)[-1].strip() or "sin detalle"
        raise ValueError(
            "el sistema no ha dejado cambiar el perfil de energía "
            f"({detail}; solo se permite desde la sesión del escritorio)"
        ) from exc


def baloo_suspended() -> bool | None:
    """True/False si Baloo está en pausa o no; None si no está en marcha."""
    try:
        raw = _busctl("--user", "get-property", BALOO, BALOO_OBJECT, BALOO_IFACE, "state")
    except (OSError, subprocess.SubprocessError):
        return None
    match = INT.match(raw)
    return None if match is None else int(match.group(1)) == BALOO_SUSPENDED


def set_baloo(suspend: bool) -> None:
    method = "suspend" if suspend else "resume"
    try:
        _busctl("--user", "call", BALOO, BALOO_OBJECT, BALOO_IFACE, method)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("no se ha podido pausar ni reanudar la indexación de archivos") from exc


def plan(args: Mapping[str, object]) -> Plan:
    mode = str(args["modo"])
    profile = current_profile()
    baloo = baloo_suspended()
    name = "juego" if mode == "juego" else "batería"
    changes = []
    if profile != MODES[mode]:
        changes.append(
            f"Perfil de energía: {PROFILE_NAMES[profile]} → {PROFILE_NAMES[MODES[mode]]}"
        )
    if baloo is False:
        changes.append("Indexación de archivos (Baloo): en pausa")
    return Plan(
        summary=f"Poner el modo {name}.",
        changes=tuple(changes),
        undo_data={"perfil": profile, "baloo_en_pausa": baloo},
        already="" if changes else f"Ya está puesto el modo {name}.",
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    wanted = MODES[str(args["modo"])]
    if current_profile() != wanted:
        set_profile(wanted)
    paused = False
    if baloo_suspended() is False:
        set_baloo(True)
        paused = True
    return Outcome(
        result={
            "modo": args["modo"],
            "perfil": PROFILE_NAMES[wanted],
            "indexacion_en_pausa": paused or baloo_suspended() is True,
        }
    )


def undo(undo_data: Mapping[str, object]) -> None:
    before = str(undo_data["perfil"])
    if current_profile() != before:
        set_profile(before)
    # Solo se reanuda si estaba en marcha antes: si la persona la tenía en pausa, se respeta.
    if undo_data.get("baloo_en_pausa") is False and baloo_suspended() is True:
        set_baloo(False)
