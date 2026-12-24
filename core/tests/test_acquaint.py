"""Lo que alguien cuenta de sí al pedir otra cosa: qué se ofrece recordar y qué no (decisión 78)."""

from __future__ import annotations

import json
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from soia_core.acquaint import is_known, key, learnt
from soia_core.agent import Agent
from soia_core.catalog import load_catalog
from soia_core.daemon import answer
from soia_core.executor import Executor
from soia_core.history import History
from soia_core.memory import Memory
from soia_core.suggestions import Settings

TOOLS = Path(__file__).parents[2] / "tools"


@pytest.mark.parametrize(
    ("request_", "fact"),
    [
        (
            "Soy profesora de primaria y necesito un programa para hacer fichas",
            "Es profesora de primaria.",
        ),
        ("soy autónomo, ¿qué uso para hacer facturas?", "Es autónomo."),
        ("Como soy fotógrafa necesito espacio", "Es fotógrafa."),
        ("Es que soy jubilada y se me hace difícil", "Es jubilada."),
        ("soy nuevo en Linux, ¿cómo instalo algo?", "Es nuevo en Linux."),
        ("Hola, me llamo ana maría, ¿qué puedes hacer?", "Se llama Ana María."),
        ("Trabajo de camarero y llego tarde, avísame a las 6", "Trabaja de camarero."),
        ("trabajo desde casa y se me corta internet", "Trabaja desde casa."),
        ("Me dedico a la fotografía, ¿qué me recomiendas?", "Se dedica a la fotografía."),
        ("Estoy estudiando derecho y quiero hacer esquemas", "Estudia derecho."),
        (
            "Uso el ordenador para editar vídeos y jugar, ¿qué gráfica necesito?",
            "Usa el ordenador para editar vídeos y jugar.",
        ),
        (
            "Uso este ordenador para llevar las cuentas de mi tienda",
            "Usa este ordenador para llevar las cuentas de su tienda.",
        ),
        ("Prefiero las respuestas cortas", "Prefiere las respuestas cortas."),
        ("Háblame de usted, por favor", "Prefiere que le hablen de usted."),
    ],
)
def test_what_someone_tells_about_themselves(request_: str, fact: str) -> None:
    assert learnt(request_) == [fact]


def test_several_things_at_once() -> None:
    assert learnt("Me llamo Ana y soy profesora") == ["Se llama Ana.", "Es profesora."]


@pytest.mark.parametrize(
    "request_",
    [
        "Pon el modo oscuro",
        # No lo cuenta: lo pregunta, lo niega, lo supone o lo dice de otra persona.
        "¿Soy profesora?",
        "no soy profesora",
        "si soy autónomo, ¿qué impuestos pago?",
        "mi hija dice que soy mecánico",
        # Es de un texto, no suyo.
        "Traduce «me llamo Luis»",
        "Escribe una carta: me llamo Luis y soy abogado",
        "Corrige esto: soy profesora de mates",
        # Parece un dato y no lo es.
        "me llamo la atención a mí mismo",
        "trabajo en un documento muy largo",
        "soy consciente de eso",
        "me dedico a esto desde hace años",
        "Prefiero el segundo",
        "prefiero que no",
        "Háblame de tus funciones",
    ],
)
def test_what_is_not_about_the_person(request_: str) -> None:
    assert learnt(request_) == []


@pytest.mark.parametrize(
    "request_",
    [
        "Soy diabético y enfermero, busca recetas",
        "Me llamo Ana y tengo depresión",
        "Trabajo en la iglesia",
        "Soy abogada y lesbiana",
        "Soy programador y voto a un partido",
        "Me llamo Ana y mi contraseña es luna",
        "Me llamo Ana y vivo en la calle Mayor",
        "Me llamo Ana 612345678",
        "Trabajo de sindicalista",
        "Me dedico a pagar deudas",
    ],
)
def test_delicate_things_are_never_offered(request_: str) -> None:
    assert learnt(request_) == []


def test_the_evaluation_requests_offer_nothing() -> None:
    """Ninguna petición corriente se confunde con algo personal."""
    cases = tomllib.loads((TOOLS / "evaluacion.toml").read_text(encoding="utf-8"))["caso"]
    assert [c["peticion"] for c in cases if learnt(c["peticion"])] == []


def test_what_is_already_known() -> None:
    known = ["Es profesora de primaria.", "Se llama Ana."]
    assert is_known("Es profesora.", known) and is_known("Se llama Luis.", known)
    assert not is_known("Es autónoma.", known)
    assert "profesora" not in key("Es profesora.")


class FakeModel:
    def __init__(self) -> None:
        self.reply = json.dumps({"responder": "Prueba con LibreOffice."})

    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
        return self.reply


@pytest.fixture
def agent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Agent:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))  # donde guarda la herramienta
    catalog = load_catalog(TOOLS)
    executor = Executor(catalog, History(tmp_path / "historial.json"))
    settings = Settings(tmp_path / "sugerencias.json")
    return Agent(catalog, FakeModel(), executor, Memory(), suggestions=settings)


def send(agent: Agent, **message: object) -> dict[str, Any]:
    return answer(agent, json.dumps(message).encode())


TOLD = "Soy profesora, ¿con qué hago fichas?"


def test_it_answers_and_then_offers_to_remember(agent: Agent) -> None:
    reply = send(agent, peticion=TOLD)
    assert reply["respuesta"] == "Prueba con LibreOffice." and reply["pendiente"] is None
    assert reply["recordar"]["resumen"] == "Recordar: «Es profesora.»."
    assert agent.memory.texts() == []  # nada sin un sí
    done = send(agent, confirmar=reply["recordar"]["id"])
    assert agent.memory.texts() == ["Es profesora."] and done["hecho"]["se_puede_deshacer"]
    send(agent, deshacer=done["hecho"]["id"])
    assert agent.memory.texts() == []


def test_it_does_not_insist(agent: Agent) -> None:
    first = send(agent, peticion=TOLD)
    send(agent, cancelar=first["recordar"]["id"])
    assert send(agent, peticion=TOLD)["recordar"] is None
    assert agent.memory.texts() == []
    stored = agent.suggestions.path.read_text(encoding="utf-8")
    assert "profesora" not in stored  # solo una huella
    # «Olvidarlo todo» quita también las huellas.
    send(agent, borrar_memoria=True)
    assert "recordar:" not in agent.suggestions.path.read_text(encoding="utf-8")


def test_what_it_remembers_is_not_offered(agent: Agent) -> None:
    agent.memory.add("Es profesora de primaria.")
    assert send(agent, peticion=TOLD)["recordar"] is None


def test_it_can_be_turned_off(agent: Agent) -> None:
    assert send(agent, memoria=True)["ofrecer_recordar"] is True
    send(agent, ofrecer_recordar=False)
    assert send(agent, memoria=True)["ofrecer_recordar"] is False
    assert send(agent, peticion=TOLD)["recordar"] is None
    assert agent.suggestions.enabled  # las rutinas van aparte
    send(agent, ofrecer_recordar=True)
    assert send(agent, peticion=TOLD)["recordar"] is not None


def test_a_change_comes_alone(agent: Agent) -> None:
    """Con un cambio por confirmar no se ofrece nada más: habría dos preguntas a la vez."""
    assert isinstance(agent.model, FakeModel)
    agent.model.reply = json.dumps({"remember_preference": {"preferencia": "Es profesora"}})
    reply = send(agent, peticion="Soy profesora, recuérdalo")
    assert reply["pendiente"] is not None and reply["recordar"] is None


def test_the_offer_follows_the_conversation(agent: Agent) -> None:
    offer = send(agent, peticion=TOLD, conversacion="barra")["recordar"]
    [seen] = send(agent, conversacion="barra")["conversacion"]
    assert seen["recordar"]["id"] == offer["id"]
    send(agent, cancelar=offer["id"])
    assert [s.get("recordar") for s in send(agent, conversacion="barra")["conversacion"]] == [
        None,
        None,
    ]


def test_without_the_settings_it_answers_anyway(agent: Agent) -> None:
    agent.suggestions.path.write_text("[]", encoding="utf-8")
    reply = send(agent, peticion=TOLD)
    assert reply["respuesta"] == "Prueba con LibreOffice." and reply["recordar"] is None
