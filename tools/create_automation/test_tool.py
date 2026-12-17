"""Pruebas de create_automation (incluyendo creación, validación y deshacer)."""

from __future__ import annotations

from pathlib import Path

import pytest

from soia_core.automations import Automations
from soia_core.catalog import load_catalog

from . import tool

TOOLS_DIR = Path(__file__).resolve().parents[1]


def test_create_automation_plan_apply_and_undo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    monkeypatch.setenv("SOIA_TOOLS_DIR", str(TOOLS_DIR))
    args: dict[str, object] = {
        "nombre": "Tema oscuro por la noche",
        "herramienta": "color_scheme",
        "argumentos": "modo=oscuro",
        "frecuencia": "diaria",
        "hora": "21:00",
    }
    p = tool.plan(args)
    assert "Tema oscuro por la noche" in p.summary
    assert "Todos los días a las 21:00" in p.summary

    outcome = tool.apply(args, p)
    saved = Automations().items()
    assert len(saved) == 1
    assert saved[0].herramienta == "color_scheme"
    assert saved[0].argumentos == {"modo": "oscuro"}
    assert outcome.undo_data == {"id": saved[0].id}

    assert outcome.undo_data is not None
    tool.undo(outcome.undo_data)
    assert Automations().items() == []


def test_rejects_system_tool_and_self_recursion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    monkeypatch.setenv("SOIA_TOOLS_DIR", str(TOOLS_DIR))

    with pytest.raises(ValueError, match="nivel sistema"):
        tool.plan(
            {
                "nombre": "Instalar solo",
                "herramienta": "install_app",
                "argumentos": "aplicacion=mpv",
                "frecuencia": "manual",
            }
        )

    with pytest.raises(ValueError, match="no se puede automatizar"):
        tool.plan(
            {
                "nombre": "Bucle",
                "herramienta": "create_automation",
                "argumentos": "",
                "frecuencia": "manual",
            }
        )


def test_rejects_invalid_tool_args_and_schedule(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    monkeypatch.setenv("SOIA_TOOLS_DIR", str(TOOLS_DIR))

    with pytest.raises(ValueError, match="no existe"):
        tool.plan(
            {
                "nombre": "Inexistente",
                "herramienta": "no_existe",
                "frecuencia": "manual",
            }
        )

    with pytest.raises(ValueError, match="JSON"):
        tool.plan(
            {
                "nombre": "JSON roto",
                "herramienta": "color_scheme",
                "argumentos": "{mal",
                "frecuencia": "manual",
            }
        )

    with pytest.raises(ValueError, match="día de la semana"):
        tool.plan(
            {
                "nombre": "Sin día",
                "herramienta": "color_scheme",
                "argumentos": '{"modo": "oscuro"}',
                "frecuencia": "semanal",
                "hora": "18:00",
            }
        )


def test_manifest_is_valid_in_catalog() -> None:
    catalog = load_catalog(TOOLS_DIR)
    assert catalog.get("create_automation") is not None
