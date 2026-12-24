"""Pruebas de color_scheme, incluida la del deshacer (sin tocar el escritorio de verdad)."""

from __future__ import annotations

import importlib.util
import os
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
    # Sin esto leería el /etc/xdg del equipo donde corren las pruebas.
    monkeypatch.setenv("XDG_CONFIG_DIRS", str(config / "xdg-vacio"))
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
    assert plan.already == "Ya está puesto el modo claro."
    dark = module.plan({"modo": "oscuro"})
    assert dark.changes == ("Colores: claro → oscuro",) and not dark.already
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


def test_global_theme_scheme_in_kdedefaults_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Elegido el tema global «S.O.I.A. oscuro», Plasma guarda el esquema en
    ~/.config/kdedefaults (delante de /etc/xdg), no en ~/.config/kdeglobals."""
    module, calls = _module(monkeypatch, tmp_path)
    system, defaults = tmp_path / "etc-xdg", tmp_path / "kdedefaults"
    for folder, scheme in ((system, "SOIAClaro"), (defaults, "SOIAOscuro")):
        folder.mkdir()
        (folder / "kdeglobals").write_text(f"[General]\nColorScheme={scheme}\n", "utf-8")
    monkeypatch.setenv("XDG_CONFIG_DIRS", os.pathsep.join((str(defaults), str(system))))
    assert module.current_scheme() == "SOIAOscuro"

    plan = module.plan({"modo": "claro"})
    assert plan.undo_data == {"esquema": "SOIAOscuro"}
    assert module.apply({"modo": "claro"}, plan).result["esquema"] == "SOIAClaro"
    assert calls == [[module.APPLY, "SOIAClaro"]]


def test_strange_names_are_never_passed_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module, calls = _module(monkeypatch, tmp_path)
    (tmp_path / "kdeglobals").write_text("[General]\nColorScheme=$(rm -rf ~)\n", "utf-8")
    assert module.current_scheme() == "SOIAClaro"
    with pytest.raises(ValueError):
        module.undo({"esquema": "--help"})
    assert calls == []
