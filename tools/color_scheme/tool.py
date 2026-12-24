"""color_scheme: modo claro u oscuro del escritorio (f4-herramienta-apariencia).

Nivel `usuario`: cambia solo la configuración de la persona (~/.config/kdeglobals) con la
herramienta oficial de KDE, `plasma-apply-colorscheme`, llamada con una lista de argumentos
fija (nunca un shell). La instantánea es el esquema actual; deshacer lo vuelve a poner.
"""

from __future__ import annotations

import configparser
import os
import re
import subprocess
from collections.abc import Mapping
from pathlib import Path

from soia_core.tool import Outcome, Plan

# Los esquemas del tema de S.O.I.A. (decisión 48). El claro es el del sistema: lo fija
# /etc/xdg/kdeglobals, así que es el que hay si el kdeglobals de la persona no dice nada.
SCHEMES = {"claro": "SOIAClaro", "oscuro": "SOIAOscuro"}
NAMES = {scheme: mode for mode, scheme in SCHEMES.items()}
DEFAULT_SCHEME = "SOIAClaro"
APPLY = "/usr/bin/plasma-apply-colorscheme"
SCHEME_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,63}$")  # nunca empieza por «-»


def kdeglobals() -> Path:
    config = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(config) / "kdeglobals"


def kdeglobals_chain() -> list[Path]:
    """Los kdeglobals que lee KDE, del que menos manda al que más.

    Primero los de XDG_CONFIG_DIRS (en orden inverso: el primero de la lista manda) y al final
    el de la persona. Plasma pone delante ~/.config/kdedefaults, donde guarda el esquema del
    tema global elegido en Preferencias del sistema (p. ej. «S.O.I.A. oscuro»): sin leerlo, la
    herramienta creería que sigue el esquema claro de /etc/xdg.
    """
    dirs = (os.environ.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(os.pathsep)
    return [Path(d) / "kdeglobals" for d in reversed(dirs) if d] + [kdeglobals()]


def current_scheme() -> str:
    name = DEFAULT_SCHEME
    for path in kdeglobals_chain():
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        parser.optionxform = str  # type: ignore[assignment,method-assign]
        try:
            parser.read(path, encoding="utf-8")
        except (configparser.Error, UnicodeDecodeError):
            continue
        name = parser.get("General", "ColorScheme", fallback=name).strip()
    return name if SCHEME_NAME.match(name) else DEFAULT_SCHEME


def apply_scheme(name: str) -> None:
    if not SCHEME_NAME.match(name):
        raise ValueError(f"nombre de esquema de colores no válido: {name!r}")
    # «offscreen»: no necesita la pantalla de la sesión (el agente es un servicio); escribe
    # la configuración y avisa por D-Bus a la sesión de Plasma, que cambia los colores.
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    try:
        subprocess.run([APPLY, name], check=True, capture_output=True, timeout=30, env=env)
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"KDE no ha podido aplicar el esquema de colores {name}") from exc


def plan(args: Mapping[str, object]) -> Plan:
    mode = str(args["modo"])
    target = SCHEMES[mode]
    before = current_scheme()
    return Plan(
        summary=f"Poner el escritorio en modo {mode}.",
        changes=(f"Colores: {NAMES.get(before, before)} → {mode}",),
        undo_data={"esquema": before},
        already=f"Ya está puesto el modo {mode}." if before == target else "",
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    mode = str(args["modo"])
    target = SCHEMES[mode]
    if current_scheme() == target:
        return Outcome(result={"modo": mode, "ya_estaba": True})
    apply_scheme(target)
    return Outcome(result={"modo": mode, "esquema": target})


def undo(undo_data: Mapping[str, object]) -> None:
    before = str(undo_data["esquema"])
    if current_scheme() != before:
        apply_scheme(before)
