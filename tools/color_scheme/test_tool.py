"""Pruebas de color_scheme, incluida la del deshacer (sin tocar el escritorio de verdad)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "color_scheme_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _module(monkeypatch: pytest.MonkeyPatch, config: Path) -> tuple[ModuleType, list[list[str]]]:
    module = _load()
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
    assert outcome.result["esquema"] == "SOIAOscuro" and module.current_scheme() == "SOIAOscuro"

    module.undo(plan.undo_data)
    assert module.current_scheme() == "BreezeClassic"
    assert calls == [[module.APPLY, "SOIAOscuro"], [module.APPLY, "BreezeClassic"]]


def test_without_config_the_default_is_light(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module, calls = _module(monkeypatch, tmp_path)
    plan = module.plan({"modo": "claro"})
    assert plan.undo_data == {"esquema": "SOIAClaro"}
    assert module.apply({"modo": "claro"}, plan).result["ya_estaba"] is True
    assert calls == []


def test_schemes_exist_in_the_image() -> None:
    """Los esquemas que aplica la herramienta son los que instala la imagen."""
    module = _load()
    system_files = Path(__file__).parents[2] / "image/system_files"
    for name in module.SCHEMES.values():
        scheme = system_files / f"usr/share/color-schemes/{name}.colors"
        assert f"ColorScheme={name}\n" in scheme.read_text("utf-8")
    kdeglobals = (system_files / "etc/xdg/kdeglobals").read_text("utf-8")
    assert f"ColorScheme={module.DEFAULT_SCHEME}\n" in kdeglobals


def test_strange_names_are_never_passed_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module, calls = _module(monkeypatch, tmp_path)
    (tmp_path / "kdeglobals").write_text("[General]\nColorScheme=$(rm -rf ~)\n", "utf-8")
    assert module.current_scheme() == "SOIAClaro"
    with pytest.raises(ValueError):
        module.undo({"esquema": "--help"})
    assert calls == []
