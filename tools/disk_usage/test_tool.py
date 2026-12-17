"""Pruebas de disk_usage."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="statvfs y /proc de Linux")


def _module() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "disk_usage_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_never_leaves_home(tmp_path: Path) -> None:
    module = _module()
    home = tmp_path / "home"
    (home / "Descargas").mkdir(parents=True)
    (tmp_path / "fuera").mkdir()
    (home / "atajo").symlink_to(tmp_path / "fuera")
    assert module.safe_folder(home, "Descargas") == (home / "Descargas").resolve()
    assert module.safe_folder(home, "/Descargas") == (home / "Descargas").resolve()
    for bad in ("../fuera", "Descargas/../../fuera", "atajo", "no-existe"):
        with pytest.raises(ValueError):
            module.safe_folder(home, bad)


def test_folder_sizes_ranks_biggest(tmp_path: Path) -> None:
    module = _module()
    (tmp_path / "videos").mkdir()
    (tmp_path / "videos" / "a.mp4").write_bytes(b"x" * 3 * 1024 * 1024)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "b.txt").write_bytes(b"x" * 1024)
    (tmp_path / "suelto.iso").write_bytes(b"x" * 2 * 1024 * 1024)
    data = module.folder_sizes(tmp_path)
    assert [x["nombre"] for x in data["mas_grandes"]] == ["videos", "suelto.iso", "docs"]
    assert data["completo"] is True


def test_filesystems_on_this_machine() -> None:
    module = _module()
    disks = module.filesystems()
    assert all(0 <= d["usado_por_ciento"] <= 100 for d in disks)


def test_bootc_duplicates_show_the_meaningful_mountpoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _module()
    # Como en un sistema bootc: el mismo btrfs en /etc, /sysroot y /var; /boot aparte.
    mounts = tmp_path / "mounts"
    mounts.write_text(
        "composefs / overlay ro 0 0\n"
        "/dev/sda4 /etc btrfs rw 0 0\n"
        "/dev/sda4 /sysroot btrfs ro 0 0\n"
        "/dev/sda4 /var btrfs rw 0 0\n"
        "/dev/sda3 /boot ext4 ro 0 0\n",
        encoding="utf-8",
    )
    real_statvfs, real_stat = module.os.statvfs, module.os.stat

    def fake_dev(path: str) -> object:
        class St:
            st_dev = 3 if path == "/boot" else 4

        return St()

    monkeypatch.setattr(module.os, "statvfs", lambda path: real_statvfs("/"))
    monkeypatch.setattr(module.os, "stat", fake_dev)
    disks = module.filesystems(mounts)
    monkeypatch.setattr(module.os, "statvfs", real_statvfs)
    monkeypatch.setattr(module.os, "stat", real_stat)
    assert [d["punto_de_montaje"] for d in disks] == ["/var", "/boot"]
    assert "tus archivos" in str(disks[0]["que_es"]) and "arranque" in str(disks[1]["que_es"])
