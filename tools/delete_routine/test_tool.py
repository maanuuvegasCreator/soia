"""Pruebas de delete_routine: quitar una rutina sin decir su nombre exacto (f6-quitar-rutina).

Las rutinas se crean directamente con `Routines`, sin pasar por create_routine. El ciclo
completo crear → quitar → deshacer está en las pruebas de create_routine.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from soia_core.routines import Routines
from soia_core.tool import ArgumentError


def _module(monkeypatch: pytest.MonkeyPatch, state: Path) -> ModuleType:
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    spec = importlib.util.spec_from_file_location(
        "delete_routine_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ROUTINES: list[tuple[str, str, dict[str, object], tuple[str, int | None, str]]] = [
    (
        "Perfil de ahorro los sábados",
        "power_profile",
        {"perfil": "ahorro"},
        ("semanal", 6, "10:00"),
    ),
    ("Modo oscuro por la noche", "color_scheme", {"modo": "oscuro"}, ("diaria", None, "22:00")),
    ("Limpiar Descargas", "clean_downloads", {"dias": 30}, ("semanal", 5, "18:00")),
    ("Tema claro por la mañana", "color_scheme", {"modo": "claro"}, ("diaria", None, "07:30")),
]


def _with_routines(monkeypatch: pytest.MonkeyPatch, state: Path) -> ModuleType:
    module = _module(monkeypatch, state)
    store = Routines()
    for name, tool, arguments, when in ROUTINES:
        store.add(store.new(name, tool, arguments, when))
    return module


@pytest.mark.parametrize(
    ("asked", "expected"),
    [
        ("Perfil de ahorro los sábados", "Perfil de ahorro los sábados"),  # nombre exacto
        ("perfil de ahorro los sabados", "Perfil de ahorro los sábados"),
        ("la del perfil de ahorro", "Perfil de ahorro los sábados"),
        ("la de ahorrar batería", "Perfil de ahorro los sábados"),  # «energía batería»
        ("la de los sábados", "Perfil de ahorro los sábados"),
        ("la de las 22:00", "Modo oscuro por la noche"),
        ("la del modo oscuro", "Modo oscuro por la noche"),
        ("la de limpiar descargas de los viernes", "Limpiar Descargas"),
        ("la de borrar las descargas", "Limpiar Descargas"),
        ("la del tema claro", "Tema claro por la mañana"),
    ],
)
def test_finds_the_routine_without_its_exact_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, asked: str, expected: str
) -> None:
    delete = _with_routines(monkeypatch, tmp_path)
    plan = delete.plan({"rutina": asked})
    assert plan.summary.startswith(f"Quitar la rutina «{expected}»")
    assert len(Routines().items()) == len(ROUTINES)  # plan no quita nada


def test_by_id(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    delete = _with_routines(monkeypatch, tmp_path)
    routine = Routines().items()[2]
    assert delete.plan({"rutina": routine.id}).undo_data["id"] == routine.id


def test_ambiguous_asks_which(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """«La del tema» puede ser la del modo oscuro o la del tema claro: no elige al azar."""
    delete = _with_routines(monkeypatch, tmp_path)
    with pytest.raises(ArgumentError, match="Pregunta cuál") as error:
        delete.plan({"rutina": "la de los colores"})
    assert "«Modo oscuro por la noche»" in str(error.value)
    assert "«Tema claro por la mañana»" in str(error.value)
    assert "Limpiar Descargas" not in str(error.value)


def test_nothing_matches_lists_what_there_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    delete = _with_routines(monkeypatch, tmp_path)
    with pytest.raises(
        ArgumentError, match="ninguna rutina ni recordatorio «la del fondo»"
    ) as error:
        delete.plan({"rutina": "la del fondo"})
    assert "«Limpiar Descargas»" in str(error.value)


def test_only_generic_words_do_not_choose(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """«Quita esa rutina» no dice cuál: con varias, nunca se elige una."""
    delete = _with_routines(monkeypatch, tmp_path)
    with pytest.raises(ArgumentError, match="ninguna rutina"):
        delete.plan({"rutina": "quita esa rutina"})


def test_without_routines(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    delete = _module(monkeypatch, tmp_path)
    with pytest.raises(ArgumentError, match="no tiene ninguna rutina"):
        delete.plan({"rutina": "la del perfil de ahorro"})


def test_remove_and_undo_by_description(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    delete = _with_routines(monkeypatch, tmp_path)
    before = Routines().items()
    plan = delete.plan({"rutina": "la del perfil de ahorro"})
    assert delete.apply({"rutina": "la del perfil de ahorro"}, plan).result == {
        "quitada": "Perfil de ahorro los sábados"
    }
    assert [r.nombre for r in Routines().items()] == [
        "Modo oscuro por la noche",
        "Limpiar Descargas",
        "Tema claro por la mañana",
    ]
    delete.undo(plan.undo_data)
    assert sorted(r.id for r in Routines().items()) == sorted(r.id for r in before)
