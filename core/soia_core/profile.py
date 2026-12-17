"""Perfil del equipo según su hardware (`f5-perfiles`, decisión 42).

Clasifica el equipo en tres perfiles y, para cada uno, prepara **valores por defecto** de
KDE en un directorio de configuración que el escritorio lee *después* de los del usuario
(ver `/etc/xdg/plasma-workspace/env/soia-perfil.sh`):

- `ligero`: poca memoria o pocos núcleos. Animaciones más cortas, sin desenfoque ni
  transparencias y Baloo solo indexa nombres de archivo (no el contenido).
- `equilibrado` y `potente`: lo de siempre (no se cambia nada).

Todo se regenera en cada arranque en `/run` (no queda nada en el disco) y lo que el usuario
elige en Preferencias del sistema siempre gana, porque va en su `~/.config`.
El administrador puede fijar el perfil (o desactivarlo con `ninguno`) en `/etc/soia/perfil`.

Solo biblioteca estándar y sin red, como el resto de `soia_core`.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

from .hardware import Hardware

PROFILES = ("ligero", "equilibrado", "potente")
CHOICES = ("auto", "ninguno", *PROFILES)
OVERRIDE_FILE = Path("/etc/soia/perfil")

# Límites de la clasificación (MiB y núcleos lógicos).
LIGHT_MAX_RAM_MIB = 6 * 1024
LIGHT_MAX_CORES = 2
POWERFUL_MIN_RAM_MIB = 15 * 1024
POWERFUL_MIN_CORES = 8

# Valores por defecto de KDE por perfil: archivo → contenido (formato KConfig).
KDE_DEFAULTS: dict[str, dict[str, str]] = {
    "ligero": {
        "kdeglobals": "[KDE]\nAnimationDurationFactor=0.5\n",
        "kwinrc": "[Plugins]\nblurEnabled=false\ncontrastEnabled=false\n",
        "baloofilerc": "[General]\nonly basic indexing=true\n",
    },
    "equilibrado": {},
    "potente": {},
}


class ProfileError(ValueError):
    """El valor de /etc/soia/perfil no es válido."""


@dataclass(frozen=True)
class Profile:
    name: str  # ligero | equilibrado | potente | ninguno
    laptop: bool
    forced: bool  # elegido por el administrador en /etc/soia/perfil
    reasons: tuple[str, ...]
    files: tuple[str, ...]  # valores por defecto de KDE que aplica

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def classify(hw: Hardware) -> tuple[str, tuple[str, ...]]:
    """Elige el perfil y explica por qué, en español."""
    ram_gib = f"{hw.ram_mib / 1024:.1f}".replace(".", ",")  # coma decimal, en español
    cores = hw.cpu.logical_cores
    if hw.ram_mib and hw.ram_mib < LIGHT_MAX_RAM_MIB:
        return "ligero", (f"Memoria: {ram_gib} GiB (menos de 6).",)
    if cores and cores <= LIGHT_MAX_CORES:
        return "ligero", (f"Procesador con {cores} núcleos lógicos (2 o menos).",)
    if hw.ram_mib >= POWERFUL_MIN_RAM_MIB and cores >= POWERFUL_MIN_CORES:
        return "potente", (f"Memoria: {ram_gib} GiB y {cores} núcleos lógicos.",)
    return "equilibrado", (f"Memoria: {ram_gib} GiB y {cores} núcleos lógicos.",)


def read_override(path: Path = OVERRIDE_FILE) -> str:
    """Lo que ha fijado el administrador (`auto` si no hay archivo)."""
    try:
        value = path.read_text(encoding="utf-8").strip().lower()
    except FileNotFoundError:
        return "auto"
    except OSError as exc:
        raise ProfileError(f"No se puede leer {path}: {exc}") from exc
    value = value or "auto"
    if value not in CHOICES:
        raise ProfileError(f"{path}: «{value}» no es válido (usa {', '.join(CHOICES)}).")
    return value


def decide(hw: Hardware, override: str = "auto") -> Profile:
    if override not in CHOICES:
        raise ProfileError(f"Perfil desconocido: «{override}».")
    if override == "auto":
        name, reasons = classify(hw)
        forced = False
    else:
        name, forced = override, True
        reasons = ("Fijado por el administrador en /etc/soia/perfil.",)
    files = tuple(sorted(KDE_DEFAULTS.get(name, {})))
    return Profile(name=name, laptop=hw.laptop, forced=forced, reasons=reasons, files=files)


def apply(profile: Profile, out_dir: Path) -> None:
    """Escribe `perfil.json` y los valores por defecto de KDE en `out_dir/xdg`.

    Borra antes lo que hubiera de otro perfil, así que es idempotente.
    """
    xdg = out_dir / "xdg"
    if xdg.exists():
        shutil.rmtree(xdg)
    defaults = KDE_DEFAULTS.get(profile.name, {})
    if defaults:
        xdg.mkdir(parents=True)
        for name, content in defaults.items():
            (xdg / name).write_text(content, encoding="utf-8")
    report = json.dumps(profile.to_dict(), ensure_ascii=False, indent=2) + "\n"
    (out_dir / "perfil.json").write_text(report, encoding="utf-8")
