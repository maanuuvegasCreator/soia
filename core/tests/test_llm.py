"""Cliente del motor (f5-primera-pregunta, decisión 50): espera a la carga y caché del prompt."""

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
from collections.abc import Iterator
from pathlib import Path

import pytest

from soia_core import llm
from soia_core.llm import NO_MODEL, ContextFullError, LlamaClient, LlmError, NoModelError

unix_only = pytest.mark.skipif(not hasattr(socket, "AF_UNIX") or os.name == "nt", reason="AF_UNIX")
SCHEMA: dict[str, object] = {"type": "object"}
PREFIX = "Eres el asistente de S.O.I.A. Herramientas: …"
MESSAGES = [
    {"role": "system", "content": PREFIX + "\nLo que recuerdo: …"},
    {"role": "user", "content": "hola"},
]

if sys.platform != "win32":

    class _FakeLlama(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True
        loading: int  # respuestas 503 de /health que quedan
        restore_status: int
        warm_status: int
        saved: set[str]
        calls: list[tuple[str, dict[str, object] | None]]
        pieces: list[bytes]  # eventos de una respuesta en directo
        pause: threading.Event  # tras el primer evento, espera a que se active

    class _FakeLlamaHandler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def address_string(self) -> str:
            return "unix"

        def log_message(self, format: str, *args: object) -> None:
            return None

        def _reply(self, status: int, data: object) -> None:
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            server = self.server
            assert isinstance(server, _FakeLlama) and self.path == "/health"
            server.calls.append(("GET /health", None))
            if server.loading > 0:
                server.loading -= 1
                self._reply(503, {"error": {"message": "Loading model"}})
            else:
                self._reply(200, {"status": "ok"})

        def do_POST(self) -> None:
            server = self.server
            assert isinstance(server, _FakeLlama)
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            server.calls.append((f"POST {self.path}", body))
            if self.path == "/slots/0?action=restore":
                ok = server.restore_status == 200 and body["filename"] in server.saved
                self._reply(200 if ok else 404, {})
            elif self.path == "/slots/0?action=save":
                server.saved.add(body["filename"])
                self._reply(200, {})
            elif body.get("max_tokens") == 1:  # precalentar el prompt fijo
                self._reply(server.warm_status, {"choices": [{"message": {"content": "."}}]})
            elif body["messages"][-1]["content"] == "larguísimo":
                self._reply(400, {"error": {"type": "exceed_context_size_error", "code": 400}})
            elif body.get("stream"):
                self._stream(server)
            else:
                self._reply(200, {"choices": [{"message": {"content": '{"respuesta": "Hola"}'}}]})

        def _stream(self, server: _FakeLlama) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Connection", "close")
            self.end_headers()
            for piece in server.pieces:
                try:
                    self.wfile.write(piece + b"\n\n")
                except OSError:
                    server.calls.append(("cortado", None))
                    return
                server.pause.wait(10)
            self.close_connection = True


@pytest.fixture
def fake_llama(tmp_path: Path) -> Iterator[_FakeLlama]:
    server = _FakeLlama(str(tmp_path / "llama.sock"), _FakeLlamaHandler)
    server.loading, server.restore_status, server.warm_status = 0, 200, 200
    server.saved, server.calls = set(), []
    server.pieces, server.pause = [], threading.Event()
    server.pause.set()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


def client(
    server: _FakeLlama, tmp_path: Path, model: str | None = "Qwen3-4B-Q4_K_M.gguf"
) -> LlamaClient:
    link = tmp_path / "actual.gguf"
    if model is not None:
        link.symlink_to(model)
    c = LlamaClient(Path(str(server.server_address)), timeout=5, ready_timeout=5, model_link=link)
    c.prompt_prefix = PREFIX
    return c


def paths(server: _FakeLlama) -> list[str]:
    return [p for p, _ in server.calls if p != "GET /health"]


@unix_only
def test_waits_while_model_loads(
    fake_llama: _FakeLlama, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(time, "sleep", lambda _s: None)
    fake_llama.loading = 3
    assert client(fake_llama, tmp_path).chat(MESSAGES, SCHEMA) == '{"respuesta": "Hola"}'
    assert [p for p, _ in fake_llama.calls].count("GET /health") == 4


@unix_only
def test_gives_up_if_model_never_loads(fake_llama: _FakeLlama, tmp_path: Path) -> None:
    fake_llama.loading = 10**6
    c = client(fake_llama, tmp_path)
    c.ready_timeout = 0.3
    with pytest.raises(LlmError, match="cargar el modelo"):
        c.chat(MESSAGES, SCHEMA)
    assert "POST /v1/chat/completions" not in paths(fake_llama)


@unix_only
def test_first_question_fills_and_saves_cache_then_reuses_it(
    fake_llama: _FakeLlama, tmp_path: Path
) -> None:
    c = client(fake_llama, tmp_path)
    c.chat(MESSAGES, SCHEMA)
    assert paths(fake_llama) == [
        "POST /slots/0?action=restore",  # no hay caché
        "POST /v1/chat/completions",  # procesa solo el prompt fijo…
        "POST /slots/0?action=save",  # …y lo guarda
        "POST /v1/chat/completions",  # la pregunta de verdad
    ]
    warm = fake_llama.calls[2][1]
    assert warm is not None and warm["messages"] == [{"role": "system", "content": PREFIX}]
    name = c.cache_name(PREFIX)
    assert name is not None and fake_llama.saved == {name}

    # Seguida: el motor sigue cargado, no se toca la caché.
    fake_llama.calls.clear()
    c.chat(MESSAGES, SCHEMA)
    assert paths(fake_llama) == ["POST /v1/chat/completions"]

    # Tras un rato sin uso (el motor se ha descargado): se recupera de la caché.
    fake_llama.calls.clear()
    c._last_use = -1e9
    c.chat(MESSAGES, SCHEMA)
    assert paths(fake_llama) == ["POST /slots/0?action=restore", "POST /v1/chat/completions"]


@unix_only
def test_after_helping_with_a_text_the_prompt_is_recovered(
    fake_llama: _FakeLlama, tmp_path: Path
) -> None:
    """Un texto ocupa la memoria del motor: el prompt fijo vuelve de la caché, no se relee."""
    c = client(fake_llama, tmp_path)
    c.chat(MESSAGES, SCHEMA)
    fake_llama.calls.clear()
    c.forget_prompt()
    assert c.prepare() and c.warm()
    assert paths(fake_llama) == ["POST /slots/0?action=restore"]


@unix_only
def test_cache_key_depends_on_model_and_prompt(fake_llama: _FakeLlama, tmp_path: Path) -> None:
    c = client(fake_llama, tmp_path)
    other = tmp_path / "otro"
    other.mkdir()
    (other / "actual.gguf").symlink_to("Qwen3-1.7B-Q8_0.gguf")
    d = LlamaClient(Path(str(fake_llama.server_address)), model_link=other / "actual.gguf")
    assert c.cache_name(PREFIX) != d.cache_name(PREFIX)
    assert c.cache_name(PREFIX) != c.cache_name(PREFIX + " ")
    name = c.cache_name(PREFIX)
    assert name is not None and name.startswith("prompt-") and name.endswith(".bin")


def test_cache_key_knows_the_memory_format_of_the_engine() -> None:
    """Si cambia el formato en el servicio, una caché guardada con el de antes no se puede leer."""
    unit = Path(__file__).parents[2] / "image/system_files/usr/lib/systemd/system"
    text = (unit / "soia-ia-llama.service").read_text(encoding="utf-8")
    kinds = re.findall(r"^ +--cache-type-([kv]) (\w+)", text, re.MULTILINE)
    assert "-".join(f"{part}-{kind}" for part, kind in kinds) == llm.KV_FORMAT


@unix_only
def test_without_known_model_there_is_no_cache(fake_llama: _FakeLlama, tmp_path: Path) -> None:
    c = client(fake_llama, tmp_path, model=None)
    assert c.chat(MESSAGES, SCHEMA) == '{"respuesta": "Hola"}'
    assert paths(fake_llama) == ["POST /v1/chat/completions"]


@unix_only
def test_cache_failures_do_not_break_the_question(fake_llama: _FakeLlama, tmp_path: Path) -> None:
    fake_llama.restore_status, fake_llama.warm_status = 500, 500
    assert client(fake_llama, tmp_path).chat(MESSAGES, SCHEMA) == '{"respuesta": "Hola"}'
    assert fake_llama.saved == set()  # si no se pudo procesar, no se guarda nada


@unix_only
def test_engine_down_is_an_error(tmp_path: Path) -> None:
    model = tmp_path / "actual.gguf"
    model.touch()
    c = LlamaClient(tmp_path / "no-existe.sock", timeout=1, ready_timeout=1, model_link=model)
    with pytest.raises(LlmError, match="no se puede hablar"):
        c.chat(MESSAGES, SCHEMA)


@unix_only
def test_just_installed_says_the_model_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sin modelo no hay socket: se explica, en vez de enseñar un error del sistema."""
    off = tmp_path / "ia-desactivada"
    monkeypatch.setattr(llm, "DISABLED_MARK", off)
    missing = tmp_path / "actual.gguf"
    c = LlamaClient(tmp_path / "no-existe.sock", timeout=1, ready_timeout=1, model_link=missing)
    with pytest.raises(NoModelError) as said:
        c.chat(MESSAGES, SCHEMA)
    assert str(said.value) == NO_MODEL and "Errno" not in NO_MODEL
    with pytest.raises(NoModelError):  # también al contestar en directo
        c.chat_stream(MESSAGES, SCHEMA, lambda _: None)
    off.touch()  # apagada: no se promete una descarga que no va a llegar
    with pytest.raises(LlmError, match="no se puede hablar"):
        c.chat(MESSAGES, SCHEMA)


# --- Respuesta en directo, preparar y cancelar (decisión 58) ----------------------------------


def event(text: str) -> bytes:
    data = {"choices": [{"delta": {"content": text}}]}
    return b"data: " + json.dumps(data, ensure_ascii=False).encode()


ROLE = b'data: {"choices": [{"delta": {"role": "assistant", "content": null}}]}'
DONE = b"data: [DONE]"


@unix_only
def test_stream_delivers_what_is_written_so_far(fake_llama: _FakeLlama, tmp_path: Path) -> None:
    fake_llama.pieces = [ROLE, event('{"responder"'), b": comentario", event(': "¡Hola!"}'), DONE]
    seen: list[str] = []
    raw = client(fake_llama, tmp_path).chat_stream(MESSAGES, SCHEMA, seen.append)
    assert raw == '{"responder": "¡Hola!"}' and seen == ['{"responder"', raw]
    body = fake_llama.calls[-1][1]
    assert body is not None and body["stream"] is True and "response_format" in body


@unix_only
@pytest.mark.parametrize(
    ("pieces", "message"),
    [
        ([event("{"), b'data: {"error": {"message": "x"}}'], "ha fallado"),
        ([event("{")], "ha cortado"),  # sin [DONE]: a medias no vale
        ([b"data: esto no es JSON"], "formato inesperado"),
    ],
)
def test_broken_stream_is_an_error(
    fake_llama: _FakeLlama, tmp_path: Path, pieces: list[bytes], message: str
) -> None:
    fake_llama.pieces = pieces
    c = client(fake_llama, tmp_path)
    with pytest.raises(LlmError, match=message):
        c.chat_stream(MESSAGES, SCHEMA, lambda _raw: None)
    assert not c.warm()  # la próxima vez se comprueba que el motor esté bien


@unix_only
def test_cancel_stops_the_engine_and_the_next_question_works(
    fake_llama: _FakeLlama, tmp_path: Path
) -> None:
    fake_llama.pieces = [event("{"), *[event("x")] * 200, DONE]
    fake_llama.pause.clear()
    c = client(fake_llama, tmp_path)
    writing = threading.Event()
    failed: list[str] = []

    def question() -> None:
        try:
            c.chat_stream(MESSAGES, SCHEMA, lambda _raw: writing.set())
        except LlmError as exc:
            failed.append(str(exc))

    c.start()
    thread = threading.Thread(target=question)
    thread.start()
    assert writing.wait(5)
    c.cancel()
    thread.join(5)
    assert not thread.is_alive() and failed == ["cancelado."]
    with pytest.raises(LlmError, match="cancelado"):  # la misma pregunta no sigue por otro lado
        c.chat(MESSAGES, SCHEMA)
    assert c.warm()
    fake_llama.pause.set()
    c.start()  # otra pregunta
    assert c.chat(MESSAGES, SCHEMA) == '{"respuesta": "Hola"}'
    assert ("cortado", None) in fake_llama.calls


@unix_only
def test_cancel_while_the_model_loads_keeps_loading(fake_llama: _FakeLlama, tmp_path: Path) -> None:
    """Cancelar mientras carga responde ya, pero la carga no se tira: servirá para la próxima."""
    fake_llama.loading = 1  # `_wait_ready` espera 1 s entre intentos
    c = client(fake_llama, tmp_path)
    c.start()
    threading.Timer(0.3, c.cancel).start()
    begin = time.monotonic()
    with pytest.raises(LlmError, match="cancelado"):
        c.chat(MESSAGES, SCHEMA)
    assert time.monotonic() - begin < 0.9
    for _ in range(100):
        if c.warm():
            break
        time.sleep(0.05)
    assert c.warm()
    fake_llama.calls.clear()
    c.start()
    c.chat(MESSAGES, SCHEMA)
    assert [p for p, _ in fake_llama.calls] == ["POST /v1/chat/completions"]


@unix_only
def test_prepare_leaves_only_the_question(fake_llama: _FakeLlama, tmp_path: Path) -> None:
    c = client(fake_llama, tmp_path)
    assert not c.warm() and c.prepare() and c.warm()
    fake_llama.calls.clear()
    assert c.prepare()  # ya está: no se repite
    c.chat(MESSAGES, SCHEMA)
    assert [p for p, _ in fake_llama.calls] == ["POST /v1/chat/completions"]


@unix_only
def test_prime_reads_the_conversation_without_answering(
    fake_llama: _FakeLlama, tmp_path: Path
) -> None:
    c = client(fake_llama, tmp_path)
    c.prepare()
    fake_llama.calls.clear()
    c.prime(MESSAGES)
    body = fake_llama.calls[-1][1]
    assert body is not None and body["max_tokens"] == 1 and body["messages"] == MESSAGES
    fake_llama.shutdown()
    fake_llama.server_close()
    c.prime(MESSAGES)  # con el motor caído, no pasa nada


def test_prepare_with_the_engine_down_does_not_raise(tmp_path: Path) -> None:
    if not hasattr(socket, "AF_UNIX") or os.name == "nt":
        pytest.skip("AF_UNIX")
    assert LlamaClient(tmp_path / "no.sock", timeout=1, ready_timeout=1).prepare() is False


@unix_only
def test_a_text_that_does_not_fit_has_its_own_error(fake_llama: _FakeLlama, tmp_path: Path) -> None:
    c = client(fake_llama, tmp_path)
    messages = [MESSAGES[0], {"role": "user", "content": "larguísimo"}]
    with pytest.raises(ContextFullError):
        c.chat(messages, SCHEMA)
    with pytest.raises(ContextFullError):
        c.chat_stream(messages, SCHEMA, lambda _raw: None)
