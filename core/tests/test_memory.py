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
from soia_core.memory import (
    MAX_ITEMS,
    MAX_PROMPT,
    MAX_SUBSTITUTIONS,
    Memory,
    apply_memory,
    prompt_section,
    relevant,
    request_with_memory,
)

GOOD = Path(__file__).parent / "fixtures" / "buenas"


class FakeModel:
    def __init__(self) -> None:
        self.systems: list[str] = []
        self.requests: list[str] = []

    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
        self.systems.append(messages[0]["content"])
        self.requests.append(messages[-1]["content"])
        return json.dumps({"responder": "Vale."})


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


# --- Expresiones propias (decisión 53) ---

DEFS = [
    "«modo cueva» significa el modo oscuro",
    "«el trasto» significa el ordenador",
    "«dale caña» significa poner el perfil de rendimiento",
]
NOTE = "Le gusta que le llamen «jefa»."


@pytest.mark.parametrize(
    ("request_text", "expected"),
    [
        ("Ponme el MODO CUEVA, porfa", "Ponme el modo oscuro, porfa"),  # sin «el el»
        ("modo cueva", "el modo oscuro"),
        ("Dale caña al trasto", "poner el perfil de rendimiento al ordenador"),
        ("dale cana", "poner el perfil de rendimiento"),  # sin tilde (voz)
        ("¿Qué gráfica lleva el trasto?", "¿Qué gráfica lleva el ordenador?"),
        ("pon  el   modo cueva\nya", "pon  el   modo oscuro\nya"),  # espacios raros
        ("Pon el modo oscuro", "Pon el modo oscuro"),
        ("los modos cuevas", "los modos cuevas"),  # palabras enteras, no trozos
    ],
)
def test_definitions_are_translated(request_text: str, expected: str) -> None:
    asked, rest = apply_memory(request_text, DEFS)
    assert asked == expected
    if asked != request_text:
        assert len(rest) < len(DEFS)  # lo traducido no se repite en el sistema


def test_decomposed_accents_are_not_left_behind() -> None:
    """«café» con la tilde como carácter aparte (lo que a veces da la voz o un teclado)."""
    defs = ["«modo café» significa el modo oscuro"]
    assert request_with_memory("pon modo cafe\u0301", defs) == "pon el modo oscuro"


def test_the_longest_expression_wins() -> None:
    defs = ["«modo» significa perfil", "«modo cueva» significa el modo oscuro"]
    assert request_with_memory("pon el modo cueva", defs) == "pon el modo oscuro"
    assert request_with_memory("pon el modo", defs) == "pon el perfil"


@pytest.mark.parametrize(
    "request_text",
    [
        "A partir de ahora «modo cueva» significa el modo claro, apúntatelo",
        "¿Qué significa modo cueva?",
        "Recuerda que el modo cueva es para la noche",
        "Olvida lo del modo cueva",
        "Cuando diga modo cueva me refiero al modo claro",
        "Al modo cueva lo llamo así por la noche",
    ],
)
def test_talking_about_an_expression_does_not_translate_it(request_text: str) -> None:
    """Si la petición define, pregunta o pide recordar/olvidar, no se toca: si no, se
    guardaría «el modo oscuro» significa el modo claro."""
    asked, rest = apply_memory(request_text, DEFS)
    assert asked == request_text and rest == DEFS  # y la definición sigue en el sistema


@pytest.mark.parametrize(
    ("request_text", "expected"),
    [
        ("te digo que pongas el modo cueva", "te digo que pongas el modo oscuro"),
        ("Recuérdame poner el modo cueva a las 10", "Recuérdame poner el modo oscuro a las 10"),
        ("olvídate y pon el modo cueva", "olvídate y pon el modo oscuro"),
        ("Te llamo luego, pon el modo cueva", "Te llamo luego, pon el modo oscuro"),
        (
            "la diferencia es significativa, pon el modo cueva",
            "la diferencia es significativa, pon el modo oscuro",
        ),
        ("l'ordenador, modo cueva d'aquí", "l'ordenador, el modo oscuro d'aquí"),  # apóstrofos
    ],
)
def test_normal_requests_are_still_translated(request_text: str, expected: str) -> None:
    assert request_with_memory(request_text, DEFS) == expected


def test_old_lines_and_loose_accents() -> None:
    assert request_with_memory("pon el modo cueva", ["«modo cueva» significa el modo oscuro."]) == (
        "pon el modo oscuro"
    )
    defs = ["«modo q\u0301» significa el modo oscuro"]
    assert request_with_memory("pon modo q\u0301", defs) == "pon el modo oscuro"


def test_quoted_text_is_left_alone() -> None:
    assert request_with_memory("Escribe «modo cueva» en el título", DEFS) == (
        "Escribe «modo cueva» en el título"
    )


@pytest.mark.parametrize(
    "line",
    [
        "«Kdenlive» es el programa que uso para editar vídeo",  # «es» no es una definición
        "«dale caña» quiere decir: rendimiento",
        "«modo cueva» significa el modo oscuro. Lo usa de noche y «modo playa» el claro",
    ],
)
def test_only_the_exact_form_is_translated(line: str) -> None:
    asked, rest = apply_memory("instala Kdenlive y dale caña al modo cueva", [line])
    assert asked.startswith("instala Kdenlive y dale caña al modo cueva")
    assert rest == [line]


@pytest.mark.parametrize("expression", ["\u0301\u0301", "...", "  "])
def test_expressions_without_letters_are_ignored(expression: str) -> None:
    line = f"«{expression}» significa hola"
    for text in ("¿qué?", "ok.", "pon ...... ya"):
        assert apply_memory(text, [line]) == (text, [line])


def test_output_does_not_grow_without_limit() -> None:
    defs = ["«aa» significa " + "x" * 90]
    asked = request_with_memory(" ".join(["aa"] * 500), defs)
    assert asked.count("x" * 90) == MAX_SUBSTITUTIONS


def test_other_quoted_lines_go_next_to_the_request() -> None:
    asked, rest = apply_memory("Hola jefa, pon el modo cueva", [*DEFS, NOTE])
    note = f"(Lo que recuerdas de esta persona y viene al caso: {NOTE})"
    assert asked == f"Hola jefa, pon el modo oscuro\n\n{note}"
    assert NOTE in rest and DEFS[0] not in rest
    assert relevant("hola, jefa", [NOTE, DEFS[1]]) == [NOTE]


def test_agent_translates_and_forgets_at_once(tmp_path: Path) -> None:
    catalog = load_catalog(GOOD)
    memory = Memory(tmp_path / "memoria.json")
    model = FakeModel()
    agent = Agent(catalog, model, Executor(catalog, History(tmp_path / "h.json")), memory)
    memory.add(DEFS[0])
    memory.add(NOTE)
    agent.handle("Ponme el modo cueva")
    assert model.requests[-1] == "Ponme el modo oscuro"
    assert DEFS[0] not in model.systems[-1] and NOTE in model.systems[-1]
    memory.clear()  # olvidarlo es inmediato también aquí
    agent.handle("Ponme el modo cueva")
    assert model.requests[-1] == "Ponme el modo cueva"


def test_a_full_memory_does_not_fill_the_model() -> None:
    """Con todo lleno, el modelo ve lo último, en su orden, y las preguntas siguen cabiendo."""
    texts = [f"{n:02} " + "x" * 190 for n in range(MAX_ITEMS)]
    shown = prompt_section(texts)
    assert len(shown) < MAX_PROMPT + 100
    assert shown.endswith(texts[-1]) and texts[0] not in shown
    assert shown.index(texts[-2]) < shown.index(texts[-1])
    assert prompt_section(texts[:3]).count("\n- ") == 3
    assert prompt_section([]) == ""
