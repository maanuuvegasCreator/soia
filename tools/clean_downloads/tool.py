"""clean_downloads: mover a la papelera lo viejo de Descargas (f6-automatizaciones).

Nivel `usuario`, reversible. No borra nada: usa la papelera de freedesktop.org (la misma que
Dolphin, `~/.local/share/Trash`), así que también se puede recuperar a mano. Deshacer saca de
la papelera lo que movió, si sigue allí y si no hay ya otro archivo con el mismo nombre.

Solo mira lo que hay directamente en Descargas (no entra en subcarpetas para decidir qué es
viejo: una carpeta cuenta por su archivo más reciente) y deja las descargas a medias.
"""

from __future__ import annotations

import os
import re
import shutil
import time
from collections.abc import Iterator, Mapping
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from soia_core.tool import Outcome, Plan

DEFAULT_DAYS = 30
PARTIAL = (".part", ".crdownload", ".download", ".tmp")
MAX_LISTED = 5


def downloads_dir(home: Path | None = None) -> Path:
    """La carpeta de descargas de la persona (xdg-user-dirs), p. ej. ~/Descargas."""
    home = home or Path.home()
    try:
        text = (home / ".config" / "user-dirs.dirs").read_text(encoding="utf-8")
    except OSError:
        text = ""
    match = re.search(r'^XDG_DOWNLOAD_DIR="([^"]+)"', text, re.MULTILINE)
    if match:
        return Path(match.group(1).replace("$HOME", str(home)))
    spanish = home / "Descargas"
    return spanish if spanish.is_dir() else home / "Downloads"


def trash_dir(home: Path | None = None) -> Path:
    data = os.environ.get("XDG_DATA_HOME") or str((home or Path.home()) / ".local" / "share")
    return Path(data) / "Trash"


def _newest(path: Path) -> float:
    newest = path.lstat().st_mtime
    if path.is_dir() and not path.is_symlink():
        for root, dirs, files in os.walk(path):
            for name in dirs + files:
                try:
                    newest = max(newest, (Path(root) / name).lstat().st_mtime)
                except OSError:
                    continue
    return newest


def _size(path: Path) -> int:
    if path.is_symlink() or not path.is_dir():
        return path.lstat().st_size
    return sum((Path(root) / f).lstat().st_size for root, _, files in os.walk(path) for f in files)


def _old_entries(folder: Path, days: int, now: float) -> Iterator[Path]:
    limit = now - days * 86400
    for entry in sorted(folder.iterdir()) if folder.is_dir() else []:
        if entry.name.endswith(PARTIAL):
            continue
        try:
            if _newest(entry) < limit:
                yield entry
        except OSError:
            continue


def _human(size: int) -> str:
    value = float(size)
    for unit in ("bytes", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "bytes" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def _days(args: Mapping[str, object]) -> int:
    value = args.get("dias", DEFAULT_DAYS)
    return value if isinstance(value, int) and not isinstance(value, bool) else DEFAULT_DAYS


def plan(args: Mapping[str, object]) -> Plan:
    folder = downloads_dir()
    days = _days(args)
    old = list(_old_entries(folder, days, time.time()))
    if not old:
        return Plan(
            summary=f"Limpiar Descargas: no hay nada con más de {days} días.",
            changes=(f"No cambia nada en {folder}.",),
            undo_data={"carpeta": str(folder), "elementos": []},
        )
    size = sum(_size(p) for p in old)
    names = ", ".join(p.name for p in old[:MAX_LISTED])
    more = f" y {len(old) - MAX_LISTED} más" if len(old) > MAX_LISTED else ""
    return Plan(
        summary=(
            f"Mover a la papelera {len(old)} {'elemento' if len(old) == 1 else 'elementos'} "
            f"de Descargas con más de {days} días."
        ),
        changes=(
            f"Se mueven a la papelera ({_human(size)}): {names}{more}.",
            "No se borra nada: se puede recuperar desde la papelera.",
        ),
        undo_data={"carpeta": str(folder), "elementos": [p.name for p in old]},
    )


def _unique(directory: Path, name: str) -> str:
    candidate, n = name, 1
    while (directory / candidate).exists() or (
        directory.parent / "info" / f"{candidate}.trashinfo"
    ).exists():
        n += 1
        stem, dot, ext = name.partition(".")
        candidate = f"{stem}.{n}{dot}{ext}" if dot else f"{name}.{n}"
    return candidate


def _to_trash(path: Path, trash: Path) -> str:
    files, info = trash / "files", trash / "info"
    files.mkdir(parents=True, exist_ok=True, mode=0o700)
    info.mkdir(parents=True, exist_ok=True, mode=0o700)
    name = _unique(files, path.name)
    deleted = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    # Primero el .trashinfo (lo exige la especificación), después el archivo.
    (info / f"{name}.trashinfo").write_text(
        f"[Trash Info]\nPath={quote(str(path.absolute()))}\nDeletionDate={deleted}\n",
        encoding="utf-8",
    )
    try:
        os.rename(path, files / name)
    except OSError:
        shutil.move(str(path), str(files / name))  # otro sistema de archivos
    return name


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    assert plan.undo_data is not None
    folder = Path(str(plan.undo_data["carpeta"]))
    wanted = plan.undo_data["elementos"]
    assert isinstance(wanted, list)
    trash = trash_dir()
    moved: list[dict[str, str]] = []
    for name in wanted:
        path = folder / str(name)
        if not path.exists() and not path.is_symlink():
            continue
        moved.append({"original": str(path), "papelera": _to_trash(path, trash)})
    return Outcome(
        result={"movidos_a_la_papelera": len(moved), "carpeta": str(folder)},
        undo_data={"movidos": moved},
    )


def undo(undo_data: Mapping[str, object]) -> None:
    moved = undo_data.get("movidos", [])
    assert isinstance(moved, list)
    trash = trash_dir()
    missing = 0
    for item in moved:
        original = Path(str(item["original"]))
        in_trash = trash / "files" / str(item["papelera"])
        if not in_trash.exists() and not in_trash.is_symlink():
            missing += 1
            continue
        if original.exists():
            missing += 1  # ya hay otro con ese nombre: no se pisa
            continue
        try:
            os.rename(in_trash, original)
        except OSError:
            shutil.move(str(in_trash), str(original))
        (trash / "info" / f"{item['papelera']}.trashinfo").unlink(missing_ok=True)
    if missing:
        raise ValueError(
            f"se han recuperado {len(moved) - missing} de {len(moved)}; los demás ya no están "
            "en la papelera o ya hay otro archivo con su nombre en Descargas"
        )
