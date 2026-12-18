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
from soia_core.memory import MAX_ITEMS, Memory, relevant, request_with_memory

GOOD = Path(__file__).parent / "fixtures" / "buenas"


class FakeModel:
    def __init__(self) -> None:
        self.systems: list[str] = []
        self.requests: list[str] = []

    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
        self.systems.append(messages[0]["content"])
        self.requests.append(messages[1]["content"])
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


# --- Expresiones propias: la línea recordada va junto a la petición ---

JARGON = [
    "Cuando dice «modo cueva» quiere el modo oscuro.",
    "Llama «el trasto» al ordenador.",
    "«Dale caña» significa el perfil de rendimiento.",
    'Le gusta que le llamen "jefa".',
    "Prefiere respuestas cortas.",
]


@pytest.mark.parametrize(
    ("request_text", "expected"),
    [
        ("Ponme el MODO CUEVA", [JARGON[0]]),
        ("dale cana al trasto", [JARGON[1], JARGON[2]]),  # sin tilde (voz) y sin el artículo
        ("¿Qué tal, jefa?", [JARGON[3]]),
        ("Pon el modo oscuro", []),
        ("modos cuevas", []),  # palabras enteras, no trozos
        ("cueva modo", []),
    ],
)
def test_relevant_expressions(request_text: str, expected: list[str]) -> None:
    assert relevant(request_text, JARGON) == expected


def test_request_with_memory_only_adds_what_matters() -> None:
    assert request_with_memory("Pon el modo oscuro", JARGON) == "Pon el modo oscuro"
    text = request_with_memory("Ponme el modo cueva", JARGON)
    assert text.startswith("Ponme el modo cueva\n\n(")
    assert JARGON[0] in text and JARGON[4] not in text


def test_agent_puts_matching_memory_next_to_the_request(tmp_path: Path) -> None:
    catalog = load_catalog(GOOD)
    memory = Memory(tmp_path / "memoria.json")
    model = FakeModel()
    agent = Agent(catalog, model, Executor(catalog, History(tmp_path / "h.json")), memory)
    memory.add(JARGON[0])
    agent.handle("Ponme el modo cueva")
    assert model.requests[-1].startswith("Ponme el modo cueva\n\n")
    assert JARGON[0] in model.requests[-1] and JARGON[0] in model.systems[-1]
    memory.clear()  # olvidarlo es inmediato también aquí
    agent.handle("Ponme el modo cueva")
    assert model.requests[-1] == "Ponme el modo cueva"


DEFINITIONS = [
    "«modo cueva» significa el modo oscuro.",
    "«el trasto» significa el ordenador",
    "«Dale caña» quiere decir: poner el perfil de rendimiento.",
    'Le gusta que le llamen "jefa".',
]


@pytest.mark.parametrize(
    ("request_text", "expected"),
    [
        ("Ponme el MODO CUEVA, porfa", "Ponme el modo oscuro, porfa"),  # sin «el el»
        ("modo cueva", "el modo oscuro"),
        ("Dale caña al trasto", "poner el perfil de rendimiento al ordenador"),
        ("dale cana", "poner el perfil de rendimiento"),
        ("¿Qué gráfica lleva el trasto?", "¿Qué gráfica lleva el ordenador?"),
        ("Pon el modo oscuro", "Pon el modo oscuro"),
        ("los modos cuevas", "los modos cuevas"),
    ],
)
def test_definitions_are_translated(request_text: str, expected: str) -> None:
    assert request_with_memory(request_text, DEFINITIONS) == expected


def test_definitions_and_notes_together() -> None:
    text = request_with_memory("Hola jefa, pon el modo cueva", DEFINITIONS)
    assert text.startswith("Hola jefa, pon el modo oscuro\n\n(")
    assert DEFINITIONS[3] in text and DEFINITIONS[0] not in text
