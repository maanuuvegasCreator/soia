"""Pruebas de night_light, incluida la del deshacer (con una configuración de KDE de mentira)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from soia_core.catalog import load_catalog, shortcut_call

Config = dict[tuple[str, str], str]


@pytest.fixture
def config() -> Config:
    """Lo que hay en la configuración: (archivo, clave) y su valor."""
    return {
        ("knighttimerc", "Source"): "Times",
        ("knighttimerc", "SunsetStart"): "20:00:00",
        ("knighttimerc", "SunriseStart"): "07:00:00",
    }


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch, config: Config) -> ModuleType:
    path = Path(__file__).with_name("tool.py")
    spec = importlib.util.spec_from_file_location("night_light_tool", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def run(*order: str) -> str:
        place = (order[order.index("--file") + 1], order[order.index("--key") + 1])
        if order[0] == module.READ:
            return config.get(place, "")
        if "--delete" in order:
            config.pop(place, None)
        else:
            config[place] = order[-1]
        return ""

    monkeypatch.setattr(module, "_run", run)
    return module


@pytest.mark.parametrize("before", ["noche", "siempre", "nunca"])
@pytest.mark.parametrize("wanted", ["noche", "siempre", "nunca"])
def test_change_and_undo(tool: ModuleType, config: Config, before: str, wanted: str) -> None:
    tool.apply({"cuando": before}, tool.plan({"cuando": before}))
    kept = dict(config)
    plan = tool.plan({"cuando": wanted})
    assert config == kept  # el plan solo mira
    assert bool(plan.already) is (before == wanted)
    tool.apply({"cuando": wanted}, plan)
    assert tool.mode(tool.current()) == wanted
    tool.undo(plan.undo_data)
    assert config == kept


def test_the_plan_says_when(tool: ModuleType, config: Config) -> None:
    summary = "Poner la luz nocturna cada noche, de 20:00 a 7:00."
    assert tool.plan({"cuando": "noche"}).summary == summary
    config["knighttimerc", "Source"] = "Location"
    assert "desde que anochece" in tool.plan({"cuando": "noche"}).summary


def test_without_kde_it_says_so(monkeypatch: pytest.MonkeyPatch, tool: ModuleType) -> None:
    monkeypatch.undo()
    monkeypatch.setattr(tool, "READ", "/no/existe")
    with pytest.raises(ValueError, match="configuración de la pantalla"):
        tool.plan({"cuando": "noche"})


@pytest.mark.parametrize(
    ("request_", "when"),
    [
        ("Pon la luz nocturna", "noche"),
        ("¿Puedes activar el filtro de luz azul por las noches?", "noche"),
        ("Deja la luz cálida todo el día", "siempre"),
        ("Quita la luz nocturna, por favor", "nunca"),
    ],
)
def test_clear_phrases(request_: str, when: str) -> None:
    call = shortcut_call(request_, load_catalog(Path(__file__).parents[1]))
    assert call is not None and call.tool is not None
    assert (call.tool.name, call.arguments) == ("night_light", {"cuando": when})
