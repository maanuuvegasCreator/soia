"""Pruebas de remove_app con un menú y un instalador de mentira, incluida la del deshacer."""

from __future__ import annotations

from pathlib import Path

import pytest
from soia_core.catalog import load_catalog, shortcut_call
from soia_core.installer import InstallerError
from soia_core.tool import ArgumentError
from tests import fake_menu

CATALOG = load_catalog(Path(__file__).parents[1])
TOOL = next(t for t in CATALOG.tools if t.name == "remove_app")


class FakeInstaller:
    def __init__(self) -> None:
        self.installed = {"org.videolan.VLC", fake_menu.LIBREOFFICE}
        self.origin = "flathub"
        self.online = True

    def request(self, message: dict[str, object], timeout: float = 120) -> dict[str, object]:
        action, app = message["accion"], str(message["id"])
        if not self.online:
            raise InstallerError("No hay ninguna aplicación en Flathub.")
        if action == "info":
            return {"id": app, "instalada": app in self.installed, "origen": self.origin}
        if action == "desinstalar":
            self.installed.remove(app)
        elif action == "instalar":
            self.installed.add(app)
        else:
            raise AssertionError(message)
        return {"id": app}


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeInstaller:
    fake_menu.install(tmp_path, monkeypatch)
    installer = FakeInstaller()
    monkeypatch.setitem(TOOL.plan.__globals__, "request", installer.request)  # type: ignore[attr-defined]
    return installer


def test_remove_and_undo(fake: FakeInstaller) -> None:
    call = shortcut_call("quita el VLC", CATALOG)
    assert call is not None and call.tool is not None and call.tool.name == "remove_app"
    plan = TOOL.plan(call.arguments)
    assert plan.summary == "Quitar «VLC media player»."
    assert plan.undo_data == {"id": "org.videolan.VLC", "nombre": "VLC media player"}
    assert "org.videolan.VLC" in fake.installed  # plan() no cambia nada
    TOOL.apply(call.arguments, plan)
    assert "org.videolan.VLC" not in fake.installed
    TOOL.undo(plan.undo_data)
    assert "org.videolan.VLC" in fake.installed


def test_a_part_of_an_app_takes_the_whole(fake: FakeInstaller) -> None:
    plan = TOOL.plan({"aplicacion": "Word"})
    assert plan.summary == "Quitar «LibreOffice»."
    assert "Se quitan también: LibreOffice Calc, LibreOffice Writer." in plan.changes


def test_what_could_not_come_back_is_not_removed(fake: FakeInstaller) -> None:
    with pytest.raises(ArgumentError, match=r"es parte de S\.O\.I\.A\."):
        TOOL.plan({"aplicacion": "Dolphin"})
    fake.origin = "fedora"
    with pytest.raises(ArgumentError, match="no vino de Flathub"):
        TOOL.plan({"aplicacion": "VLC"})
    fake.installed.clear()
    with pytest.raises(ArgumentError, match="solo para ti"):
        TOOL.plan({"aplicacion": "VLC"})
    fake.online = False
    with pytest.raises(ValueError, match="¿Hay internet"):
        TOOL.plan({"aplicacion": "VLC"})


@pytest.mark.parametrize("request_", ["quita Spotify", "quita el sonido", "no quites el VLC"])
def test_anything_else_is_for_the_model(request_: str, fake: FakeInstaller) -> None:
    call = shortcut_call(request_, CATALOG)
    assert call is None or (call.tool is not None and call.tool.name != "remove_app")
