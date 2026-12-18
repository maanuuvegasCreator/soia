"""Cliente del motor de IA local (llama.cpp) por **socket Unix**.

Es el único módulo de `core/` que abre sockets, y solo `AF_UNIX` (principio 2): el agente
no puede hablar con la red, solo con `llama-server` en `/run/soia-ia/llama.sock`. Una prueba
comprueba que ningún módulo usa sockets TCP/UDP.

Usa la API compatible con OpenAI de llama-server (`/v1/chat/completions`) con
`response_format` = JSON Schema: llama.cpp lo convierte en una gramática y el modelo solo
puede producir texto que cumpla el esquema (ver catalog.response_schema).
"""

from __future__ import annotations

import http.client
import json
import socket
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

DEFAULT_SOCKET = Path("/run/soia-ia/llama.sock")


class LlmError(Exception):
    """El motor no responde o devuelve algo inesperado."""


class ChatModel(Protocol):
    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str: ...


class _UnixConnection(http.client.HTTPConnection):
    """HTTP sobre un socket Unix (nunca TCP)."""

    def __init__(self, path: Path, timeout: float) -> None:
        super().__init__("localhost", timeout=timeout)
        self._path = path

    def connect(self) -> None:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.connect(str(self._path))
        self.sock = sock


class LlamaClient:
    # La primera pregunta tras un rato sin uso incluye cargar el modelo (carga bajo demanda).
    def __init__(
        self, socket_path: Path = DEFAULT_SOCKET, timeout: float = 300.0, temperature: float = 0.2
    ) -> None:
        self.socket_path = socket_path
        self.timeout = timeout
        self.temperature = temperature  # 0: siempre la respuesta más probable (evaluar)

    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
        body = json.dumps(
            {
                "messages": list(messages),
                "response_format": {"type": "json_schema", "json_schema": {"schema": schema}},
                "temperature": self.temperature,
                "stream": False,
                # Qwen3: sin el modo «pensar». La gramática ya obliga a contestar solo con el
                # JSON; así la plantilla de chat coincide con lo que espera el modelo. Las
                # plantillas que no conocen esta opción la ignoran.
                "chat_template_kwargs": {"enable_thinking": False},
            }
        )
        connection = _UnixConnection(self.socket_path, self.timeout)
        try:
            connection.request(
                "POST", "/v1/chat/completions", body, {"Content-Type": "application/json"}
            )
            response = connection.getresponse()
            payload = response.read()
        except OSError as exc:
            raise LlmError(f"no se puede hablar con el motor de IA ({exc}).") from exc
        finally:
            connection.close()
        if response.status != 200:
            raise LlmError(f"el motor de IA respondió {response.status}.")
        try:
            data = json.loads(payload)
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LlmError("respuesta del motor de IA con un formato inesperado.") from exc
        if not isinstance(content, str):
            raise LlmError("el motor de IA no devolvió texto.")
        return content
