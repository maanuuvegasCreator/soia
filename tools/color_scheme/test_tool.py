"""Pruebas de color_scheme, incluida la del deshacer (sin tocar el escritorio de verdad)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest


def _module(monkeypatch: pytest.MonkeyPatch, config: Path) -> tuple[ModuleType, list[list[str]]]:
    spec = importlib.util.spec_from_file_location(
        "color_scheme_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    calls: list[list[str]] = []

    def fake_run(command: list[str], **kwargs: object) -> None:
        # Imita a plasma-apply-colorscheme: escribe el esquema en kdeglobals.
        calls.append(command)
        assert kwargs.get("check") is True and "shell" not in kwargs
        (config / "kdeglobals").write_text(f"[General]\nColorScheme={command[1]}\n", "utf-8")

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    return module, calls


def test_dark_mode_and_undo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module, calls = _module(monkeypatch, tmp_path)
    (tmp_path / "kdeglobals").write_text(
        "[General]\nColorScheme=BreezeClassic\nName[es]=x\n\n[Colors:Button]\nA=1\n", "utf-8"
    )
    plan = module.plan({"modo": "oscuro"})
    assert plan.undo_data == {"esquema": "BreezeClassic"} and calls == []  # plan no toca nada

    outcome = module.apply({"modo": "oscuro"}, plan)
    assert outcome.result["esquema"] == "BreezeDark" and module.current_scheme() == "BreezeDark"

    module.undo(plan.undo_data)
    assert module.current_scheme() == "BreezeClassic"
    assert calls == [[module.APPLY, "BreezeDark"], [module.APPLY, "BreezeClassic"]]


def test_without_config_the_default_is_light(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, calls = _module(monkeypatch, tmp_path)
    plan = module.plan({"modo": "claro"})
    assert plan.undo_data == {"esquema": "BreezeLight"}
    assert module.apply({"modo": "claro"}, plan).result["ya_estaba"] is True
    assert calls == []


def test_strange_names_are_never_passed_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module, calls = _module(monkeypatch, tmp_path)
    (tmp_path / "kdeglobals").write_text("[General]\nColorScheme=$(rm -rf ~)\n", "utf-8")
    assert module.current_scheme() == "BreezeLight"
    with pytest.raises(ValueError):
        module.undo({"esquema": "--help"})
    assert calls == []
