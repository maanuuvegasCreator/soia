"""Instalador de Flatpak del sistema (f4-flatpak): órdenes fijas, ids validados y polkit."""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import threading
from collections.abc import Sequence
from pathlib import Path

import pytest

from soia_core import installer
from soia_core.installer import Flatpak, InstallerError, handle, start_time, valid_id

# Salida real de `flatpak remote-info` 1.18 (en C.UTF-8), recortada.
REMOTE_INFO = """GNU Image Manipulation Program - Create images and edit photographs

            ID: org.gimp.GIMP
           Ref: app/org.gimp.GIMP/x86_64/stable
          Arch: x86_64
       Version: 2.10.38
 Download Size: 145.9 MB
Installed Size: 412.0 MB
       Runtime: org.gnome.Platform/x86_64/46
          Date: 2026-10-12 11:33:26 +0000
"""


class FakeSystem:
    """flatpak y pkcheck de mentira: registra las órdenes y simula el estado."""

    def __init__(self, installed: set[str] | None = None, allow: bool = True) -> None:
        self.installed = installed or set()
        self.allow = allow
        self.commands: list[list[str]] = []

    def run(self, command: Sequence[str], timeout: float) -> subprocess.CompletedProcess[str]:
        cmd = list(command)
        self.commands.append(cmd)

        def out(code: int, text: str = "") -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(cmd, code, text, "error: algo\n" if code else "")

        if cmd[0] == installer.PKCHECK:
            return out(0 if self.allow else 1)
        verb = cmd[1]
        if verb == "--default-arch":
            return out(0, "x86_64\n")
        ref = cmd[-1]
        app = ref.split("/")[1] if ref.startswith("app/") else ""
        if verb == "info":
            return out(0 if app in self.installed else 1)
        if verb == "remote-info":
            return out(0, REMOTE_INFO) if app == "org.gimp.GIMP" else out(1)
        if verb == "search":
            # Como flatpak de verdad: el manual primero, complementos repetidos, otros remotos.
            return out(
                0,
                "org.gimp.GIMP.Manual\tGIMP User Manual\tManual\tflathub\n"
                "org.gimp.GIMP\tGIMP\tEditor de imágenes\tflathub\n"
                "org.gimp.GIMP.Plugin.Fourier\tFourier\tx\tflathub\n"
                "org.gimp.GIMP.Plugin.Fourier\tFourier\tx\tflathub\n"
                "foo.bar.Baz\tBaz\tx\tfedora\n",
            )
        if verb == "update":
            return out(0)
        if verb == "install":
            self.installed.add(app)
            return out(0)
        if verb == "uninstall":
            self.installed.discard(app)
            return out(0)
        raise AssertionError(cmd)


@pytest.fixture(autouse=True)
def fake_proc(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(installer, "start_time", lambda pid: "12345")


@pytest.mark.parametrize(
    "bad", ["gimp", "org.gimp", "-org.gimp.GIMP", "org.gimp.GIMP; rm -rf /", "a" * 300, 3, None]
)
def test_only_flathub_ids_are_accepted(bad: object) -> None:
    with pytest.raises(InstallerError):
        valid_id(bad)
    assert valid_id("org.gimp.GIMP") == "org.gimp.GIMP"


def test_info_install_uninstall_with_fixed_commands() -> None:
    system = FakeSystem()
    flatpak = Flatpak(run=system.run)
    info = handle({"accion": "info", "id": "org.gimp.GIMP"}, 4242, 1000, flatpak, system.run)
    assert info["nombre"] == "GNU Image Manipulation Program"
    assert (info["version"], info["descarga"], info["instalada"]) == ("2.10.38", "145.9 MB", False)
    done = handle({"accion": "instalar", "id": "org.gimp.GIMP"}, 4242, 1000, flatpak, system.run)
    assert done == {"id": "org.gimp.GIMP", "instalada": True, "ya_estaba": False}
    again = handle({"accion": "instalar", "id": "org.gimp.GIMP"}, 4242, 1000, flatpak, system.run)
    assert again["ya_estaba"] is True
    handle({"accion": "desinstalar", "id": "org.gimp.GIMP"}, 4242, 1000, flatpak, system.run)
    assert "org.gimp.GIMP" not in system.installed
    install = next(c for c in system.commands if c[1] == "install")
    assert install == [
        installer.FLATPAK,
        "install",
        "--system",
        "--noninteractive",
        "-y",
        "flathub",
        "app/org.gimp.GIMP/x86_64/stable",
    ]
    pk = next(c for c in system.commands if c[0] == installer.PKCHECK)
    assert pk[1:3] == ["--action-id", installer.ACTION] and pk[4] == "4242,12345,1000"


def test_without_polkit_nothing_is_installed() -> None:
    system = FakeSystem(allow=False)
    flatpak = Flatpak(run=system.run)
    with pytest.raises(InstallerError, match="permiso"):
        handle({"accion": "instalar", "id": "org.gimp.GIMP"}, 1, 1000, flatpak, system.run)
    assert not any(c[1] == "install" for c in system.commands if c[0] == installer.FLATPAK)


def test_search_only_returns_flathub_apps() -> None:
    system = FakeSystem()
    found = handle({"accion": "buscar", "texto": "gimp"}, 1, 1000, Flatpak(run=system.run))
    assert found == {
        "resultados": [
            {"id": "org.gimp.GIMP", "nombre": "GIMP", "resumen": "Editor de imágenes"},
            {"id": "org.gimp.GIMP.Manual", "nombre": "GIMP User Manual", "resumen": "Manual"},
            {"id": "org.gimp.GIMP.Plugin.Fourier", "nombre": "Fourier", "resumen": "x"},
        ]
    }


def test_unknown_app_and_action() -> None:
    system = FakeSystem()
    flatpak = Flatpak(run=system.run)
    with pytest.raises(InstallerError, match="No hay ninguna"):
        handle({"accion": "info", "id": "org.example.Nada"}, 1, 1000, flatpak)
    with pytest.raises(InstallerError):
        handle({"accion": "ejecutar", "id": "org.gimp.GIMP"}, 1, 1000, flatpak)
    with pytest.raises(InstallerError):
        handle(["instalar"], 1, 1000, flatpak)


def test_start_time_handles_spaces_in_the_name(tmp_path: Path) -> None:
    (tmp_path / "77").mkdir()
    fields = " ".join(str(n) for n in range(4, 30))  # el campo N vale N
    (tmp_path / "77" / "stat").write_text(f"77 (mi programa) S {fields}\n", encoding="utf-8")
    # Es la función real: el fixture solo sustituye la del módulo (la que usa authorized).
    assert start_time(77, tmp_path) == "22"


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="SO_PEERCRED es de Linux")
def test_socket_round_trip_uses_peer_credentials(tmp_path: Path) -> None:
    system = FakeSystem()
    path = tmp_path / "i.sock"
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(path))
    listener.listen()
    flatpak = Flatpak(run=system.run)

    def serve() -> None:
        conn, _ = listener.accept()
        installer._serve_one(conn, flatpak)

    thread = threading.Thread(target=serve)
    thread.start()
    reply = installer.request({"accion": "info", "id": "org.gimp.GIMP"}, path)
    thread.join()
    listener.close()
    assert reply["id"] == "org.gimp.GIMP" and reply["error"] is None
    assert json.dumps(reply)
