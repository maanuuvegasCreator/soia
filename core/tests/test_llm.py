"""Cliente del motor (f5-primera-pregunta, decisión 50): espera a la carga y caché del prompt."""

from __future__ import annotations

import http.server
import json
import os
import socket
import socketserver
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from soia_core.llm import LlamaClient, LlmError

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
            else:
                self._reply(200, {"choices": [{"message": {"content": '{"respuesta": "Hola"}'}}]})


@pytest.fixture
def fake_llama(tmp_path: Path) -> Iterator[_FakeLlama]:
    server = _FakeLlama(str(tmp_path / "llama.sock"), _FakeLlamaHandler)
    server.loading, server.restore_status, server.warm_status = 0, 200, 200
    server.saved, server.calls = set(), []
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
    c = LlamaClient(tmp_path / "no-existe.sock", timeout=1, ready_timeout=1)
    with pytest.raises(LlmError, match="no se puede hablar"):
        c.chat(MESSAGES, SCHEMA)
