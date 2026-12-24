"""f10-recordatorios: guardar, avisar a su hora y no perder ninguno."""

from __future__ import annotations

import json
import os
import subprocess
import threading
from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from soia_core import daemon
from soia_core.agent import Agent
from soia_core.catalog import load_catalog
from soia_core.daemon import Scheduler, answer, until_next_minute
from soia_core.executor import Executor
from soia_core.history import History
from soia_core.memory import Memory
from soia_core.reminders import MAX_REMINDERS, ReminderError, Reminders, new, notice
from soia_core.routines import Routines
from soia_core.suggestions import Settings
from soia_core.when import parse

REPO_TOOLS = Path(__file__).resolve().parents[2] / "tools"
NOW = datetime(2026, 12, 23, 10, 20)  # miércoles


class NoModel:
    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
        raise AssertionError("los recordatorios no despiertan al modelo")


def make_agent(tmp_path: Path) -> Agent:
    catalog = load_catalog(REPO_TOOLS)
    return Agent(
        catalog,
        NoModel(),
        Executor(catalog, History(tmp_path / "historial.json")),
        Memory(tmp_path / "memoria.json"),
        Routines(tmp_path / "rutinas.json"),
        Settings(tmp_path / "sugerencias.json"),
        Reminders(tmp_path / "soia" / "recordatorios.json"),
    )


def add(store: Reminders, text: str, when: str) -> str:
    return store.add(new(text, parse(when, NOW))).id


def test_shown_once_at_its_time(tmp_path: Path) -> None:
    agent = make_agent(tmp_path)
    seen: list[tuple[str, str]] = []

    def remind(title: str, body: str) -> bool:
        seen.append((title, body))
        return True

    scheduler = Scheduler(agent, threading.Lock(), remind=remind)
    add(agent.reminders, "Llamar al médico", "a las 6")
    assert scheduler.show_reminders(NOW.replace(hour=17, minute=59)) == []
    assert scheduler.show_reminders(NOW.replace(hour=18, minute=0)) == ["Llamar al médico"]
    assert seen == [("Llamar al médico", "Recordatorio")]
    assert agent.reminders.items() == []
    assert scheduler.show_reminders(NOW.replace(hour=18, minute=1)) == []


def test_missed_while_off_is_shown_once_and_says_when_it_was(tmp_path: Path) -> None:
    store = Reminders(tmp_path / "r.json")
    add(store, "La pastilla", "todos los días a las 9")
    late = datetime(2026, 12, 27, 11, 0)  # cuatro días con el equipo apagado
    (due,) = store.due(late)
    assert notice(due, late)[1] == "Recordatorio. Era para el jueves 24/12 a las 09:00."
    store.shown(due.id, late)
    assert store.due(late) == []
    assert store.items()[0].toca == "2026-12-28T09:00:00"


def test_a_notice_that_did_not_come_out_is_not_lost(tmp_path: Path) -> None:
    agent = make_agent(tmp_path)
    add(agent.reminders, "Sacar la basura", "a las 11")
    ready = [False, True]
    scheduler = Scheduler(agent, threading.Lock(), remind=lambda title, body: ready.pop(0))
    noon = NOW.replace(hour=12)
    assert scheduler.show_reminders(noon) == []  # el escritorio aún está cargando
    assert scheduler.show_reminders(noon) == ["Sacar la basura"]


def test_the_notice_never_reads_the_text_as_an_option(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr("soia_core.daemon.shutil.which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr("soia_core.daemon.subprocess.run", run)
    assert daemon.remind_desktop("--help <b>", "Recordatorio") is True
    (command,) = calls
    assert command[-3:] == ["--", "--help &lt;b&gt;", "Recordatorio"]
    assert "--urgency=critical" in command
    monkeypatch.setattr("soia_core.daemon.shutil.which", lambda name: None)
    assert daemon.remind_desktop("a", "b") is False


def test_the_app_sees_and_removes_them(tmp_path: Path) -> None:
    agent = make_agent(tmp_path)
    reminder = add(agent.reminders, "Regar", "todos los lunes a las 9")
    reply = answer(agent, json.dumps({"rutinas": True}).encode())
    assert reply["rutinas"] == []
    assert reply["recordatorios"] == [
        {
            "id": reminder,
            "nombre": "Regar",
            "cuando": "cada lunes a las 09:00",
            "proxima": "2026-12-28T09:00:00",
        }
    ]
    reply = answer(agent, json.dumps({"borrar_rutina": reminder}).encode())
    assert "recordatorio «Regar»" in str(reply["respuesta"])
    assert agent.reminders.items() == []


def test_file_is_private_and_limits_are_kept(tmp_path: Path) -> None:
    store = Reminders(tmp_path / "soia" / "recordatorios.json")
    for number in range(MAX_REMINDERS):
        add(store, f"Cosa {number}", "mañana")
    with pytest.raises(ReminderError, match="quita alguno"):
        add(store, "Una más", "mañana")
    if os.name != "nt":
        assert store.path.stat().st_mode & 0o777 == 0o600
    store.path.write_text('[{"id": "a"}]', encoding="utf-8")
    with pytest.raises(ReminderError, match="formato"):
        store.items()
    with pytest.raises(ReminderError, match="falta decir"):
        new("  ", parse("mañana", NOW))


def test_reminders_are_looked_at_on_the_minute() -> None:
    now = datetime(2026, 12, 24, 8, 59, 29, 500_000)
    woken = now + timedelta(seconds=until_next_minute(now))
    assert (woken.hour, woken.minute, woken.second) == (9, 0, 0)
