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

from soia_core.tool import Outcome, Plan

REAL_FS = {"ext4", "ext3", "xfs", "btrfs", "vfat", "exfat", "ntfs", "ntfs3", "f2fs"}
TIME_LIMIT = 10.0  # segundos como máximo midiendo carpetas
MIB = 1024 * 1024


def filesystems(mounts: Path = Path("/proc/mounts")) -> list[dict[str, object]]:
    seen: set[tuple[int, int]] = set()
    result = []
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
        if key in seen:  # el mismo sistema de archivos montado en varios sitios (bootc)
            continue
        seen.add(key)
        total = st.f_blocks * st.f_frsize
        free = st.f_bavail * st.f_frsize
        result.append(
            {
                "punto_de_montaje": mountpoint,
                "tipo": parts[2],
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
    return Outcome(result=result)


def undo(undo_data: Mapping[str, object]) -> None:
    return None
