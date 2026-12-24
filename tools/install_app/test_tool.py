"""Pruebas de install_app con un instalador falso, incluida la del deshacer."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from soia_core.installer import InstallerError
from soia_core.tool import NothingToDo


class FakeInstaller:
    def __init__(self, installed: set[str] | None = None) -> None:
        self.installed = installed or set()
        self.requests: list[dict[str, object]] = []

    def request(self, message: dict[str, object], timeout: float = 120) -> dict[str, object]:
        self.requests.append(message)
        action, app = message["accion"], message.get("id")
        if action == "buscar":
            if "gimp" in str(message["texto"]).lower():
                # Un complemento (no es una aplicación: no tiene ficha) delante de GIMP.
                return {
                    "resultados": [
                        {"id": "org.gimp.GIMP.Plugin.Fourier", "nombre": "Fourier"},
                        {"id": "org.gimp.GIMP", "nombre": "GIMP", "resumen": "x"},
                    ]
                }
            return {"resultados": []}
        if app != "org.gimp.GIMP":
            raise InstallerError(f"No hay ninguna aplicación «{app}» en Flathub.")
        if action == "info":
            return {
                "id": app,
                "nombre": "GIMP",
                "version": "2.10",
                "descarga": "146 MB",
                "instalada": app in self.installed,
            }
        if action == "instalar":
            ya = app in self.installed
            self.installed.add(str(app))
            return {"id": app, "instalada": True, "ya_estaba": ya}
        if action == "desinstalar":
            self.installed.discard(str(app))
            return {"id": app, "instalada": False}
        raise AssertionError(message)


def _module(monkeypatch: pytest.MonkeyPatch, fake: FakeInstaller) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "install_app_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "request", fake.request)
    return module


@pytest.mark.parametrize("text", ["org.gimp.GIMP", "GIMP", "gimp", "org.gimp.Gimp"])
def test_install_and_undo(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    fake = FakeInstaller()
    module = _module(monkeypatch, fake)
    plan = module.plan({"aplicacion": text})
    assert plan.undo_data == {"id": "org.gimp.GIMP", "nombre": "GIMP"}
    assert not fake.installed  # plan() no cambia nada
    assert any("146 MB" in c for c in plan.changes)
    outcome = module.apply({"aplicacion": text}, plan)
    assert fake.installed == {"org.gimp.GIMP"}
    module.undo(outcome.undo_data)
    assert fake.installed == set()


def test_undo_keeps_an_app_that_was_already_there(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeInstaller()
    module = _module(monkeypatch, fake)
    plan = module.plan({"aplicacion": "GIMP"})
    fake.installed.add("org.gimp.GIMP")  # la instala otra persona mientras se confirma
    outcome = module.apply({"aplicacion": "GIMP"}, plan)
    module.undo(outcome.undo_data)
    assert fake.installed == {"org.gimp.GIMP"}
    assert not any(r["accion"] == "desinstalar" for r in fake.requests)


def test_an_installed_app_needs_no_confirmation(monkeypatch: pytest.MonkeyPatch) -> None:
    module = _module(monkeypatch, FakeInstaller({"org.gimp.GIMP"}))
    with pytest.raises(NothingToDo, match="GIMP ya está instalada"):
        module.plan({"aplicacion": "GIMP"})


def test_unknown_app_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    module = _module(monkeypatch, FakeInstaller())
    with pytest.raises(ValueError, match="no encuentro"):
        module.plan({"aplicacion": "programa inventado"})
