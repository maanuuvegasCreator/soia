"""El ciclo del agente con un modelo falso, y el daemon y el cliente por socket Unix."""

from __future__ import annotations

import http.server
import json
import os
import re
import socket
import socketserver
import sys
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest

from soia_core.agent import (
    MAX_CONVERSATION,
    MAX_INVALID,
    Agent,
    partial_answer,
    plain_names,
    system_prompt,
    tidy_cut,
    tools_description,
)
from soia_core.catalog import Catalog, load_catalog
from soia_core.daemon import answer, ask, read_ahead, serve, warm_up
from soia_core.llm import (
    MAX_REPLY_TOKENS,
    NO_MODEL,
    ContextFullError,
    LlamaClient,
    LlmError,
    NoModelError,
)
from soia_core.memory import MAX_PROMPT
from soia_core.tool import NothingToDo, Outcome, Plan

GOOD = Path(__file__).parent / "fixtures" / "buenas"
REPO_TOOLS = Path(__file__).resolve().parents[2] / "tools"
ENGINE = REPO_TOOLS.parent / "image/system_files/usr/lib/systemd/system/soia-ia-llama.service"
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


class StreamingFake(FakeModel):
    """Como el motor de verdad: además va entregando lo que lleva escrito, letra a letra."""

    def chat_stream(
        self,
        messages: Sequence[dict[str, str]],
        schema: dict[str, object],
        on_raw: Callable[[str], None],
    ) -> str:
        raw = self.chat(messages, schema)
        for end in range(1, len(raw) + 1):
            on_raw(raw[:end])
        return raw


def call(tool: str, **args: object) -> str:
    value = args["texto"] if tool == "responder" else args
    return json.dumps({tool: value}, ensure_ascii=False)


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


def test_offers_only_the_tools_the_installed_model_can_handle() -> None:
    """El modelo llega (o cambia) con el agente en marcha: lo que se le ofrece va con él."""
    small, large = load_catalog(GOOD).tools
    large = replace(large, manifest=replace(large.manifest, min_level="medio"))
    level = "basico"
    model = FakeModel(*[call("responder", texto="Vale.")] * 2)
    a = Agent(Catalog((small, large)), model, level=lambda: level)
    a.handle("hola")
    assert large.name not in model.calls[0][0]["content"]
    assert large.name not in json.dumps(model.schemas[0])
    level = "medio"
    a.handle("hola")
    assert large.name in model.calls[1][0]["content"]
    assert large.name in json.dumps(model.schemas[1])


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


def test_nothing_to_change_is_answered_without_the_model(tmp_path: Path) -> None:
    """«Instala GIMP» con GIMP ya instalada: ni se confirma nada ni se vuelve a preguntar."""
    echo, greeting = load_catalog(GOOD).tools

    def plan(args: Mapping[str, object]) -> Plan:
        raise NothingToDo("Ya está así.")

    change = call("set_greeting", saludo="Hola", archivo="x")
    model = FakeModel(change, call("responder", texto="De nada."))
    a = Agent(Catalog((echo, replace(greeting, plan=plan))), model)
    reply = a.handle("pon de saludo Hola")
    assert (reply.text, reply.pending, reply.error) == ("Ya está así.", None, None)
    assert len(model.calls) == 1
    a.handle("gracias", follow=True)
    assert model.calls[1][-2]["content"] == call("responder", texto="Ya está así.")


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


def test_missing_model_is_explained_and_is_not_an_error() -> None:
    class JustInstalled(FakeModel):
        def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
            raise NoModelError(NO_MODEL)

    reply = Agent(load_catalog(GOOD), JustInstalled()).handle("hola")
    assert reply.text == NO_MODEL and reply.error is None  # la app no lo pinta como un fallo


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
    assert json.loads(text) == {"responder": "Desde el motor falso."}


@unix_only
def test_llama_client_without_engine(tmp_path: Path) -> None:
    with pytest.raises(LlmError):
        LlamaClient(tmp_path / "no-existe.sock", timeout=1).chat([], {})


def wait_listening(path: Path) -> None:
    """Hasta que acepta conexiones: el archivo del socket aparece un instante antes."""
    for _ in range(250):
        with socket.socket(socket.AF_UNIX) as probe:
            try:
                probe.connect(str(path))
                return
            except OSError:
                time.sleep(0.02)
    pytest.fail("el agente no escucha")


@unix_only
def test_daemon_end_to_end(fake_llama: Path, tmp_path: Path) -> None:
    sock = tmp_path / "run" / "soia" / "agente.sock"
    a = Agent(load_catalog(GOOD), LlamaClient(fake_llama, timeout=5))
    threading.Thread(target=serve, args=(a, sock), daemon=True).start()
    wait_listening(sock)
    assert oct(sock.parent.stat().st_mode & 0o777) == "0o700"
    reply = ask(sock, "hola", timeout=5)
    assert reply["respuesta"] == "Desde el motor falso." and reply["error"] is None


def test_prompt_says_when_an_argument_is_needed() -> None:
    catalog = load_catalog(REPO_TOOLS)
    [line] = [x for x in tools_description(catalog).splitlines() if "- create_routine:" in x]
    assert "cada (texto, obligatorio)" in line and "argumentos (objeto, obligatorio)" in line
    assert "dia_mes (entero, obligatorio si cada es mes)" in line


# --- Respuestas rápidas (decisión 58) ---------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "text"),
    [
        ("", None),
        ('{"resp', None),
        ('{"responder"', None),
        ('{"responder": ', None),
        ('{"responder": "', ""),
        ('{"responder": "Hola', "Hola"),
        ('{"responder":"Hola"}', "Hola"),
        ('{ "responder": "Dos\\nlíneas y \\"comillas\\"', 'Dos\nlíneas y "comillas"'),
        ('{"responder": "A medias\\', "A medias"),  # la barra del escape todavía sin su letra
        ('{"responder": "camb\\u00', "camb"),
        ('{"responder": "camb\\u00ed', "cambí"),
        ('{"responder": "bien \\ud83d', "bien "),  # medio emoji
        ('{"responder": "bien \\ud83d\\ude00', "bien 😀"),
        ('{"echo_text": {"texto": "responder": "', None),  # una herramienta no se enseña
    ],
)
def test_partial_answer(raw: str, text: str | None) -> None:
    assert partial_answer(raw) == text


def test_progress_shows_what_it_reads_and_what_it_writes() -> None:
    model = StreamingFake(
        call("echo_text", texto="ab", veces=2), call("responder", texto="Sale abab.")
    )
    a = Agent(load_catalog(GOOD), model)
    seen: list[dict[str, object]] = []
    reply = a.handle("repite ab", seen.append)
    assert reply.text == "Sale abab."
    assert list(seen[0]) == ["consultando"] and seen[0]["consultando"]
    written = [str(x["parcial"]) for x in seen[1:]]
    assert written[0] == "S" and written[-1] == "Sale abab."  # crece, sin repetir ni ir atrás
    assert all(b.startswith(a_) and a_ != b for a_, b in pairwise(written))
    assert reply.actions[0].summary == seen[0]["consultando"]
    assert reply.to_dict()["acciones"][0]["resumen"] == seen[0]["consultando"]  # type: ignore[index]


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Puedes usar la herramienta echo_text para eso.", "Puedes usar «Repetir» para eso."),
        ("Usa `echo_text` o «echo_text».", "Usa «Repetir» o «Repetir»."),
        ("Wallpaper y wallpaper son inglés.", "Wallpaper y wallpaper son inglés."),
        ("Prueba la herramienta wallpaper.", "Prueba «Fondo»."),
        ("Abre mi_echo_text.txt.", "Abre mi_echo_text.txt."),
    ],
)
def test_tools_are_named_in_spanish(text: str, shown: str) -> None:
    tool = load_catalog(GOOD).get("echo_text")
    assert tool is not None
    named = [
        replace(tool, manifest=replace(tool.manifest, name=name, title=title))
        for name, title in (("echo_text", "Repetir"), ("wallpaper", "Fondo"))
    ]
    assert plain_names(text, Catalog(tuple(named))) == shown


def test_an_id_is_never_seen_while_writing() -> None:
    answer = "Puedes usar la herramienta echo_text ahora."
    a = Agent(load_catalog(GOOD), StreamingFake(call("responder", texto=answer)))
    seen: list[dict[str, object]] = []
    assert a.handle("¿qué hago?", seen.append).text == "Puedes usar «echo text» ahora."
    assert not any("_" in str(x["parcial"]) for x in seen)


def test_the_data_is_shown_before_the_model_writes() -> None:
    tool = load_catalog(GOOD).get("echo_text")
    assert tool is not None
    outcome = Outcome(result={"texto": "ab"}, brief="El texto es «ab».")
    model = StreamingFake(call("echo_text", texto="ab"), call("responder", texto="Vale"))
    a = Agent(Catalog((replace(tool, apply=lambda *_: outcome),)), model)
    seen: list[dict[str, object]] = []
    a.handle("repite", seen.append)
    assert [next(iter(x)) for x in seen[:3]] == ["consultando", "consultado", "parcial"]
    assert seen[1] == {"consultado": "El texto es «ab»."}
    assert model.calls[1][-1]["content"] == "Resultado de echo_text: El texto es «ab»."


def test_a_text_cut_by_the_limit_is_shown_as_it_is() -> None:
    a, model = agent('{"responder": "Había una vez un pingüino que', call("responder", texto="V"))
    reply = a.handle("cuéntame un cuento")
    assert reply.text == "Había una vez un pingüino…" and reply.error is None
    assert len(model.calls) == 1  # no se le pregunta otra vez
    a.handle("sigue", follow=True)
    assert len(model.calls[-1]) == 2  # lo que quedó a medias no cuenta como conversación
    assert tidy_cut("¿Qué le dice? " + "¡" * 500) == "¿Qué le dice?…"


def test_progress_works_with_a_model_that_cannot_stream() -> None:
    a, _ = agent(call("responder", texto="Hola"))
    seen: list[dict[str, object]] = []
    assert a.handle("hola", seen.append).text == "Hola" and seen == []


def test_conversation_keeps_what_was_consulted() -> None:
    """Sin la consulta delante, el modelo se inventaba los datos de la pregunta siguiente."""
    read, said = call("echo_text", texto="ab", veces=2), call("responder", texto="Sale abab.")
    a, model = agent(read, said, call("responder", texto="Cuatro letras."))
    a.handle("repite ab")
    a.handle("¿cuántas letras son?", follow=True)
    last = model.calls[-1]
    assert [m["role"] for m in last] == ["system", *["user", "assistant"] * 2, "user"]
    assert [m["content"] for m in last[1:]] == [
        "repite ab",
        read,
        # Que consultó, pero no los datos: para el modelo ya son viejos.
        "Resultado de echo_text: (ya contado; para saber cómo está ahora, vuelve a consultarlo)",
        said,
        "¿cuántas letras son?",
    ]


def test_long_conversations_keep_only_the_last_question() -> None:
    long = "x" * (MAX_CONVERSATION // 2 - 100)
    a, model = agent(*[call("responder", texto=long)] * 3, call("responder", texto="Vale"))
    a.handle("uno")
    a.handle("dos", follow=True)
    a.handle("tres", follow=True)
    assert [m["content"] for m in model.calls[-1][1:]][::2] == ["uno", "dos", "tres"]
    a.handle("cuatro", follow=True)
    assert [m["content"] for m in model.calls[-1][1:]][::2] == ["tres", "cuatro"]
    # Una respuesta larguísima no cabe: la siguiente empieza de cero en vez de fallar.
    a, model = agent(call("responder", texto="x" * MAX_CONVERSATION), call("responder", texto="V"))
    a.handle("uno")
    a.handle("dos", follow=True)
    assert [m["content"] for m in model.calls[-1][1:]] == ["dos"]


def test_if_it_does_not_fit_the_conversation_is_dropped() -> None:
    class Small(FakeModel):
        def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
            if len(messages) > 2 or len(messages[-1]["content"]) > 50:
                raise ContextFullError("no cabe")
            return super().chat(messages, schema)

    a = Agent(load_catalog(GOOD), Small(*[call("responder", texto="Vale")] * 2))
    assert a.handle("uno").error is None
    assert a.handle("dos", follow=True).text == "Vale"
    reply = a.handle("x" * 51)
    assert reply.error == "no cabe" and "más corta" in reply.text


def test_conversation_only_goes_on_when_asked() -> None:
    a, model = agent(*[call("responder", texto="Vale")] * 4)
    a.handle("uno")
    a.handle("dos", follow=True)
    assert [m["content"] for m in model.calls[-1][1:]][::2] == ["uno", "dos"]
    a.handle("tres")  # una ventana recién abierta, o la terminal: sin contexto viejo
    assert [m["content"] for m in model.calls[-1][1:]] == ["tres"]
    a.handle("cuatro", follow=True)
    assert [m["content"] for m in model.calls[-1][1:]][::2] == ["tres", "cuatro"]


def test_failed_questions_are_not_part_of_the_conversation() -> None:
    a, model = agent(*["no es JSON"] * (MAX_INVALID + 1), call("responder", texto="Hola"))
    assert a.handle("algo raro").error is not None
    a.handle("hola", follow=True)
    assert [m["content"] for m in model.calls[-1][1:]] == ["hola"]


def test_daemon_understands_the_new_messages() -> None:
    model = StreamingFake(*[call("responder", texto="Hola")] * 3)
    live = b'{"peticion": "hola", "en_directo": true, "seguir": true}'
    a = Agent(load_catalog(GOOD), model)
    seen: list[dict[str, object]] = []
    # Sin «en_directo» no llega nada antes de la respuesta (soia_core preguntar, la voz).
    assert answer(a, b'{"peticion": "hola"}', seen.append)["respuesta"] == "Hola" and not seen
    assert answer(a, live, seen.append)["error"] is None
    assert seen[-1] == {"parcial": "Hola"}
    assert len(model.calls[-1]) == 4
    answer(a, b'{"peticion": "hola"}')
    assert len(model.calls[-1]) == 2
    assert answer(a, b'{"preparar": true}')["error"] is None
    for bad in (
        b'{"preparar": false}',
        b'{"peticion": "hola", "seguir": 1}',
        b'{"historial": true, "en_directo": true}',
        b'{"en_directo": true}',
        b'{"peticion": "hola", "otra": true}',
    ):
        assert answer(a, bad)["error"] == "formato no válido"


class FakeClient(LlamaClient):
    def __init__(self, link: Path, works: bool = True) -> None:
        super().__init__(model_link=link)
        self.prompt_prefix = "instrucciones"
        self.works = works
        self.prepared = 0

    def cache_name(self, prefix: str) -> str | None:
        return f"prompt-{prefix}.bin" if self.model_link.exists() else None

    def prepare(self) -> bool:
        self.prepared += 1
        return self.works


def test_warm_up_processes_a_new_prompt_only_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    read: list[Path] = []
    monkeypatch.setattr("soia_core.daemon.read_ahead", lambda model: read.append(model))
    model = tmp_path / "actual.gguf"
    marker = tmp_path / "estado" / "prompt-preparado"
    model.write_bytes(b"x")
    client = FakeClient(model, works=False)
    warm_up(client, marker, delay=0)
    assert client.prepared == 1 and not marker.exists()  # falló: se intentará otro día
    client.works = True
    warm_up(client, marker, delay=0)
    warm_up(client, marker, delay=0)
    assert client.prepared == 2 and read == [model]  # ya hecho: solo se lee el archivo
    client.prompt_prefix = "instrucciones nuevas"
    warm_up(client, marker, delay=0)
    assert client.prepared == 3


def test_warm_up_waits_for_the_model_of_a_new_computer(tmp_path: Path) -> None:
    model = tmp_path / "actual.gguf"
    marker = tmp_path / "prompt-preparado"
    client = FakeClient(model)
    waiting = threading.Thread(target=warm_up, args=(client, marker, 0, 0.02), daemon=True)
    waiting.start()
    waiting.join(0.1)
    assert waiting.is_alive() and client.prepared == 0  # aún se está descargando
    model.write_bytes(b"x")
    waiting.join(10)
    assert client.prepared == 1 and marker.exists()


def test_read_ahead_only_with_memory_to_spare(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[tuple[int, int]] = []
    monkeypatch.setattr(os, "POSIX_FADV_WILLNEED", 3, raising=False)
    monkeypatch.setattr(
        os, "posix_fadvise", lambda _f, start, size, _a: asked.append((start, size)), raising=False
    )
    model = tmp_path / "modelo.gguf"
    model.write_bytes(b"x" * 4096)
    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemTotal: 100 kB\nMemAvailable: 5 kB\n", encoding="utf-8")
    assert read_ahead(model, meminfo, pause=0) == 0 and not asked
    meminfo.write_text("MemTotal: 100 kB\nMemAvailable: 6 kB\n", encoding="utf-8")
    assert read_ahead(model, meminfo, pause=0) == 4096 and asked[0][0] == 0


@unix_only
def test_closing_the_window_cancels_the_question(tmp_path: Path) -> None:
    """Al cerrar la conexión («Cancelar»), el agente avisa al motor para que pare."""
    started, cancelled = threading.Event(), threading.Event()

    class Slow(FakeModel):
        def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
            started.set()
            if not cancelled.wait(10):
                return call("responder", texto="tarde")
            raise LlmError("cancelado.")

    class Watched(Agent):
        def cancel(self) -> None:
            cancelled.set()

    sock = tmp_path / "soia" / "agente.sock"
    a = Watched(load_catalog(GOOD), Slow())
    threading.Thread(target=serve, args=(a, sock), daemon=True).start()
    wait_listening(sock)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.connect(str(sock))
        s.sendall(b'{"peticion": "hola", "en_directo": true}\n')
        assert started.wait(5) and not cancelled.is_set()
    assert cancelled.wait(5)
    assert a._talk.turns == []


def test_the_whole_catalog_fits_in_the_model() -> None:
    """Las instrucciones con todas las herramientas dejan sitio para lo recordado, la respuesta y
    una pregunta con lo que se consulte para contestarla. Si falla al añadir una herramienta, hay
    que acortar descripciones o repensar el catálogo: si no, lo descubriría la persona."""
    found = re.search(r"--ctx-size (\d+)", ENGINE.read_text("utf-8"))
    assert found is not None
    chars_per_token = 3.4  # medido con Qwen3: 13 708 caracteres son 4010
    left = int(found[1]) - MAX_REPLY_TOKENS - 500 - MAX_PROMPT / chars_per_token
    for level in ("basico", "medio", None):
        prompt = system_prompt(load_catalog(REPO_TOOLS).for_level(level))
        assert len(prompt) / chars_per_token < left, level
