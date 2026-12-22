"""Herramienta de disco (f3-herramienta-disco): solo lectura.

Espacio libre de cada sistema de archivos real y, opcionalmente, qué subcarpetas ocupan
más dentro de una carpeta de la carpeta PERSONAL del usuario. El argumento lo propone el
modelo: se trata como dato no confiable y nunca se sale de la carpeta personal (ni con «..»
ni con enlaces simbólicos). El recorrido tiene un límite de tiempo.
"""

from __future__ import annotations

import os
import time
from collections.abc import Mapping
from pathlib import Path

from soia_core.tool import Outcome, Plan, size_text

REAL_FS = {"ext4", "ext3", "xfs", "btrfs", "vfat", "exfat", "ntfs", "ntfs3", "f2fs"}
TIME_LIMIT = 10.0  # segundos como máximo midiendo carpetas
MIB = 1024 * 1024


# En bootc el mismo disco aparece montado en varios sitios (/etc, /sysroot, /var…): se
# enseña una sola vez, con el nombre que más le dice a la persona.
PREFERRED = ["/var/home", "/home", "/var", "/", "/sysroot"]


def _rank(mountpoint: str) -> int:
    return PREFERRED.index(mountpoint) if mountpoint in PREFERRED else 10 + len(mountpoint)


def describe(mountpoint: str) -> str:
    if mountpoint.startswith("/boot"):
        return "arranque del sistema (lo gestiona el propio sistema; no guarda tus archivos)"
    if mountpoint in PREFERRED:
        return "tus archivos, tus aplicaciones y los datos del sistema"
    return "otro disco o partición"


def filesystems(mounts: Path = Path("/proc/mounts")) -> list[dict[str, object]]:
    best: dict[tuple[int, int], tuple[str, str, os.statvfs_result]] = {}
    for line in mounts.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) < 3 or parts[2] not in REAL_FS:
            continue
        mountpoint = parts[1].replace("\\040", " ")
        try:
            st = os.statvfs(mountpoint)
            dev = os.stat(mountpoint).st_dev
        except OSError:
            continue
        key = (dev, st.f_blocks)
        if key not in best or _rank(mountpoint) < _rank(best[key][0]):
            best[key] = (mountpoint, parts[2], st)
    result = []
    for mountpoint, fstype, st in sorted(best.values(), key=lambda item: _rank(item[0])):
        total = st.f_blocks * st.f_frsize
        free = st.f_bavail * st.f_frsize
        result.append(
            {
                "punto_de_montaje": mountpoint,
                "que_es": describe(mountpoint),
                "tipo": fstype,
                "total_mib": total // MIB,
                "libre_mib": free // MIB,
                "usado_por_ciento": round(100 * (total - free) / total, 1) if total else 0.0,
            }
        )
    return result


def safe_folder(home: Path, requested: str) -> Path:
    """La carpeta pedida, resuelta y comprobada: siempre dentro de la carpeta personal."""
    home = home.resolve()
    target = (home / requested.strip().lstrip("/")).resolve()
    if target != home and home not in target.parents:
        raise ValueError("solo se pueden analizar carpetas dentro de la carpeta personal.")
    if not target.is_dir():
        raise ValueError(f"la carpeta «{requested}» no existe.")
    return target


def folder_sizes(folder: Path, top: int = 8, limit: float = TIME_LIMIT) -> dict[str, object]:
    deadline = time.monotonic() + limit
    sizes: dict[str, int] = {}
    complete = True
    for child in sorted(folder.iterdir()):
        total = 0
        if child.is_symlink():
            continue
        if child.is_file():
            total = child.stat().st_size
        else:
            for root, dirs, files in os.walk(child, followlinks=False):
                if time.monotonic() > deadline:
                    complete = False
                    dirs.clear()
                    break
                for name in files:
                    try:
                        total += os.lstat(os.path.join(root, name)).st_size
                    except OSError:
                        continue
        sizes[child.name] = total
    biggest = sorted(sizes.items(), key=lambda x: -x[1])[:top]
    return {
        "carpeta": folder.name,
        "mas_grandes": [{"nombre": n, "tamano_mib": round(v / MIB, 1)} for n, v in biggest],
        "completo": complete,
    }


def brief(data: Mapping[str, object]) -> str:
    """Lo mismo, como se le cuenta al modelo. El arranque solo se nombra si está casi lleno."""
    lines = []
    disks = data.get("discos")
    for disk in disks if isinstance(disks, list) else []:
        used = float(disk["usado_por_ciento"])
        mount = str(disk["punto_de_montaje"])
        if mount.startswith("/boot"):
            if used >= 90:
                lines.append(f"La partición de arranque está casi llena ({used:.0f} %).")
            continue
        name = "Disco (tus archivos y aplicaciones)" if mount in PREFERRED else f"Disco «{mount}»"
        lines.append(
            f"{name}: quedan libres {size_text(disk['libre_mib'])} de "
            f"{size_text(disk['total_mib'])} ({used:.0f} % usado)."
        )
    folder = data.get("analisis")
    if isinstance(folder, dict):
        biggest = [d for d in folder["mas_grandes"] if d["tamano_mib"] >= 0.1]
        listed = ", ".join(f"{d['nombre']} ({size_text(d['tamano_mib'])})" for d in biggest)
        lines.append(f"Lo que más ocupa en «{folder['carpeta']}»: {listed or 'está vacía'}.")
        if not folder["completo"]:
            lines.append("La medición no ha terminado: puede haber algo más grande.")
    if error := data.get("analisis_error"):
        lines.append(f"No se ha podido mirar la carpeta: {error}")
    return " ".join(lines)


def plan(args: Mapping[str, object]) -> Plan:
    folder = args.get("carpeta")
    if folder:
        return Plan(summary=f"Medir el espacio libre y qué ocupa más en «{folder}».")
    return Plan(summary="Medir el espacio libre de los discos.")


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    result: dict[str, object] = {"discos": filesystems()}
    folder = args.get("carpeta")
    if isinstance(folder, str) and folder.strip():
        try:
            result["analisis"] = folder_sizes(safe_folder(Path.home(), folder))
        except ValueError as exc:
            result["analisis_error"] = str(exc)
    return Outcome(result=result, brief=brief(result))


def undo(undo_data: Mapping[str, object]) -> None:
    return None
