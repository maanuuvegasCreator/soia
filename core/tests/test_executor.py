"""Fase 4: motor de permisos, ciclo plan / apply / undo e historial (protocolo del daemon)."""

from __future__ import annotations

import dataclasses
import json
import os
import stat
from collections.abc import Mapping
from pathlib import Path

import pytest

from soia_core.agent import Agent
from soia_core.catalog import Call, load_catalog
from soia_core.daemon import answer
from soia_core.executor import Executor, ExecutorError
from soia_core.history import History
from soia_core.manifest import Permission
from soia_core.tool import Outcome, Plan, Tool

GOOD = Path(__file__).parent / "fixtures" / "buenas"


class FakeModel:
    def __init__(self, *replies: str) -> None:
        self.replies = list(replies)

    def chat(self, messages: object, schema: object) -> str:
        return self.replies.pop(0)


def greeting(saludo: str, archivo: Path) -> str:
    return json.dumps({"set_greeting": {"saludo": saludo, "archivo": str(archivo)}})


def setup(tmp_path: Path, *replies: str) -> tuple[Agent, History]:
    catalog = load_catalog(GOOD)
    history = History(tmp_path / "estado" / "soia" / "historial.json")
    return Agent(catalog, FakeModel(*replies), Executor(catalog, history)), history


def send(agent: Agent, message: dict[str, object]) -> dict[str, object]:
    return answer(agent, json.dumps(message).encode())


def pending_id(reply: dict[str, object]) -> str:
    pending = reply["pendiente"]
    assert isinstance(pending, dict)
    value = pending["id"]
    assert isinstance(value, str)
    return value


def test_several_changes_together(tmp_path: Path) -> None:
    """«Hacer todo» y «Deshacer todo»: en orden, y si uno falla los demás se hacen igual."""
    first, second = tmp_path / "uno.txt", tmp_path / "dos.txt"
    for config in (first, second):
        config.write_text("Hola", encoding="utf-8")
    agent, history = setup(
        tmp_path, greeting("Buenas", first), greeting("Qué tal", first), greeting("Buenas", second)
    )
    ids = [pending_id(send(agent, {"peticion": "x"})) for _ in range(3)]
    done = send(agent, {"confirmar": " ".join([ids[0], "no-existe", *ids[1:]])})
    assert first.read_text(encoding="utf-8") == "Qué tal"
    assert second.read_text(encoding="utf-8") == "Buenas"
    entries = done["hechos"]
    assert isinstance(entries, list) and len(entries) == len(history.entries()) == 3
    assert "ya no está disponible" in str(done["error"])
    undone = send(agent, {"deshacer": " ".join(entry["id"] for entry in entries)})
    assert undone["error"] is None and isinstance(undone["deshechos"], list)
    assert [c.read_text(encoding="utf-8") for c in (first, second)] == ["Hola", "Hola"]
    assert "hechos" not in send(agent, {"cancelar": "no-existe tampoco"})


def test_confirm_applies_and_undo_restores(tmp_path: Path) -> None:
    config = tmp_path / "saludo.txt"
    config.write_text("Hola", encoding="utf-8")
    agent, history = setup(tmp_path, greeting("Buenas", config))

    reply = send(agent, {"peticion": "cambia el saludo"})
    assert config.read_text(encoding="utf-8") == "Hola"  # el modelo solo propone
    assert not history.path.exists()

    done = send(agent, {"confirmar": pending_id(reply)})
    assert done["error"] is None and config.read_text(encoding="utf-8") == "Buenas"
    entry = done["hecho"]
    assert isinstance(entry, dict)
    assert entry["estado"] == "hecho" and entry["se_puede_deshacer"] is True
    assert "datos_deshacer" not in entry  # lo interno no se enseña
    assert history.get(str(entry["id"])).datos_deshacer == {"archivo": str(config), "antes": "Hola"}

    undone = send(agent, {"deshacer": entry["id"]})
    assert undone["error"] is None and config.read_text(encoding="utf-8") == "Hola"
    again = send(agent, {"deshacer": entry["id"]})
    assert again["error"] is not None  # no se deshace dos veces


def test_snapshot_is_saved_before_acting_even_if_apply_fails(tmp_path: Path) -> None:
    config = tmp_path / "fallar.txt"
    config.write_text("Hola", encoding="utf-8")
    agent, history = setup(tmp_path, greeting("Qué tal", config))
    reply = send(agent, {"peticion": "cambia el saludo"})

    failed = send(agent, {"confirmar": pending_id(reply)})
    assert failed["error"] is not None and "historial" in str(failed["respuesta"])
    [entry] = history.entries()
    assert entry.estado == "fallo" and entry.datos_deshacer is not None and entry.can_undo


def test_proposal_is_used_once_and_can_be_cancelled(tmp_path: Path) -> None:
    config = tmp_path / "saludo.txt"
    agent, _ = setup(tmp_path, greeting("Buenas", config), greeting("Buenas", config))
    first = pending_id(send(agent, {"peticion": "uno"}))
    assert send(agent, {"confirmar": first})["error"] is None
    assert send(agent, {"confirmar": first})["error"] is not None  # ya se usó

    second = pending_id(send(agent, {"peticion": "dos"}))
    assert send(agent, {"cancelar": second})["error"] is None
    assert send(agent, {"confirmar": second})["error"] is not None
    assert send(agent, {"confirmar": "no-existe"})["error"] is not None


def _as_system(tool: Tool) -> Tool:
    return dataclasses.replace(
        tool, manifest=dataclasses.replace(tool.manifest, permission=Permission.SYSTEM)
    )


def test_system_level_runs_with_a_restore_point(tmp_path: Path) -> None:
    catalog = load_catalog(GOOD)
    tool = catalog.get("set_greeting")
    assert tool is not None
    system_tool = _as_system(tool)
    executor = Executor(catalog, History(tmp_path / "h.json"))
    config = tmp_path / "saludo.txt"
    arguments: dict[str, object] = {"saludo": "Buenas", "archivo": str(config)}
    proposal = executor.propose(Call(system_tool, arguments), system_tool.plan(arguments))
    done = executor.confirm(proposal.id)
    assert done["estado"] == "hecho" and config.read_text(encoding="utf-8") == "Buenas"


def test_system_level_without_restore_point_is_refused(tmp_path: Path) -> None:
    catalog = load_catalog(GOOD)
    tool = catalog.get("set_greeting")
    assert tool is not None

    def no_snapshot(args: Mapping[str, object]) -> Plan:
        return Plan(summary="Cambiar el saludo.")

    system_tool = dataclasses.replace(_as_system(tool), plan=no_snapshot)
    executor = Executor(catalog, History(tmp_path / "h.json"))
    config = tmp_path / "saludo.txt"
    arguments: dict[str, object] = {"saludo": "Buenas", "archivo": str(config)}
    proposal = executor.propose(Call(system_tool, arguments), system_tool.plan(arguments))
    with pytest.raises(ExecutorError, match="volver atrás"):
        executor.confirm(proposal.id)
    assert not config.exists()
    assert executor.history.entries() == []


def test_read_tools_are_never_proposals(tmp_path: Path) -> None:
    catalog = load_catalog(GOOD)
    tool = catalog.get("echo_text")
    assert tool is not None
    executor = Executor(catalog, History(tmp_path / "h.json"))
    with pytest.raises(ValueError):
        executor.propose(Call(tool, {"texto": "a"}), tool.plan({"texto": "a"}))


def test_history_can_be_listed_and_cleared(tmp_path: Path) -> None:
    config = tmp_path / "saludo.txt"
    agent, history = setup(tmp_path, greeting("Buenas", config))
    send(agent, {"confirmar": pending_id(send(agent, {"peticion": "x"}))})
    listed = send(agent, {"historial": True})["historial"]
    assert isinstance(listed, list) and len(listed) == 1
    if os.name != "nt":
        assert stat.S_IMODE(history.path.stat().st_mode) == 0o600
        assert stat.S_IMODE(history.path.parent.stat().st_mode) == 0o700
    assert send(agent, {"borrar_historial": True})["error"] is None
    assert send(agent, {"historial": True})["historial"] == []


def test_malformed_messages_are_rejected(tmp_path: Path) -> None:
    agent, _ = setup(tmp_path)
    messages: list[dict[str, object]] = [
        {"confirmar": 3},
        {"historial": "si"},
        {"peticion": "a", "confirmar": "b"},
        {},
    ]
    for message in messages:
        assert send(agent, message)["error"] == "formato no válido"


def test_any_tool_failure_is_recorded_and_answered(tmp_path: Path) -> None:
    import subprocess

    catalog = load_catalog(GOOD)
    tool = catalog.get("set_greeting")
    assert tool is not None

    def broken(args: Mapping[str, object], plan: Plan) -> Outcome:
        raise subprocess.CalledProcessError(134, ["programa"])  # p. ej. sin pantalla

    broken_tool = dataclasses.replace(tool, apply=broken)
    history = History(tmp_path / "h.json")
    executor = Executor(catalog, history)
    arguments: dict[str, object] = {"saludo": "Buenas", "archivo": str(tmp_path / "s.txt")}
    proposal = executor.propose(Call(broken_tool, arguments), broken_tool.plan(arguments))
    with pytest.raises(ExecutorError):
        executor.confirm(proposal.id)
    [entry] = history.entries()
    assert entry.estado == "fallo" and entry.can_undo
