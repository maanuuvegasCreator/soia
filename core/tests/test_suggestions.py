"""f6-sugerencias-uso: sugerencias aprendidas del historial, que proponen y no actúan."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from soia_core.agent import Agent
from soia_core.catalog import load_catalog
from soia_core.daemon import answer
from soia_core.executor import Executor
from soia_core.history import Entry, History
from soia_core.routines import Routines
from soia_core.suggestions import Settings, find, routine_name

TOOLS = Path(__file__).resolve().parents[2] / "tools"
NOW = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)  # viernes
CLEAN = {"dias": 30}


def entry(
    when: datetime,
    tool: str = "clean_downloads",
    args: dict[str, object] | None = None,
    state: str = "hecho",
    origin: str | None = None,
) -> Entry:
    return Entry(
        id=when.strftime("%Y%m%d%H%M"),
        fecha=when.isoformat(),
        herramienta=tool,
        argumentos=dict(CLEAN if args is None else args),
        resumen="Mover a la papelera 2 elementos de Descargas con más de 30 días.",
        cambios=[],
        permiso="usuario",
        reversible=True,
        deshacer="",
        estado=state,
        origen=origin,
    )


def fridays(n: int, hour: int = 18, minute: int = 5) -> list[Entry]:
    """`n` viernes seguidos hacia atrás (11/12, 4/12…) a la misma hora."""
    base = datetime(2026, 12, 11, hour, minute, tzinfo=UTC)
    return [entry(base - timedelta(weeks=i)) for i in range(n)]


def test_weekly_habit_becomes_a_suggestion() -> None:
    catalog = load_catalog(TOOLS)
    [found] = find(fridays(3), catalog, [], NOW, tz=UTC)
    assert (found.frecuencia, found.dia, found.hora) == ("semanal", 5, "18:00")
    assert found.nombre == "Limpiar Descargas" and found.veces == 3
    assert found.text() == (
        "Los viernes sueles pedirme «Limpiar Descargas». ¿Lo hago yo solo, cada viernes a las "
        "18:00?"
    )
    assert found.routine_arguments() == {
        "nombre": "Limpiar Descargas",
        "herramienta": "clean_downloads",
        "argumentos": '{"dias": 30}',
        "frecuencia": "semanal",
        "hora": "18:00",
        "dia_semana": "viernes",
    }


def test_daily_habit_wins_over_weekly() -> None:
    catalog = load_catalog(TOOLS)
    days = [entry(NOW - timedelta(days=d, hours=3, minutes=10)) for d in range(1, 9)]
    [found] = find(days, catalog, [], NOW, tz=UTC)
    assert (found.frecuencia, found.dia, found.hora) == ("diaria", None, "08:45")
    assert found.text().startswith("Casi todos los días me pides «Limpiar Descargas»")


def test_what_does_not_count() -> None:
    catalog = load_catalog(TOOLS)
    assert find(fridays(2), catalog, [], NOW, tz=UTC) == []  # dos semanas no son un hábito
    # Lo deshecho (no lo quería), lo que hizo una rutina y lo antiguo no cuentan.
    undone = [entry(datetime.fromisoformat(e.fecha), state="deshecho") for e in fridays(3)]
    assert find(undone, catalog, [], NOW, tz=UTC) == []
    by_routine = [entry(datetime.fromisoformat(e.fecha), origin="rutina: X") for e in fridays(3)]
    assert find(by_routine, catalog, [], NOW, tz=UTC) == []
    old = [entry(datetime.fromisoformat(e.fecha) - timedelta(weeks=8)) for e in fridays(3)]
    assert find(old, catalog, [], NOW, tz=UTC) == []
    # Distintos argumentos son hábitos distintos: 30 días dos veces y 60 una, no llega.
    mixed = [*fridays(2), entry(datetime(2026, 11, 27, 18, 0, tzinfo=UTC), args={"dias": 60})]
    assert find(mixed, catalog, [], NOW, tz=UTC) == []


def test_routine_names_say_what_they_do() -> None:
    assert routine_name("color_scheme", {"modo": "oscuro"}) == "Poner el tema oscuro"
    assert routine_name("device_mode", {"modo": "juego"}) == "Poner el modo juego"
    assert routine_name("color_scheme", {}) == "Poner el tema"
    assert routine_name("otra", {"x": 1}) == "otra"


def test_only_what_can_be_a_routine() -> None:
    catalog = load_catalog(TOOLS)
    base = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)
    installs = [
        entry(base - timedelta(weeks=i), tool="install_app", args={"app": "org.gimp.GIMP"})
        for i in range(4)
    ]
    assert find(installs, catalog, [], NOW, tz=UTC) == []  # nivel sistema: nunca


def test_existing_routine_and_dismissed_are_not_suggested(tmp_path: Path) -> None:
    catalog = load_catalog(TOOLS)
    [found] = find(fridays(3), catalog, [], NOW, tz=UTC)
    assert find(fridays(3), catalog, [], NOW, dismissed=[found.id], tz=UTC) == []
    store = Routines(tmp_path / "rutinas.json")
    store.add(store.new("Mía", "clean_downloads", CLEAN, ("diaria", None, "09:00")))
    assert find(fridays(3), catalog, store.items(), NOW, tz=UTC) == []


def test_settings_are_private_and_default_on(tmp_path: Path) -> None:
    settings = Settings(tmp_path / "soia" / "sugerencias.json")
    assert settings.enabled and settings.dismissed() == []
    settings.dismiss("abc")
    settings.dismiss("abc")
    settings.set_enabled(False)
    assert not settings.enabled and settings.dismissed() == ["abc"]
    if hasattr(__import__("os"), "geteuid"):
        assert (settings.path.stat().st_mode & 0o777) == 0o600


@pytest.fixture
def agent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Agent:
    # create_routine y clean_downloads usan las rutas de la persona: todo en tmp_path.
    for var in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(var, str(tmp_path))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    catalog = load_catalog(TOOLS)
    history = History(tmp_path / "state" / "soia" / "historial.json")
    history.path.parent.mkdir(parents=True)
    # Viernes recientes, relativos a hoy: el daemon calcula con la hora real.
    today = datetime.now().astimezone()
    last_friday = today - timedelta(days=(today.weekday() - 4) % 7 or 7)
    past = [entry(last_friday.replace(hour=18, minute=0) - timedelta(weeks=i)) for i in range(3)]
    history.path.write_text(json.dumps([asdict(e) for e in past]), encoding="utf-8")

    class Model:
        def chat(self, messages: object, schema: object) -> str:
            raise AssertionError("las sugerencias no pasan por el modelo")

    return Agent(
        catalog,
        Model(),
        Executor(catalog, history),
        routines=Routines(tmp_path / "state" / "soia" / "rutinas.json"),
        suggestions=Settings(tmp_path / "state" / "soia" / "sugerencias.json"),
    )


def ask(agent: Agent, message: dict[str, object]) -> dict[str, object]:
    return answer(agent, json.dumps(message).encode())


def test_daemon_suggests_and_accepting_only_proposes(agent: Agent) -> None:
    reply = ask(agent, {"sugerencias": True})
    assert reply["sugerencias_activadas"] is True
    found = reply["sugerencias"]
    assert isinstance(found, list)
    [item] = found
    assert isinstance(item, dict) and item["cuando"] == "cada viernes a las 18:00"
    accepted = ask(agent, {"aceptar_sugerencia": item["id"]})
    pending = accepted["pendiente"]
    assert isinstance(pending, dict) and pending["herramienta"] == "create_routine"
    assert agent.routines.items() == []  # todavía nada: hace falta confirmar
    done = ask(agent, {"confirmar": pending["id"]})
    assert done["error"] is None
    [routine] = agent.routines.items()
    assert (routine.nombre, routine.frecuencia, routine.dia) == ("Limpiar Descargas", "semanal", 5)
    # Ya es una rutina: deja de sugerirse.
    assert ask(agent, {"sugerencias": True})["sugerencias"] == []


def test_daemon_dismiss_and_turn_off(agent: Agent) -> None:
    found = ask(agent, {"sugerencias": True})["sugerencias"]
    assert isinstance(found, list) and len(found) == 1
    [item] = found
    assert isinstance(item, dict)
    assert ask(agent, {"descartar_sugerencia": item["id"]})["error"] is None
    assert ask(agent, {"sugerencias": True})["sugerencias"] == []
    gone = ask(agent, {"aceptar_sugerencia": item["id"]})
    assert gone["error"] == "no existe" and gone["pendiente"] is None
    off = ask(agent, {"activar_sugerencias": False})
    assert off["error"] is None
    assert ask(agent, {"sugerencias": True})["sugerencias_activadas"] is False
    assert ask(agent, {"activar_sugerencias": "no"})["error"] == "formato no válido"
