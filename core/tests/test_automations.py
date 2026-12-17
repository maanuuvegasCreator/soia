"""Automatizaciones: almacén privado, programación, ejecución con historial/deshacer y daemon."""

from __future__ import annotations

import json
import os
import stat
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest

from soia_core.agent import Agent
from soia_core.automations import MAX_AUTOMATIONS, Automations, is_due, schedule_text
from soia_core.catalog import load_catalog
from soia_core.daemon import answer
from soia_core.executor import Executor
from soia_core.history import History
from soia_core.memory import Memory

GOOD = Path(__file__).parent / "fixtures" / "buenas"


class FakeModel:
    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
        return json.dumps({"herramienta": "responder", "argumentos": {"texto": "Vale."}})


def test_automations_store_is_private_and_bounded(tmp_path: Path) -> None:
    store = Automations(tmp_path / "soia" / "automatizaciones.json")
    item = store.add(
        name="Saludo diario",
        tool="set_greeting",
        arguments={"saludo": "Hola", "archivo": str(tmp_path / "saludo.txt")},
        frequency="diaria",
        time_of_day="09:30",
    )
    assert item.activa is True
    assert schedule_text(item.frecuencia, item.dia, item.hora) == "Todos los días a las 09:30"
    if os.name != "nt":
        assert stat.S_IMODE(store.path.stat().st_mode) == 0o600
        assert stat.S_IMODE(store.path.parent.stat().st_mode) == 0o700

    for n in range(MAX_AUTOMATIONS - 1):
        store.add(
            name=f"Rutina {n}",
            tool="echo_text",
            arguments={"texto": "ok"},
            frequency="manual",
        )
    with pytest.raises(ValueError, match="borra alguna"):
        store.add(
            name="Una de más",
            tool="echo_text",
            arguments={"texto": "ok"},
            frequency="manual",
        )


def test_schedule_matching_and_no_double_run(tmp_path: Path) -> None:
    store = Automations(tmp_path / "auto.json")
    weekly = store.add(
        name="Limpieza del viernes",
        tool="echo_text",
        arguments={"texto": "hola"},
        frequency="semanal",
        day="viernes",
        time_of_day="18:00",
    )
    friday_1800 = datetime(2026, 12, 18, 18, 0, tzinfo=UTC)  # viernes
    thursday_1800 = datetime(2026, 12, 17, 18, 0, tzinfo=UTC)  # jueves
    friday_1801 = datetime(2026, 12, 18, 18, 1, tzinfo=UTC)

    assert is_due(weekly, friday_1800) is True
    assert is_due(weekly, thursday_1800) is False
    assert is_due(weekly, friday_1801) is False

    updated = store.record_run(weekly.id, friday_1800, summary="ok")
    assert is_due(updated, friday_1800) is False

    paused = store.set_active(weekly.id, False)
    next_friday = datetime(2026, 12, 25, 18, 0, tzinfo=UTC)
    assert is_due(paused, next_friday) is False


def test_run_automation_writes_history_and_can_undo(tmp_path: Path) -> None:
    catalog = load_catalog(GOOD)
    target = tmp_path / "saludo.txt"
    target.write_text("Hola", encoding="utf-8")

    history = History(tmp_path / "historial.json")
    store = Automations(tmp_path / "auto.json")
    agent = Agent(
        catalog, FakeModel(), Executor(catalog, history), Memory(tmp_path / "m.json"), store
    )

    store.add(
        name="Saludo de tarde",
        tool="set_greeting",
        arguments={"saludo": "Buenas", "archivo": str(target)},
        frequency="diaria",
        time_of_day="20:00",
        manifest=catalog.get("set_greeting").manifest,  # type: ignore[union-attr]
    )

    due_time = datetime(2026, 12, 17, 20, 0, tzinfo=UTC)
    ran = agent.run_due_automations(due_time)
    assert len(ran) == 1
    assert target.read_text(encoding="utf-8") == "Buenas"
    assert str(ran[0]["resumen"]).startswith("[Rutina: Saludo de tarde]")
    assert ran[0]["se_puede_deshacer"] is True

    # No se dispara dos veces en el mismo minuto
    assert agent.run_due_automations(due_time) == []

    # Deshacer la ejecución automática restaura el archivo original
    entry_id = str(ran[0]["id"])
    undone = answer(agent, json.dumps({"deshacer": entry_id}).encode())
    assert undone["error"] is None
    assert target.read_text(encoding="utf-8") == "Hola"


def test_daemon_protocol_for_automations(tmp_path: Path) -> None:
    catalog = load_catalog(GOOD)
    store = Automations(tmp_path / "auto.json")
    agent = Agent(
        catalog,
        FakeModel(),
        Executor(catalog, History(tmp_path / "h.json")),
        Memory(tmp_path / "m.json"),
        store,
    )
    auto = store.add(
        name="Eco manual",
        tool="echo_text",
        arguments={"texto": "ping"},
        frequency="manual",
    )

    listed = answer(agent, json.dumps({"automatizaciones": True}).encode())
    assert listed["error"] is None
    items = listed["automatizaciones"]
    assert isinstance(items, list) and len(items) == 1
    assert items[0]["cuando"] == "Manual"

    paused = answer(agent, json.dumps({"pausar_automatizacion": auto.id}).encode())
    assert paused["error"] is None
    assert isinstance(paused["automatizacion"], dict)
    assert paused["automatizacion"]["activa"] is False

    resumed = answer(agent, json.dumps({"activar_automatizacion": auto.id}).encode())
    assert resumed["error"] is None
    assert isinstance(resumed["automatizacion"], dict)
    assert resumed["automatizacion"]["activa"] is True

    executed = answer(agent, json.dumps({"ejecutar_automatizacion": auto.id}).encode())
    assert executed["error"] is None
    assert isinstance(executed["hecho"], dict)
    assert executed["hecho"]["herramienta"] == "echo_text"

    deleted = answer(agent, json.dumps({"borrar_automatizacion": auto.id}).encode())
    assert deleted["error"] is None
    assert store.items() == []

    missing = answer(agent, json.dumps({"borrar_automatizacion": "no-existe"}).encode())
    assert missing["error"] is not None

    store.add(name="Otra", tool="echo_text", arguments={"texto": "a"}, frequency="manual")
    cleared = answer(agent, json.dumps({"borrar_automatizaciones": True}).encode())
    assert cleared["error"] is None
    assert store.items() == []


def test_end_to_end_chat_creates_and_undoes_automation_with_real_catalog(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Flujo completo del Asistente con el catálogo real de tools/: chat → propuesta → confirmar →
    aparece en automatizaciones → deshacer la creación."""
    real_tools = Path(__file__).resolve().parents[2] / "tools"
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    monkeypatch.setenv("SOIA_TOOLS_DIR", str(real_tools))

    class AutomationModel:
        def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
            assert "create_automation" in messages[0]["content"]
            return json.dumps(
                {
                    "herramienta": "create_automation",
                    "argumentos": {
                        "nombre": "Modo oscuro a las 9",
                        "herramienta": "color_scheme",
                        "argumentos": "modo=oscuro",
                        "frecuencia": "diaria",
                        "hora": "9:00",
                    },
                }
            )

    catalog = load_catalog(real_tools)
    history = History(tmp_path / "soia" / "historial.json")
    store = Automations()  # usa XDG_STATE_HOME, igual que la herramienta real
    agent = Agent(catalog, AutomationModel(), Executor(catalog, history), Memory(), store)

    # 1. El usuario pide la rutina por chat → el asistente propone (no guarda todavía)
    reply = answer(agent, json.dumps({"peticion": "Cada día a las 9 pon modo oscuro"}).encode())
    assert reply["error"] is None
    pending = reply["pendiente"]
    assert isinstance(pending, dict)
    assert pending["herramienta"] == "create_automation"
    assert store.items() == []

    # 2. El usuario pulsa «Hacerlo» (confirmar) → se guarda y aparece en la lista
    confirmed = answer(agent, json.dumps({"confirmar": pending["id"]}).encode())
    assert confirmed["error"] is None
    hecho = confirmed["hecho"]
    assert isinstance(hecho, dict)
    assert hecho["se_puede_deshacer"] is True

    listed = answer(agent, json.dumps({"automatizaciones": True}).encode())["automatizaciones"]
    assert isinstance(listed, list) and len(listed) == 1
    assert listed[0]["hora"] == "09:00"
    assert listed[0]["cuando"] == "Todos los días a las 09:00"

    # 3. El usuario pulsa «Deshacer» → la rutina se borra
    undone = answer(agent, json.dumps({"deshacer": hecho["id"]}).encode())
    assert undone["error"] is None
    assert store.items() == []
