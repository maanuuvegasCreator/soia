"""Pruebas de remember_preference, incluida la del deshacer."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from soia_core.memory import Memory


def _module(monkeypatch: pytest.MonkeyPatch, state: Path) -> ModuleType:
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    spec = importlib.util.spec_from_file_location(
        "remember_preference_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_remember_and_undo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = _module(monkeypatch, tmp_path)
    args = {"preferencia": "  Prefiere   el modo oscuro "}
    plan = module.plan(args)
    assert "Prefiere el modo oscuro" in plan.summary
    assert Memory().items() == []  # plan no guarda nada

    outcome = module.apply(args, plan)
    [item] = Memory().items()
    assert item.texto == "Prefiere el modo oscuro" and outcome.undo_data == {"id": item.id}
    assert "Prefiere el modo oscuro" in Memory().prompt_text()

    module.undo(outcome.undo_data)
    assert Memory().items() == [] and Memory().prompt_text() == ""
