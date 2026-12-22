"""f6-automatizaciones: rutinas (cuándo tocan, qué pueden hacer) y su ejecución en el agente."""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path

import pytest

from soia_core.agent import Agent
from soia_core.catalog import load_catalog
from soia_core.daemon import Scheduler, answer
from soia_core.executor import Executor
from soia_core.history import History
from soia_core.routines import RoutineError, Routines, check_call, is_due, next_run, schedule

GOOD = Path(__file__).parent / "fixtures" / "buenas"
TOOLS = Path(__file__).resolve().parents[2] / "tools"


def routine_at(tmp_path: Path, when: tuple[str, int | None, str], created: datetime) -> Routines:
    store = Routines(tmp_path / "rutinas.json")
    routine = store.new("Prueba", "set_greeting", {}, when)
    routine.creada = created.isoformat()
    store.add(routine)
    return store


def test_schedule_is_validated() -> None:
    assert schedule("semanal", "Viernes", None, "18:00") == ("semanal", 5, "18:00")
    assert schedule("mensual", None, 1, "7:05") == ("mensual", 1, "07:05")
    assert schedule("diaria", None, None, "23:59") == ("diaria", None, "23:59")
    for bad in (("cada hora", None, None, "10:00"), ("semanal", None, None, "10:00")):
        with pytest.raises(RoutineError):
            schedule(*bad)
    with pytest.raises(RoutineError, match="hora"):
        schedule("diaria", None, None, "25:00")
    with pytest.raises(RoutineError, match="1 al 28"):
        schedule("mensual", None, 31, "10:00")


def test_next_run_daily_weekly_and_monthly(tmp_path: Path) -> None:
    store = Routines(tmp_path / "r.json")
    friday = store.new("a", "x", {}, ("semanal", 5, "18:00"))
    # Miércoles 16/12/2026 a las 10:00 → viernes 18/12 a las 18:00.
    assert next_run(friday, datetime(2026, 12, 16, 10, 0)) == datetime(2026, 12, 18, 18, 0)
    # Justo a esa hora ya no cuenta: la siguiente es la semana que viene.
    assert next_run(friday, datetime(2026, 12, 18, 18, 0)) == datetime(2026, 12, 25, 18, 0)
    daily = store.new("b", "x", {}, ("diaria", None, "08:30"))
    assert next_run(daily, datetime(2026, 12, 16, 9, 0)) == datetime(2026, 12, 17, 8, 30)
    monthly = store.new("c", "x", {}, ("mensual", 1, "09:00"))
    assert next_run(monthly, datetime(2026, 12, 16, 9, 0)) == datetime(2027, 1, 1, 9, 0)
    assert friday.when() == "cada viernes a las 18:00"
    assert monthly.when() == "el día 1 de cada mes a las 09:00"


def test_missed_runs_happen_once(tmp_path: Path) -> None:
    store = routine_at(tmp_path, ("diaria", None, "08:00"), datetime(2026, 12, 10, 12, 0))
    [routine] = store.items()
    # El equipo estuvo apagado varios días: toca, pero una sola vez.
    now = datetime(2026, 12, 16, 12, 0)
    assert is_due(routine, now)
    store.mark_run(routine.id, now)
    [routine] = store.items()
    assert not is_due(routine, now)
    assert is_due(routine, datetime(2026, 12, 17, 8, 0))


def test_only_reversible_user_tools_without_network() -> None:
    catalog = load_catalog(TOOLS)
    check_call(catalog, "clean_downloads", {"dias": 30})
    check_call(catalog, "color_scheme", {"modo": "oscuro"})
    for name in (
        "install_app",
        "disk_usage",
        "create_routine",
        "remember_preference",
        "remember_expression",
        "search_documents",
        "add_search_folder",
        "remove_search_folder",
    ):
        with pytest.raises(RoutineError, match="no puede ir en una rutina"):
            check_call(catalog, name, {})
    with pytest.raises(RoutineError, match="no válidos"):
        check_call(catalog, "clean_downloads", {"dias": "muchos"})
    with pytest.raises(RoutineError, match="ninguna herramienta"):
        check_call(catalog, "rm_rf", {})


def test_store_rejects_duplicates_and_is_private(tmp_path: Path) -> None:
    store = Routines(tmp_path / "soia" / "rutinas.json")
    store.add(store.new("Limpiar Descargas", "clean_downloads", {}, ("diaria", None, "10:00")))
    with pytest.raises(RoutineError, match="Ya hay"):
        store.add(store.new("limpiar descargas", "clean_downloads", {}, ("diaria", None, "11:00")))
    found = store.find("LIMPIAR descargas")
    assert found is not None and store.find(found.id) == found
    assert store.remove(found.id) == found and store.items() == []
    if hasattr(__import__("os"), "geteuid"):
        assert (store.path.stat().st_mode & 0o777) == 0o600


def scheduler_setup(tmp_path: Path, saludo: str) -> tuple[Scheduler, Path, History, list[str]]:
    catalog = load_catalog(GOOD)
    history = History(tmp_path / "historial.json")
    store = Routines(tmp_path / "rutinas.json")
    config = tmp_path / "saludo.txt"
    config.write_text("Hola", encoding="utf-8")
    routine = store.new(
        "Saludo",
        "set_greeting",
        {"saludo": saludo, "archivo": str(config)},
        ("diaria", None, "08:00"),
    )
    routine.creada = datetime(2026, 12, 15, 12, 0).isoformat()
    store.add(routine)

    class Model:
        def chat(self, messages: object, schema: object) -> str:
            raise AssertionError("las rutinas no pasan por el modelo")

    agent = Agent(catalog, Model(), Executor(catalog, history), routines=store)
    notes: list[str] = []
    scheduler = Scheduler(agent, threading.Lock(), lambda title, body: notes.append(title))
    return scheduler, config, history, notes


def test_scheduler_runs_due_routine_with_history_and_undo(tmp_path: Path) -> None:
    scheduler, config, history, notes = scheduler_setup(tmp_path, "Buenas")
    assert scheduler.run_due(datetime(2026, 12, 15, 20, 0)) == []  # aún no toca
    [done] = scheduler.run_due(datetime(2026, 12, 16, 9, 0))
    assert config.read_text(encoding="utf-8") == "Buenas" and "hecho" in done
    [entry] = history.entries()
    assert entry.origen == "rutina: Saludo" and entry.can_undo
    assert notes == ["Rutina «Saludo»"]
    assert scheduler.run_due(datetime(2026, 12, 16, 9, 1)) == []  # una vez por vez
    scheduler.agent.executor.undo(entry.id)
    assert config.read_text(encoding="utf-8") == "Hola"


def test_scheduler_reports_failures_without_retrying(tmp_path: Path) -> None:
    scheduler, config, _, notes = scheduler_setup(tmp_path, "Adiós")  # no está en opciones
    [done] = scheduler.run_due(datetime(2026, 12, 16, 9, 0))
    assert "error" in done and config.read_text(encoding="utf-8") == "Hola"
    assert notes == ["Rutina «Saludo»: no se ha hecho"]
    assert scheduler.run_due(datetime(2026, 12, 16, 9, 5)) == []


def test_daemon_lists_and_removes_routines(tmp_path: Path) -> None:
    scheduler, _, _, _ = scheduler_setup(tmp_path, "Buenas")
    agent = scheduler.agent
    reply = answer(agent, json.dumps({"rutinas": True}).encode())
    routines = reply["rutinas"]
    assert isinstance(routines, list)
    [listed] = routines
    assert isinstance(listed, dict)
    assert listed["nombre"] == "Saludo" and listed["cuando"] == "cada día a las 08:00"
    gone = answer(agent, json.dumps({"borrar_rutina": listed["id"]}).encode())
    assert gone["error"] is None and agent.routines.items() == []
    again = answer(agent, json.dumps({"borrar_rutina": listed["id"]}).encode())
    assert again["error"] == "no existe"


def test_paused_routine_does_not_run_and_resumes_from_now(tmp_path: Path) -> None:
    scheduler, config, _, _ = scheduler_setup(tmp_path, "Buenas")
    store = scheduler.agent.routines
    [routine] = store.items()
    store.set_paused(routine.id, True)
    assert scheduler.run_due(datetime(2026, 12, 18, 9, 0)) == []  # en pausa: nada
    assert config.read_text(encoding="utf-8") == "Hola"
    [public] = store.public()
    assert public["pausada"] is True and public["proxima"] is None
    # Al reactivar no se recupera lo de la pausa: cuenta desde ahora.
    store.set_paused(routine.id, False, now=datetime(2026, 12, 18, 10, 0))
    assert scheduler.run_due(datetime(2026, 12, 18, 10, 1)) == []
    [done] = scheduler.run_due(datetime(2026, 12, 19, 8, 0))
    assert "hecho" in done and config.read_text(encoding="utf-8") == "Buenas"
    with pytest.raises(RoutineError, match="no existe"):
        store.set_paused("nada", True)


def test_daemon_pauses_resumes_and_runs_now(tmp_path: Path) -> None:
    scheduler, config, history, notes = scheduler_setup(tmp_path, "Buenas")
    agent = scheduler.agent
    [routine] = agent.routines.items()

    def ask(message: dict[str, object]) -> dict[str, object]:
        return answer(agent, json.dumps(message).encode())

    paused = ask({"pausar_rutina": routine.id})
    assert paused["error"] is None and "pausado" in str(paused["respuesta"])
    assert agent.routines.items()[0].pausada
    assert ask({"reactivar_rutina": routine.id})["error"] is None
    assert not agent.routines.items()[0].pausada
    since = agent.routines.items()[0].ultima  # reactivada: cuenta desde ahora
    # «Ejecutar ahora»: por el ejecutor, al historial con su origen y se puede deshacer.
    done = ask({"ejecutar_rutina": routine.id})
    entry = done["hecho"]
    assert isinstance(entry, dict) and entry["origen"] == "rutina: Saludo"
    assert config.read_text(encoding="utf-8") == "Buenas" and notes == []
    assert agent.routines.items()[0].ultima == since  # no cambia cuándo toca
    ask({"deshacer": entry["id"]})
    assert config.read_text(encoding="utf-8") == "Hola"
    assert len(history.entries()) == 1
    assert ask({"ejecutar_rutina": "nada"})["error"] == "no existe"
    assert ask({"pausar_rutina": "nada"})["error"] is not None
