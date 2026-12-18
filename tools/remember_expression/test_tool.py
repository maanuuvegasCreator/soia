"""Pruebas de remember_expression, incluida la del deshacer."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from soia_core.memory import Memory, apply_memory
from soia_core.tool import ArgumentError


def _module(monkeypatch: pytest.MonkeyPatch, state: Path) -> ModuleType:
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    spec = importlib.util.spec_from_file_location(
        "remember_expression_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_remember_translate_and_undo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = _module(monkeypatch, tmp_path)
    args = {"expresion": " «Modo   cueva» ", "significado": "el modo oscuro."}
    plan = module.plan(args)
    assert plan.summary == "Recordar: «Modo cueva» significa el modo oscuro."
    assert Memory().items() == []  # plan no guarda nada

    outcome = module.apply(args, plan)
    [item] = Memory().items()
    assert item.texto == "«Modo cueva» significa el modo oscuro"
    assert outcome.undo_data == {"id": item.id, "antes": []}
    # Desde ahora, el agente la traduce en la petición y no la repite en el sistema.
    assert apply_memory("ponme el modo cueva", Memory().texts()) == ("ponme el modo oscuro", [])

    module.undo(outcome.undo_data)
    assert Memory().items() == []
    assert apply_memory("ponme el modo cueva", Memory().texts()) == ("ponme el modo cueva", [])


@pytest.mark.parametrize(
    "args",
    [
        {"expresion": "...", "significado": "el modo oscuro"},
        {"expresion": "modo cueva", "significado": "  "},
        {"expresion": "x" * 61, "significado": "el modo oscuro"},
        {"expresion": "de", "significado": "del"},
        {"expresion": "Los", "significado": "las"},
    ],
)
def test_rejects_what_cannot_be_translated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, args: dict[str, str]
) -> None:
    module = _module(monkeypatch, tmp_path)
    with pytest.raises(ArgumentError):
        module.plan(args)
    assert Memory().items() == []


def test_redefining_replaces_and_undo_restores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _module(monkeypatch, tmp_path)
    Memory().add("«modo cueva» significa el modo oscuro")
    Memory().add("Prefiere respuestas cortas")
    args = {"expresion": "Modo Cueva", "significado": "el modo claro"}
    outcome = module.apply(args, module.plan(args))
    assert [i.texto for i in Memory().items()] == [
        "Prefiere respuestas cortas",
        "«Modo Cueva» significa el modo claro",
    ]
    assert apply_memory("pon el modo cueva", Memory().texts())[0] == "pon el modo claro"
    module.undo(outcome.undo_data)
    assert sorted(i.texto for i in Memory().items()) == [
        "Prefiere respuestas cortas",
        "«modo cueva» significa el modo oscuro",
    ]


def test_undo_out_of_order_does_not_contradict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Deshacer la primera de dos redefiniciones no resucita la definición vieja."""
    module = _module(monkeypatch, tmp_path)
    Memory().add("«modo cueva» significa el modo oscuro")
    first = {"expresion": "modo cueva", "significado": "el modo claro"}
    second = {"expresion": "modo cueva", "significado": "el modo automático"}
    o1 = module.apply(first, module.plan(first))
    module.apply(second, module.plan(second))
    module.undo(o1.undo_data)
    assert [i.texto for i in Memory().items()] == ["«modo cueva» significa el modo automático"]


def test_undo_after_forgetting_in_the_app_restores_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _module(monkeypatch, tmp_path)
    Memory().add("«modo cueva» significa el modo oscuro")
    args = {"expresion": "modo cueva", "significado": "el modo claro"}
    outcome = module.apply(args, module.plan(args))
    Memory().clear()  # la persona lo olvida todo desde la app
    module.undo(outcome.undo_data)
    assert Memory().items() == []
