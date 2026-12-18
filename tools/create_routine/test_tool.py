"""Pruebas de create_routine, delete_routine y list_routines, incluidos sus deshacer."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from soia_core.routines import Routines

TOOLS = Path(__file__).resolve().parents[1]


def _module(name: str, monkeypatch: pytest.MonkeyPatch, state: Path) -> ModuleType:
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    # La vista previa de clean_downloads mira Descargas: nunca la de quien ejecuta las pruebas.
    for var in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(var, str(state))
    spec = importlib.util.spec_from_file_location(f"{name}_tool", TOOLS / name / "tool.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FRIDAY = {
    "nombre": "Limpiar Descargas",
    "herramienta": "clean_downloads",
    "argumentos": {"dias": 30},
    "cada": "viernes",
    "hora": "18:00",
}


def test_create_list_delete_and_undo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    create = _module("create_routine", monkeypatch, tmp_path)
    plan = create.plan(FRIDAY)
    assert plan.summary == "Crear la rutina «Limpiar Descargas»."
    assert "Cuándo: cada viernes a las 18:00." in plan.changes
    assert Routines().items() == []  # plan no guarda nada

    outcome = create.apply(FRIDAY, plan)
    [routine] = Routines().items()
    assert routine.argumentos == {"dias": 30} and outcome.undo_data == {"id": routine.id}

    listed = _module("list_routines", monkeypatch, tmp_path)
    result = listed.apply({}, listed.plan({})).result
    assert result["total"] == 1 and result["rutinas"][0]["cuando"] == "cada viernes a las 18:00"

    delete = _module("delete_routine", monkeypatch, tmp_path)
    removal = delete.plan({"rutina": "limpiar descargas"})
    delete.apply({"rutina": "limpiar descargas"}, removal)
    assert Routines().items() == []
    delete.undo(removal.undo_data)  # vuelve tal como estaba
    assert [r.id for r in Routines().items()] == [routine.id]

    create.undo(outcome.undo_data)
    assert Routines().items() == []


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"herramienta": "install_app", "argumentos": {}}, "no puede ir en una rutina"),
        ({"argumentos": '{"dias": 30}'}, "un objeto"),
        ({"argumentos": {"dias": "muchos"}}, "número entero"),
        ({"argumentos": {"perfil": "ahorro"}}, "desconocido"),
        ({"cada": "festivo"}, "día de la semana"),
        ({"cada": "mes"}, "un día del 1 al 28"),
        ({"hora": "6 de la tarde"}, "hora"),
    ],
)
def test_invalid_routines_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: dict[str, object], error: str
) -> None:
    create = _module("create_routine", monkeypatch, tmp_path)
    args = {**FRIDAY, **change}
    with pytest.raises(ValueError, match=error):
        create.plan(args)


@pytest.mark.parametrize(
    ("change", "when"),
    [
        ({"cada": "día"}, "cada día a las 18:00"),
        ({"cada": "domingo"}, "cada domingo a las 18:00"),
        ({"cada": "mes", "dia_mes": 15}, "el día 15 de cada mes a las 18:00"),
    ],
)
def test_every_day_week_or_month(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: dict[str, object], when: str
) -> None:
    create = _module("create_routine", monkeypatch, tmp_path)
    assert f"Cuándo: {when}." in create.plan({**FRIDAY, **change}).changes


def test_delete_unknown_routine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    delete = _module("delete_routine", monkeypatch, tmp_path)
    with pytest.raises(ValueError, match="ninguna rutina"):
        delete.plan({"rutina": "no existe"})
