"""system_updates: qué versión hay, qué trae y si falta reiniciar (f10-novedades). Solo lectura.

Pregunta a rpm-ostree qué versiones guarda el equipo y qué paquetes cambian entre dos de ellas.
Todo está ya en el disco: no busca versiones nuevas ni se conecta a nada, y tampoco puede elegir
con cuál se arranca (decisión 24; eso lo hace la persona en la página «Actualizaciones» del
Asistente, decisión 66).
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from soia_core.tool import Outcome, Plan

RPM_OSTREE = "/usr/bin/rpm-ostree"
SYSTEMCTL = "/usr/bin/systemctl"
TIMER = "rpm-ostreed-automatic.timer"  # la única actualización automática del sistema
PAUSE_MARK = Path("/var/lib/soia/actualizaciones-en-pausa")  # la escribe soia-version

# Los paquetes que le dicen algo a una persona, por orden de interés. El resto solo se cuenta.
NOTABLE = {
    "kernel-core": "el núcleo de Linux",
    "plasma-workspace": "el escritorio Plasma",
    "mesa-dri-drivers": "los controladores gráficos",
    "pipewire": "el sonido",
    "NetworkManager": "las redes",
    "bluez": "el Bluetooth",
    "cups": "las impresoras",
    "dolphin": "el gestor de archivos",
    "linux-firmware": "el firmware de los aparatos",
    "flatpak": "el instalador de aplicaciones",
    "systemd": "el arranque y los servicios",
}


class Version(NamedTuple):
    checksum: str
    name: str
    built: int
    booted: bool
    staged: bool

    def text(self) -> str:
        day = time.strftime("%d/%m/%Y", time.localtime(self.built))
        return f"la del {day} ({self.name})" if self.name else f"la del {day}"


class Changes(NamedTuple):
    updated: int
    added: int
    removed: int
    notable: tuple[str, ...]

    def text(self) -> str:
        if not (self.updated or self.added or self.removed):
            return "no cambia ningún paquete"
        counts = (
            ("actualizados", self.updated),
            ("nuevos", self.added),
            ("quitados", self.removed),
        )
        text = ", ".join(f"{what}: {n}" for what, n in counts if n)
        listed = "; ".join(self.notable)
        return f"paquetes {text}" + (f". Entre ellos, {listed}" if listed else "")


def _run(command: Sequence[str], timeout: float) -> str:
    done = subprocess.run(
        list(command),
        check=True,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=os.environ | {"LC_ALL": "C.UTF-8"},
    )
    return done.stdout


def versions() -> list[Version]:
    """Las que hay en el equipo, en el orden en que arrancarán."""
    try:
        status = json.loads(_run([RPM_OSTREE, "status", "--json"], timeout=60))
        return [
            Version(
                checksum=str(d["checksum"]),
                name=str(d.get("version") or ""),
                built=int(d.get("timestamp") or 0),
                booted=bool(d.get("booted")),
                staged=bool(d.get("staged")),
            )
            for d in status["deployments"]
        ]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as exc:
        raise ValueError("el sistema no dice qué versiones hay en este equipo") from exc


def _short(evr: str) -> str:
    """«1:6.17.3-300.fc45» → «6.17.3»."""
    return evr.rpartition(":")[2].partition("-")[0]


def compare(old: Version, new: Version) -> Changes | None:
    """Qué paquetes cambian. None si el sistema no lo sabe decir: no es motivo para fallar."""
    command = [RPM_OSTREE, "db", "diff", "--format=json", old.checksum, new.checksum]
    try:
        packages = json.loads(_run(command, timeout=90))["pkgdiff"]
        before = {
            name: d["PreviousPackage"][1] for name, _, d in packages if "PreviousPackage" in d
        }
        after = {name: d["NewPackage"][1] for name, _, d in packages if "NewPackage" in d}
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, IndexError):
        return None
    both = before.keys() & after.keys()
    changed = [name for name in NOTABLE if name in both]
    changed = [name for name in changed if _short(before[name]) != _short(after[name])]
    return Changes(
        updated=len(both),
        added=len(after.keys() - both),
        removed=len(before.keys() - both),
        notable=tuple(
            f"{NOTABLE[name]} ({_short(before[name])} → {_short(after[name])})"
            for name in changed[:5]
        ),
    )


def _last_search() -> int | None:
    """Cuándo se buscó por última vez una versión nueva."""
    command = [SYSTEMCTL, "show", "-P", "LastTriggerUSec", "--timestamp=unix", TIMER]
    try:
        value = _run(command, timeout=15).strip().removeprefix("@")
    except (OSError, subprocess.SubprocessError):
        return None
    return int(value) if value.isdigit() and int(value) else None


def _paused_until() -> int | None:
    try:
        value = PAUSE_MARK.read_text(encoding="ascii").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return int(value) if value.isdigit() and len(value) <= 12 and int(value) > time.time() else None


def _day(when: int) -> str:
    return time.strftime("%d/%m/%Y a las %H:%M", time.localtime(when))


def look() -> dict[str, object]:
    found = versions()
    current = next((v for v in found if v.booted), None)
    if current is None:
        raise ValueError("el sistema no dice con qué versión ha arrancado")
    ready = next((v for v in found if v.staged), None)
    saved = [v for v in found if not v.staged]
    other = next((v for v in saved if not v.booted), None)
    data: dict[str, object] = {"version": current.text(), "falta_reiniciar": False}
    if ready:
        data |= {"falta_reiniciar": True, "preparada": ready.text()}
        if changes := compare(current, ready):
            data["trae"] = changes.text()
    elif not saved[0].booted:
        # La persona ha elegido volver a la otra versión y aún no ha reiniciado.
        data |= {"falta_reiniciar": True, "elegida": saved[0].text()}
    elif other and other.built < current.built:
        data["anterior"] = other.text()
        if changes := compare(other, current):
            data["cambios"] = changes.text()
    if until := _paused_until():
        data["en_pausa_hasta"] = _day(until)
    elif last := _last_search():
        data["ultima_busqueda"] = _day(last)
    return data


def brief(data: Mapping[str, object]) -> str:
    """Lo mismo, como se le cuenta al modelo."""
    lines = [f"La versión del sistema en marcha es {data['version']}."]
    if "preparada" in data:
        lines.append(
            f"Hay una versión nueva ya descargada, {data['preparada']}: falta reiniciar el equipo "
            "para usarla."
        )
        if "trae" in data:
            lines.append(f"Lo que trae: {data['trae']}.")
    elif "elegida" in data:
        lines.append(f"Al reiniciar arrancará otra versión, {data['elegida']}, como se eligió.")
    else:
        lines.append("No falta reiniciar: no hay ninguna actualización esperando.")
        if "anterior" in data:
            lines.append(f"La versión anterior era {data['anterior']}.")
        if "cambios" in data:
            lines.append(f"Desde ella ha cambiado: {data['cambios']}.")
    if "en_pausa_hasta" in data:
        lines.append(
            f"Las actualizaciones están en pausa hasta el {data['en_pausa_hasta']}; se reanudan en "
            "la página «Actualizaciones» del Centro de S.O.I.A."
        )
    else:
        when = (
            f" (la última vez, el {data['ultima_busqueda']})" if "ultima_busqueda" in data else ""
        )
        lines.append(f"El sistema busca solo las versiones nuevas cada día{when}.")
    return " ".join(lines)


def plan(args: Mapping[str, object]) -> Plan:
    return Plan(summary="Mirar la versión del sistema y sus actualizaciones.")


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    data = look()
    return Outcome(result=data, brief=brief(data))


def undo(undo_data: Mapping[str, object]) -> None:
    return None
