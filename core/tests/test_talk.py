"""Una conversación por ventana, y seguir en una lo que se empezó en otra (decisión 76)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from soia_core.agent import Agent
from soia_core.catalog import load_catalog
from soia_core.daemon import answer
from soia_core.executor import Executor
from soia_core.history import History
from soia_core.memory import Memory
from soia_core.talk import MAX_SEEN, MAX_TALKS, Talks

GOOD = Path(__file__).parent / "fixtures" / "buenas"


class FakeModel:
    """Contesta lo preparado, o repite la pregunta. Guarda las preguntas que ve en cada petición."""

    def __init__(self) -> None:
        self.replies: list[str] = []
        self.asked: list[list[str]] = []

    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
        self.asked.append([m["content"] for m in messages if m["role"] == "user"])
        said = json.dumps({"responder": f"Sobre {messages[-1]['content']}"})
        return self.replies.pop(0) if self.replies else said


@pytest.fixture
def model() -> FakeModel:
    return FakeModel()


@pytest.fixture
def agent(tmp_path: Path, model: FakeModel) -> Agent:
    catalog = load_catalog(GOOD)
    history = History(tmp_path / "historial.json")
    return Agent(catalog, model, Executor(catalog, history), Memory(tmp_path / "memoria.json"))


def send(agent: Agent, **message: object) -> dict[str, Any]:
    return answer(agent, json.dumps(message).encode())


def ask(agent: Agent, text: str, window: str, follow: bool = True) -> dict[str, Any]:
    return send(agent, peticion=text, conversacion=window, seguir=follow)


def seen(agent: Agent, window: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = send(agent, conversacion=window)["conversacion"]
    return found


def test_each_window_has_its_own(agent: Agent, model: FakeModel) -> None:
    ask(agent, "el disco", "ventana", follow=False)
    ask(agent, "la capital de Perú", "barra", follow=False)
    ask(agent, "¿y la memoria?", "ventana")
    assert model.asked[-1] == ["el disco", "¿y la memoria?"]
    ask(agent, "¿y la de Chile?", "barra")
    assert model.asked[-1] == ["la capital de Perú", "¿y la de Chile?"]
    send(agent, peticion="hola")  # la terminal y la voz, sin nombre: tampoco estorban
    ask(agent, "gracias", "ventana")
    assert model.asked[-1] == ["el disco", "¿y la memoria?", "gracias"]


def test_what_was_seen_can_go_on_in_another_window(agent: Agent, model: FakeModel) -> None:
    ask(agent, "uno", "barra", follow=False)
    ask(agent, "dos", "barra")
    assert [(s["peticion"], s["respuesta"]) for s in seen(agent, "barra")] == [
        ("uno", "Sobre uno"),
        ("dos", "Sobre dos"),
    ]
    ask(agent, "tres", "barra")  # la ventana sigue con el mismo nombre
    assert model.asked[-1] == ["uno", "dos", "tres"]
    ask(agent, "otra cosa", "barra", follow=False)
    assert [s["peticion"] for s in seen(agent, "barra")] == ["otra cosa"]
    assert seen(agent, "no-existe") == []


def test_an_unanswered_change_can_be_answered_in_the_other_window(
    agent: Agent, model: FakeModel, tmp_path: Path
) -> None:
    config = tmp_path / "saludo.txt"
    config.write_text("Hola", encoding="utf-8")
    arguments = {"saludo": "Buenas", "archivo": str(config)}
    model.replies = [json.dumps({"set_greeting": arguments})]
    ask(agent, "saluda con Buenas", "barra", follow=False)
    [asked] = seen(agent, "barra")
    done = send(agent, confirmar=asked["pendiente"]["id"])
    assert config.read_text(encoding="utf-8") == "Buenas"

    # Lo ya contestado no se ofrece otra vez, y se puede deshacer desde donde se vea.
    first, second = seen(agent, "barra")
    assert first["pendiente"] is None and first["contestados"] == [asked["pendiente"]]
    assert second["peticion"] is None and second["hecho"]["se_puede_deshacer"] is True
    send(agent, deshacer=done["hecho"]["id"])
    assert config.read_text(encoding="utf-8") == "Hola"
    _, second, third = seen(agent, "barra")
    assert second["hecho"]["se_puede_deshacer"] is False and "deshecho" in third


def test_a_change_that_fails_is_told_too(agent: Agent, model: FakeModel, tmp_path: Path) -> None:
    config = tmp_path / "saludo.txt"
    config.write_text("Hola", encoding="utf-8")
    arguments = {"saludo": "Buenas", "archivo": str(config)}
    model.replies = [json.dumps({"set_greeting": arguments})]
    pending = ask(agent, "saluda con Buenas", "barra", follow=False)["pendiente"]
    config.unlink()
    config.mkdir()  # ya no se puede escribir en él
    assert send(agent, confirmar=pending["id"])["error"]
    first, second = seen(agent, "barra")
    assert first["pendiente"] is None and second["error"]


def test_several_changes_answered_one_by_one() -> None:
    talks = Talks()
    talk = talks.open("barra", follow=False)
    talk.note("dos cosas", {"pendiente": None, "pendientes": [{"id": "a"}, {"id": "b"}]})
    talks.answered(["a"], {"respuesta": "Hecho", "hechos": [{"id": "x"}, {"id": "y"}]})
    first = talks.seen("barra")[0]
    assert first["pendientes"] == [{"id": "b"}] and first["contestados"] == [{"id": "a"}]
    talks.answered(["y"], {"respuesta": "Deshecho"})
    assert [e.get("se_puede_deshacer") for e in talks.seen("barra")[1]["hechos"]] == [None, False]  # type: ignore[attr-defined]
    talks.answered(["algo viejo"], {"respuesta": "Deshecho"})  # del Historial: no es de aquí
    assert len(talks.seen("barra")) == 3


def test_only_a_few_and_only_in_memory(agent: Agent) -> None:
    for number in range(MAX_TALKS + 1):
        ask(agent, "hola", f"v{number}", follow=False)
    assert seen(agent, "v0") == [] and len(seen(agent, "v1")) == 1
    for _ in range(MAX_SEEN + 5):
        ask(agent, "hola", "v1")
    assert len(seen(agent, "v1")) == MAX_SEEN
    send(agent, borrar_memoria=True)  # olvidar es olvidar: tampoco lo que se hablaba
    assert seen(agent, "v1") == []


def test_failed_questions_are_not_carried_over(agent: Agent, model: FakeModel) -> None:
    model.replies = ["no es JSON"] * 9
    assert ask(agent, "algo raro", "barra", follow=False)["error"]
    assert seen(agent, "barra") == []


@pytest.mark.parametrize("name", ["../x", "a b", "x" * 65, 3, None, ["a"]])
def test_names_are_checked(agent: Agent, name: object) -> None:
    assert send(agent, peticion="hola", conversacion=name)["error"] == "formato no válido"
    assert send(agent, conversacion=name)["error"] == "formato no válido"
    assert send(agent, historial=True, conversacion="v1")["error"] == "formato no válido"
