"""Pruebas de open_app con un menú de mentira y sin abrir nada."""

from __future__ import annotations

from pathlib import Path

import pytest
from soia_core import apps
from soia_core.catalog import load_catalog, shortcut_call
from soia_core.tool import ArgumentError
from tests import fake_menu

CATALOG = load_catalog(Path(__file__).parents[1])
TOOL = next(t for t in CATALOG.tools if t.name == "open_app")


@pytest.fixture
def opened(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    fake_menu.install(tmp_path, monkeypatch)
    names: list[str] = []
    monkeypatch.setattr(apps, "launch", lambda app: names.append(app.name))
    return names


@pytest.mark.parametrize(
    ("request_", "name"),
    [
        ("Abre Firefox", "Firefox"),
        ("oye, ¿puedes abrirme el VLC, por favor?", "VLC media player"),
        ("abre word", "LibreOffice Writer"),
        ("abre los ajustes", "Preferencias del sistema"),
    ],
)
def test_a_clear_request_opens_it(request_: str, name: str, opened: list[str]) -> None:
    call = shortcut_call(request_, CATALOG)
    assert call is not None and call.tool is not None and call.tool.name == "open_app"
    plan = TOOL.plan(call.arguments)
    assert plan.summary == f"Abrir {name}." and opened == []  # plan() no abre nada
    outcome = TOOL.apply(call.arguments, plan)
    assert opened == [name] and outcome.brief == f"Abriendo {name}."


@pytest.mark.parametrize(
    "request_",
    [
        "abre mis documentos",
        "abre el documento del seguro",
        "no abras Firefox",
        "abre Firefox cuando encienda el ordenador",
        "abre un editor de texto",  # hay dos
        "abre Spotify",
    ],
)
def test_anything_else_is_for_the_model(request_: str, opened: list[str]) -> None:
    assert shortcut_call(request_, CATALOG) is None


def test_an_app_that_is_not_there_is_explained(opened: list[str]) -> None:
    with pytest.raises(ArgumentError, match="Spotify"):
        TOOL.plan({"aplicacion": "Spotify"})
    TOOL.undo({})
    assert opened == []
