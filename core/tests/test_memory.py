"""Memoria de preferencias: local, privada, visible y borrable; y su uso en el prompt."""

from __future__ import annotations

import json
import os
import stat
from collections.abc import Sequence
from pathlib import Path

import pytest

from soia_core.agent import Agent
from soia_core.catalog import load_catalog
from soia_core.daemon import answer
from soia_core.executor import Executor
from soia_core.history import History
from soia_core.memory import MAX_ITEMS, Memory

GOOD = Path(__file__).parent / "fixtures" / "buenas"


class FakeModel:
    def __init__(self) -> None:
        self.systems: list[str] = []

    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
        self.systems.append(messages[0]["content"])
        return json.dumps({"herramienta": "responder", "argumentos": {"texto": "Vale."}})


def test_memory_file_is_private_and_deduplicated(tmp_path: Path) -> None:
    memory = Memory(tmp_path / "soia" / "memoria.json")
    memory.add("Prefiere el modo oscuro")
    memory.add("Prefiere   el modo oscuro")
    assert [i.texto for i in memory.items()] == ["Prefiere el modo oscuro"]
    if os.name != "nt":
        assert stat.S_IMODE(memory.path.stat().st_mode) == 0o600
        assert stat.S_IMODE(memory.path.parent.stat().st_mode) == 0o700
    with pytest.raises(ValueError):
        memory.add("   ")


def test_memory_is_bounded(tmp_path: Path) -> None:
    memory = Memory(tmp_path / "m.json")
    for n in range(MAX_ITEMS):
        memory.add(f"dato {n}")
    with pytest.raises(ValueError):
        memory.add("uno más")


def test_agent_uses_memory_and_forgets_at_once(tmp_path: Path) -> None:
    catalog = load_catalog(GOOD)
    memory = Memory(tmp_path / "memoria.json")
    model = FakeModel()
    agent = Agent(catalog, model, Executor(catalog, History(tmp_path / "h.json")), memory)
    memory.add("Se llama Ana y prefiere respuestas cortas")

    answer(agent, json.dumps({"peticion": "hola"}).encode())
    assert "Se llama Ana" in model.systems[-1]

    listed = answer(agent, json.dumps({"memoria": True}).encode())["memoria"]
    assert isinstance(listed, list) and len(listed) == 1
    item_id = listed[0]["id"]
    assert answer(agent, json.dumps({"olvidar": item_id}).encode())["error"] is None
    answer(agent, json.dumps({"peticion": "hola"}).encode())
    assert "Se llama Ana" not in model.systems[-1]

    memory.add("Otra cosa")
    assert answer(agent, json.dumps({"borrar_memoria": True}).encode())["error"] is None
    assert memory.items() == []
    assert answer(agent, json.dumps({"olvidar": "no-existe"}).encode())["error"] is not None
