"""Pruebas de update_apps con un menú y un instalador de mentira, incluida la del deshacer."""

from __future__ import annotations

from pathlib import Path

import pytest
from soia_core.catalog import load_catalog, shortcut_call
from soia_core.installer import InstallerError
from soia_core.tool import ArgumentError, NothingToDo
from tests import fake_menu

CATALOG = load_catalog(Path(__file__).parents[1])
TOOL = next(t for t in CATALOG.tools if t.name == "update_apps")
FIREFOX, VLC = "org.mozilla.firefox", "org.videolan.VLC"


class FakeInstaller:
    def __init__(self) -> None:
        self.commits = {FIREFOX: "viejo", VLC: "viejo"}
        self.broken = ""

    def request(self, message: dict[str, object], timeout: float = 120) -> dict[str, object]:
        action, app = message["accion"], str(message.get("id"))
        if action == "pendientes":
            return {
                "pendientes": [
                    {"id": a, "nombre": a.rsplit(".", 1)[-1], "version": "2", "commit": commit}
                    for a, commit in self.commits.items()
                    if commit == "viejo"
                ]
            }
        if app == self.broken:
            raise InstallerError("Sin espacio en el disco.")
        self.commits[app] = {"actualizar": "nuevo", "volver": str(message["commit"])}[str(action)]
        return {"id": app}


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeInstaller:
    fake_menu.install(tmp_path, monkeypatch)
    installer = FakeInstaller()
    monkeypatch.setitem(TOOL.plan.__globals__, "request", installer.request)  # type: ignore[attr-defined]
    return installer


@pytest.mark.parametrize(
    ("request_", "changed"),
    [("Actualiza todos los programas", {FIREFOX, VLC}), ("¿Puedes actualizar Firefox?", {FIREFOX})],
)
def test_update_and_undo(request_: str, changed: set[str], fake: FakeInstaller) -> None:
    call = shortcut_call(request_, CATALOG)
    assert call is not None and call.tool is not None and call.tool.name == "update_apps"
    plan = TOOL.plan(call.arguments)
    assert set(fake.commits.values()) == {"viejo"} and plan.undo_data  # plan() no cambia nada
    TOOL.apply(call.arguments, plan)
    assert {a for a, commit in fake.commits.items() if commit == "nuevo"} == changed
    TOOL.undo(plan.undo_data)
    assert set(fake.commits.values()) == {"viejo"}


def test_nothing_to_update_is_the_answer(fake: FakeInstaller) -> None:
    fake.commits = {FIREFOX: "nuevo", VLC: "viejo"}
    with pytest.raises(NothingToDo, match="Firefox ya está al día"):
        TOOL.plan({"aplicacion": "Firefox"})
    fake.commits.clear()
    with pytest.raises(NothingToDo, match="Todos los programas están al día"):
        TOOL.plan({})


def test_one_that_fails_does_not_stop_the_rest(fake: FakeInstaller) -> None:
    plan = TOOL.plan({})
    fake.broken = FIREFOX
    with pytest.raises(ValueError, match=r"firefox \(Sin espacio en el disco\); los demás, sí"):
        TOOL.apply({}, plan)
    assert fake.commits[VLC] == "nuevo"


def test_the_system_is_not_an_app(fake: FakeInstaller) -> None:
    call = shortcut_call("actualiza el sistema", CATALOG)
    assert call is None or (call.tool is not None and call.tool.name != "update_apps")
    assert shortcut_call("actualiza Dolphin", CATALOG) is None
    with pytest.raises(ArgumentError, match="se actualiza con el sistema"):
        TOOL.plan({"aplicacion": "Dolphin"})
