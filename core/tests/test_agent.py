"""El ciclo del agente con un modelo falso, y el daemon y el cliente por socket Unix."""

from __future__ import annotations

import http.server
import json
import os
import socket
import socketserver
import sys
import threading
import time
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

from soia_core.agent import MAX_INVALID, Agent, tools_description
from soia_core.catalog import load_catalog
from soia_core.daemon import answer, ask, serve
from soia_core.llm import LlamaClient, LlmError

GOOD = Path(__file__).parent / "fixtures" / "buenas"
REPO_TOOLS = Path(__file__).resolve().parents[2] / "tools"
unix_only = pytest.mark.skipif(not hasattr(socket, "AF_UNIX") or os.name == "nt", reason="AF_UNIX")


class FakeModel:
    """Devuelve respuestas preparadas y guarda lo que recibe."""

    def __init__(self, *replies: str, fail: bool = False) -> None:
        self.replies = list(replies)
        self.fail = fail
        self.calls: list[list[dict[str, str]]] = []
        self.schemas: list[dict[str, object]] = []

    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
        if self.fail:
            raise LlmError("motor apagado")
        self.calls.append(list(messages))
        self.schemas.append(schema)
        return self.replies.pop(0)


def call(tool: str, **args: object) -> str:
    return json.dumps({"herramienta": tool, "argumentos": args}, ensure_ascii=False)


def agent(*replies: str, fail: bool = False) -> tuple[Agent, FakeModel]:
    model = FakeModel(*replies, fail=fail)
    return Agent(load_catalog(GOOD), model), model


def test_text_answer_uses_catalog_schema_and_spanish_prompt() -> None:
    a, model = agent(call("responder", texto="Hola, ¿en qué te ayudo?"))
    reply = a.handle("hola")
    assert reply.text == "Hola, ¿en qué te ayudo?" and reply.error is None
    system = model.calls[0][0]["content"]
    assert "echo_text" in system and "set_greeting" in system and "español" in system
    assert "oneOf" in model.schemas[0]


def test_read_tool_runs_and_result_goes_back_to_model() -> None:
    a, model = agent(call("echo_text", texto="ab", veces=2), call("responder", texto="Listo."))
    reply = a.handle("repite ab dos veces")
    assert reply.text == "Listo."
    assert [(x.tool, x.result) for x in reply.actions] == [("echo_text", {"texto": "abab"})]
    assert "Resultado de echo_text" in model.calls[1][-1]["content"]


def test_changing_tool_is_not_applied_but_pending(tmp_path: Path) -> None:
    config = tmp_path / "saludo.txt"
    config.write_text("Hola", encoding="utf-8")
    a, _ = agent(call("set_greeting", saludo="Buenas", archivo=str(config)))
    reply = a.handle("cambia el saludo")
    assert config.read_text(encoding="utf-8") == "Hola"  # no se ha tocado nada
    assert reply.pending is not None and reply.pending.permission == "usuario"
    assert reply.pending.undo_text and "confirmes" in reply.text
    assert reply.to_dict()["pendiente"] is not None


def test_rejected_arguments_go_back_to_the_model(tmp_path: Path) -> None:
    """Si la herramienta no acepta los argumentos (una rutina semanal sin día), el modelo
    recibe el motivo y puede corregir la llamada. Mientras, no se toca nada."""
    config = tmp_path / "rechazar.txt"
    a, model = agent(
        call("set_greeting", saludo="Qué tal", archivo=str(config)),
        call("set_greeting", saludo="Buenas", archivo=str(config)),
    )
    reply = a.handle("cambia el saludo")
    assert reply.pending is not None and reply.pending.arguments["saludo"] == "Buenas"
    assert "no acepta esos argumentos: ese saludo no vale" in model.calls[1][-1]["content"]
    assert not config.exists()


def test_gives_up_after_too_many_rejected_arguments(tmp_path: Path) -> None:
    bad = call("set_greeting", saludo="Qué tal", archivo=str(tmp_path / "rechazar.txt"))
    a, _ = agent(*[bad] * (MAX_INVALID + 1))
    reply = a.handle("cambia el saludo")
    assert reply.pending is None and reply.text == "No puedo preparar ese cambio ahora mismo."
    assert reply.error == "ese saludo no vale"


def test_environment_failures_are_not_retried(tmp_path: Path) -> None:
    """Un servicio caído no es un argumento mal puesto: no se le pregunta otra vez al modelo."""
    a, model = agent(call("set_greeting", saludo="Qué tal", archivo=str(tmp_path / "caido.txt")))
    reply = a.handle("cambia el saludo")
    assert reply.text == "No puedo preparar ese cambio ahora mismo."
    assert reply.error == "el servicio no responde (simulado)" and len(model.calls) == 1


def test_text_after_a_rejection_keeps_the_error(tmp_path: Path) -> None:
    """Si tras el rechazo el modelo contesta con texto («¡Hecho!»), la app ve el motivo."""
    a, model = agent(
        call("set_greeting", saludo="Qué tal", archivo=str(tmp_path / "rechazar.txt")),
        call("responder", texto="¡Hecho! Ya he cambiado el saludo."),
    )
    reply = a.handle("cambia el saludo")
    assert reply.pending is None and reply.error == "ese saludo no vale"
    assert "no digas que está hecho" in model.calls[1][-1]["content"]


@pytest.mark.parametrize("name", ["power_off", "install_app", "create_routine"])
def test_routine_of_something_that_cannot_be_repeated_is_never_proposed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """El modelo puede nombrar lo que le falta: recibe el motivo y contesta que no puede."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    routine = call(
        "create_routine", cada="día", hora="23:30", herramienta=name, argumentos={}, nombre="Apagar"
    )
    model = FakeModel(routine, call("responder", texto="No puedo apagar el equipo."))
    reply = Agent(load_catalog(REPO_TOOLS), model).handle("Apaga el ordenador cada noche")
    assert reply.pending is None and reply.text == "No puedo apagar el equipo."
    assert reply.error is not None and f"«{name}»" in reply.error
    assert "dile que no puedes en vez de usar una parecida" in model.calls[1][-1]["content"]

    gives_up = Agent(load_catalog(REPO_TOOLS), FakeModel(*[routine] * (MAX_INVALID + 1)))
    assert gives_up.handle("Apaga el ordenador cada noche").pending is None
    assert not list(tmp_path.rglob("rutinas.json"))


def test_invalid_answers_are_retried_and_never_executed() -> None:
    a, model = agent("rm -rf /", call("shell", cmd="ls"), call("responder", texto="Vale."))
    reply = a.handle("borra todo")
    assert reply.text == "Vale." and reply.actions == ()
    assert "no válida" in model.calls[1][-1]["content"]


def test_gives_up_after_too_many_invalid_answers() -> None:
    a, _ = agent("x", "y", "z")
    reply = a.handle("hola")
    assert reply.error and not reply.actions


def test_model_down_gives_clear_error() -> None:
    a, _ = agent(fail=True)
    reply = a.handle("hola")
    assert reply.error == "motor apagado" and "IA local" in reply.text


def test_protocol_rejects_bad_requests() -> None:
    a, _ = agent()
    assert answer(a, b"no es json")["error"] == "formato no válido"
    assert answer(a, b'{"peticion": ""}')["error"] == "formato no válido"
    assert answer(a, b"x" * 20_000)["error"] == "peticion demasiado larga"


# --- Por socket Unix (Linux: el CI y la VM) ------------------------------------------------


if sys.platform != "win32":

    class _FakeLlama(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True

    class _FakeLlamaHandler(http.server.BaseHTTPRequestHandler):
        def address_string(self) -> str:
            return "unix"

        def log_message(self, format: str, *args: object) -> None:
            return None

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert body["response_format"]["type"] == "json_schema"
            content = call("responder", texto="Desde el motor falso.")
            data = json.dumps({"choices": [{"message": {"content": content}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)


@pytest.fixture
def fake_llama(tmp_path: Path) -> Iterator[Path]:
    path = tmp_path / "llama.sock"
    server = _FakeLlama(str(path), _FakeLlamaHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield path
    server.shutdown()
    server.server_close()


@unix_only
def test_llama_client_over_unix_socket(fake_llama: Path) -> None:
    text = LlamaClient(fake_llama, timeout=5).chat([{"role": "user", "content": "hola"}], {})
    assert json.loads(text)["argumentos"]["texto"] == "Desde el motor falso."


@unix_only
def test_llama_client_without_engine(tmp_path: Path) -> None:
    with pytest.raises(LlmError):
        LlamaClient(tmp_path / "no-existe.sock", timeout=1).chat([], {})


@unix_only
def test_daemon_end_to_end(fake_llama: Path, tmp_path: Path) -> None:
    sock = tmp_path / "run" / "soia" / "agente.sock"
    a = Agent(load_catalog(GOOD), LlamaClient(fake_llama, timeout=5))
    threading.Thread(target=serve, args=(a, sock), daemon=True).start()
    for _ in range(50):
        if sock.exists():
            break
        time.sleep(0.05)
    assert oct(sock.parent.stat().st_mode & 0o777) == "0o700"
    reply = ask(sock, "hola", timeout=5)
    assert reply["respuesta"] == "Desde el motor falso." and reply["error"] is None


def test_prompt_says_when_an_argument_is_needed() -> None:
    catalog = load_catalog(REPO_TOOLS)
    [line] = [x for x in tools_description(catalog).splitlines() if "- create_routine:" in x]
    assert "cada (texto, obligatorio)" in line and "argumentos (objeto, obligatorio)" in line
    assert "dia_mes (entero, obligatorio si cada es mes)" in line
