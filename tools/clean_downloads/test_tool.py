"""Pruebas de clean_downloads: a la papelera (no se borra nada) y deshacer."""

from __future__ import annotations

import importlib.util
import os
import time
from pathlib import Path
from types import ModuleType

import pytest

OLD = time.time() - 60 * 86400


def _module(monkeypatch: pytest.MonkeyPatch, home: Path) -> ModuleType:
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("XDG_DATA_HOME", str(home / ".local" / "share"))
    spec = importlib.util.spec_from_file_location(
        "clean_downloads_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _file(path: Path, old: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x" * 10, encoding="utf-8")
    if old:
        os.utime(path, (OLD, OLD))


def test_downloads_dir_follows_xdg_user_dirs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _module(monkeypatch, tmp_path)
    (tmp_path / "Descargas").mkdir()
    assert module.downloads_dir(tmp_path) == tmp_path / "Descargas"
    _file(tmp_path / ".config" / "user-dirs.dirs", False)
    (tmp_path / ".config" / "user-dirs.dirs").write_text(
        'XDG_DOWNLOAD_DIR="$HOME/Bajadas"\n', encoding="utf-8"
    )
    assert module.downloads_dir(tmp_path) == tmp_path / "Bajadas"


def test_moves_old_files_to_trash_and_undo_restores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _module(monkeypatch, tmp_path)
    downloads = tmp_path / "Descargas"
    _file(downloads / "viejo.pdf", old=True)
    _file(downloads / "nuevo.pdf", old=False)
    _file(downloads / "a-medias.iso.part", old=True)
    _file(downloads / "carpeta" / "dentro.txt", old=True)
    os.utime(downloads / "carpeta", (OLD, OLD))
    _file(downloads / "mixta" / "reciente.txt", old=False)  # carpeta con algo reciente
    os.utime(downloads / "mixta", (OLD, OLD))

    plan = module.plan({"dias": 30})
    assert plan.undo_data["elementos"] == ["carpeta", "viejo.pdf"]
    assert (downloads / "viejo.pdf").exists()  # plan no toca nada

    outcome = module.apply({"dias": 30}, plan)
    assert outcome.result["movidos_a_la_papelera"] == 2
    trash = tmp_path / ".local" / "share" / "Trash"
    assert (trash / "files" / "viejo.pdf").exists() and not (downloads / "viejo.pdf").exists()
    info = (trash / "info" / "viejo.pdf.trashinfo").read_text(encoding="utf-8")
    assert info.startswith("[Trash Info]\nPath=") and "DeletionDate=" in info
    assert (downloads / "nuevo.pdf").exists() and (downloads / "a-medias.iso.part").exists()

    module.undo(outcome.undo_data)
    assert (downloads / "viejo.pdf").exists() and (downloads / "carpeta" / "dentro.txt").exists()
    assert not (trash / "info" / "viejo.pdf.trashinfo").exists()


def test_same_name_in_trash_and_emptied_trash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _module(monkeypatch, tmp_path)
    downloads = tmp_path / "Descargas"
    trash = tmp_path / ".local" / "share" / "Trash"
    _file(trash / "files" / "viejo.pdf", old=False)  # ya había uno en la papelera
    _file(downloads / "viejo.pdf", old=True)
    plan = module.plan({})
    outcome = module.apply({}, plan)
    [moved] = outcome.undo_data["movidos"]
    assert moved["papelera"] != "viejo.pdf" and (trash / "files" / "viejo.pdf").exists()
    (trash / "files" / moved["papelera"]).unlink()  # la persona vació la papelera
    with pytest.raises(ValueError, match="0 de 1"):
        module.undo(outcome.undo_data)


def test_nothing_to_clean(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = _module(monkeypatch, tmp_path)
    _file(tmp_path / "Descargas" / "nuevo.pdf", old=False)
    plan = module.plan({"dias": 7})
    assert "no hay nada" in plan.summary
    outcome = module.apply({"dias": 7}, plan)
    assert outcome.result["movidos_a_la_papelera"] == 0
    module.undo(outcome.undo_data)
