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


OLD, NEW = "a" * 64, "b" * 64  # la versión exacta que hay y la nueva


class FakeSystem:
    """flatpak y pkcheck de mentira: registra las órdenes y simula el estado."""

    def __init__(self, installed: set[str] | None = None, allow: bool = True) -> None:
        self.installed = installed or set()
        self.commits = dict.fromkeys(self.installed, OLD)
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
        if verb == "info" and app in self.installed:
            return out(0, f"flathub {self.commits[app]}\n" if "--show-commit" in cmd else "")
        if verb == "info":
            return out(1)
        if verb == "remote-ls":
            old = sorted(app for app, commit in self.commits.items() if commit == OLD)
            lines = [f"{app}\tstable\tGIMP\t3.0" for app in old]
            return out(0, "\n".join([*lines, "org.otra.App\tbeta\tOtra\t1\n"]))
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
            to = next((c.partition("=")[2] for c in cmd if c.startswith("--commit=")), NEW)
            if app in self.installed:
                self.commits[app] = to
            return out(0)
        if verb == "install":
            self.installed.add(app)
            self.commits[app] = NEW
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


def _ask(system: FakeSystem, action: str, **more: str) -> dict[str, object]:
    message: dict[str, object] = {"accion": action, "id": "org.gimp.GIMP", **more}
    return handle(message, 4242, 1000, Flatpak(run=system.run), system.run)


def test_update_and_back_to_the_exact_version() -> None:
    system = FakeSystem({"org.gimp.GIMP"})
    pending = [{"id": "org.gimp.GIMP", "nombre": "GIMP", "version": "3.0", "commit": OLD}]
    assert _ask(system, "pendientes") == {"pendientes": pending}
    assert not any(c[0] == installer.PKCHECK for c in system.commands)  # mirar no pide permiso
    assert _ask(system, "actualizar") == {"id": "org.gimp.GIMP", "actualizada": True}
    assert _ask(system, "pendientes") == {"pendientes": []}
    assert _ask(system, "info")["origen"] == "flathub"
    assert _ask(system, "volver", commit=OLD) == {"id": "org.gimp.GIMP", "commit": OLD}
    ref = "app/org.gimp.GIMP/x86_64/stable"
    assert [c[2:] for c in system.commands if c[1] == "update"] == [
        ["--system", "--noninteractive", "-y", ref],
        ["--system", "--noninteractive", "-y", f"--commit={OLD}", ref],
    ]
    asked = [c[2] for c in system.commands if c[0] == installer.PKCHECK]
    assert asked == [installer.ACTION, installer.ROLLBACK_ACTION]


@pytest.mark.parametrize("bad", ["", "HEAD", "a" * 63, "--no-deploy", OLD + "\n"])
def test_only_an_exact_version_to_go_back_to(bad: str) -> None:
    system = FakeSystem({"org.gimp.GIMP"})
    with pytest.raises(InstallerError, match="no es válida"):
        _ask(system, "volver", commit=bad)
    assert not any(c[1] == "update" for c in system.commands)


def test_nothing_changes_without_permission_or_without_the_app() -> None:
    denied = FakeSystem({"org.gimp.GIMP"}, allow=False)
    for action in ("actualizar", "volver"):
        with pytest.raises(InstallerError):
            _ask(denied, action, commit=OLD)
        with pytest.raises(InstallerError, match="no está instalada"):
            _ask(FakeSystem(), action, commit=OLD)
    assert not any(c[1] == "update" for c in denied.commands)


def test_going_back_always_asks_for_the_password() -> None:
    polkit = Path(__file__).parents[2] / "image/system_files/usr/share/polkit-1"
    policy = (polkit / "actions/org.soia.instalador.policy").read_text(encoding="utf-8")
    action = policy.split(f'<action id="{installer.ROLLBACK_ACTION}">')[1].split("</action>")[0]
    assert action.count(">auth_admin<") == 3  # cada vez, sin guardarla ni unos minutos
    rules = [p.read_text(encoding="utf-8") for p in (polkit / "rules.d").iterdir()]
    assert not any(installer.ROLLBACK_ACTION in rule for rule in rules)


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
