"""Una carpeta personal de mentira, para probar lo que busca y mueve archivos."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import pytest

NOW = datetime(2026, 12, 24, 12, 0)  # un jueves
FILES = {
    # ruta: fecha
    "Descargas/factura-luz-noviembre.pdf": "2026-11-05",
    "Descargas/Factura agua.pdf": "2026-12-22",
    "Descargas/gato.jpg": "2026-12-21",
    "Descargas/perro.PNG": "2026-12-23",
    "Descargas/instalador.iso": "2026-10-01",
    "Descargas/cosa.xyz": "2026-10-01",
    "Descargas/pelicula.mkv.part": "2026-12-24",
    "Descargas/viejo/apuntes.txt": "2025-03-10",
    "Documentos/Casa/contrato alquiler.docx": "2026-02-01",
    "Documentos/Casa/gastos.ods": "2026-12-02",
    "Documentos/informe.docx": "2026-12-20",
    "Documentos/informe anual.docx": "2026-01-20",
    "Imágenes/Playa 2025/IMG_0001.jpg": "2025-08-10",
    "Imágenes/Playa 2025/IMG_0002.jpg": "2025-08-11",
    "Imágenes/cumple.jpg": "2026-12-23",
    "Música/canción.mp3": "2026-05-01",
    ".ssh/id_playa.jpg": "2026-12-24",
    ".config/secreto.pdf": "2026-12-24",
}


def make(root: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = root / "casa"
    for name, day in FILES.items():
        path = home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")
        when = datetime.fromisoformat(f"{day}T10:00").timestamp()
        os.utime(path, (when, when))
    (home / "Escritorio").mkdir()
    (home / ".config/user-dirs.dirs").write_text(
        'XDG_DOWNLOAD_DIR="$HOME/Descargas"\nXDG_PICTURES_DIR="$HOME/Imágenes"\n', encoding="utf-8"
    )
    monkeypatch.setenv("HOME", str(home))
    return home


def tree(home: Path) -> dict[str, str]:
    """Todo lo que hay, con su contenido: para comprobar que no se pierde ni se pisa nada."""
    return {
        path.relative_to(home).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(home.rglob("*"))
        if path.is_file() and path.name != "user-dirs.dirs"
    }
