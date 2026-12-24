"""Pruebas de create_reminder: crear, ver, quitar y deshacer."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from soia_core.catalog import load_catalog, repeatable, shortcut_call
from soia_core.reminders import Reminders
from soia_core.tool import ArgumentError, Tool

TOOLS = Path(__file__).resolve().parents[1]


@pytest.fixture
def tools(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Tool]:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    return {tool.name: tool for tool in load_catalog(TOOLS).tools}


def do(tool: Tool, args: Mapping[str, object]) -> dict[str, object]:
    outcome = tool.apply(args, tool.plan(args))
    return outcome.undo_data or outcome.result


def test_create_and_undo(tools: dict[str, Tool], tmp_path: Path) -> None:
    create = tools["create_reminder"]
    args = {"texto": "llamar al médico", "cuando": "mañana a las 6"}
    plan = create.plan(args)
    assert plan.summary.startswith("Recordarte «Llamar al médico» mañana, ")
    assert plan.summary.endswith("a las 18:00.")
    assert not list(tmp_path.rglob("*.json")), "planear no guarda nada"
    undo_data = create.apply(args, plan).undo_data
    assert undo_data is not None
    (saved,) = Reminders().items()
    assert saved.texto == "Llamar al médico"
    create.undo(undo_data)
    assert Reminders().items() == []


def test_what_is_shown_is_what_is_done(tools: dict[str, Tool]) -> None:
    """«En 20 minutos» no se corre mientras la persona decide si acepta."""
    plan = tools["create_reminder"].plan({"texto": "El horno", "cuando": "en 20 minutos"})
    fixed = plan.fixed_arguments
    assert fixed is not None
    again = tools["create_reminder"].plan(fixed)
    assert again.summary == plan.summary
    expected = datetime.now() + timedelta(minutes=20)
    shown = datetime.strptime(str(fixed["cuando"]), "%Y-%m-%d %H:%M")
    assert abs(shown - expected) < timedelta(minutes=2)


@pytest.mark.parametrize(
    "when", ["todos los lunes a las 6", "cada día a las 10", "el 5 de cada mes", "los sábados"]
)
def test_what_repeats_is_kept_too(tools: dict[str, Tool], when: str) -> None:
    create = tools["create_reminder"]
    plan = create.plan({"texto": "Regar", "cuando": when})
    assert "La primera vez, " in plan.changes[0]
    assert plan.fixed_arguments is not None
    assert create.plan(plan.fixed_arguments).summary == plan.summary


@pytest.mark.parametrize("when", ["cuando puedas", "cada 8 horas", "ayer"])
def test_asks_when_it_is_not_clear(tools: dict[str, Tool], when: str) -> None:
    with pytest.raises(ArgumentError) as error:
        tools["create_reminder"].plan({"texto": "La pastilla", "cuando": when})
    assert "pregúntale cuándo" in error.value.hint  # al modelo; a la persona no se le enseña
    assert "pregúntale" not in str(error.value)


def test_reminders_are_listed_and_removed_like_routines(tools: dict[str, Tool]) -> None:
    do(tools["create_reminder"], {"texto": "Llamar al médico", "cuando": "mañana a las 10"})
    do(tools["create_reminder"], {"texto": "Regar las plantas", "cuando": "los lunes a las 9"})
    listing = tools["list_routines"]
    text = listing.apply({}, listing.plan({})).brief
    assert text is not None and "Rutinas" not in text
    assert "«Llamar al médico», mañana" in text
    assert "«Regar las plantas», cada lunes a las 09:00" in text

    remove = tools["delete_routine"]
    args = {"rutina": "el recordatorio de lo del médico"}
    plan = remove.plan(args)
    assert plan.summary.startswith("Quitar el recordatorio «Llamar al médico»")
    remove.apply(args, plan)
    assert [r.texto for r in Reminders().items()] == ["Regar las plantas"]
    assert plan.undo_data is not None
    remove.undo(json.loads(json.dumps(plan.undo_data)))  # como sale del historial
    assert [r.texto for r in Reminders().items()] == ["Llamar al médico", "Regar las plantas"]


def test_a_routine_cannot_create_reminders(tools: dict[str, Tool]) -> None:
    assert not repeatable(tools["create_reminder"])


@pytest.mark.parametrize(
    ("request_", "text", "when"),
    [
        ("Recuérdame a las 6 llamar al médico", "llamar al médico", "a las 6"),
        ("¿Me puedes avisar mañana de que hay que regar?", "hay que regar", "mañana"),
        ("Quiero que me avises a las 5 de la reunión, por favor", "la reunión", "a las 5"),
        (
            "Cada día a las 9 me tomo la pastilla, avísame",
            "me tomo la pastilla",
            "Cada día a las 9",
        ),
        ("Todos los lunes a las 9, recuérdame regar", "regar", "Todos los lunes a las 9"),
        ("Ponme una alarma a las 7", "Alarma", "a las 7"),
        ("Despiértame mañana a las 8", "Alarma", "mañana a las 8"),
        ("Avísame en media hora", "Aviso", "en media hora"),
        ("Recuérdame comprar pan", "comprar pan", ""),
    ],
)
def test_clear_requests_do_not_need_the_model(request_: str, text: str, when: str) -> None:
    call = shortcut_call(request_, load_catalog(TOOLS))
    assert call is not None and call.tool is not None and call.tool.name == "create_reminder"
    assert call.arguments == {"texto": text, "cuando": when}


@pytest.mark.parametrize(
    "request_",
    [
        "Recuerda que prefiero el modo oscuro",
        "No me avises a las 6",
        "Dile a Ana recuérdame a las 6 llamar al médico",
        "Recuérdame a las 6 2 cafés",
        "Avísame",
        "¿Qué es un recordatorio?",
    ],
)
def test_other_requests_are_not_reminders(request_: str) -> None:
    assert shortcut_call(request_, load_catalog(TOOLS)) is None


def test_without_a_when_it_says_how_to_ask(tools: dict[str, Tool]) -> None:
    with pytest.raises(ArgumentError, match=r"falta decir cuándo, p\. ej\. «recuérdame a las 6"):
        tools["create_reminder"].plan({"texto": "Comprar pan", "cuando": " "})
