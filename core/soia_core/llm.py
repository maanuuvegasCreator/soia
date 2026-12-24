"""Cliente del motor de IA local (llama.cpp) por **socket Unix**.

Es el único módulo de `core/` que abre sockets, y solo `AF_UNIX` (principio 2): el agente
no puede hablar con la red, solo con `llama-server` en `/run/soia-ia/llama.sock`. Una prueba
comprueba que ningún módulo usa sockets TCP/UDP.

Usa la API compatible con OpenAI de llama-server (`/v1/chat/completions`) con
`response_format` = JSON Schema: llama.cpp lo convierte en una gramática y el modelo solo
puede producir texto que cumpla el esquema (ver catalog.response_schema).

En un equipo lento (f5-primera-pregunta, decisión 50), la primera pregunta tras un rato sin
uso tiene que cargar el modelo y procesar el prompt fijo (instrucciones y herramientas), y
con 2 núcleos eso pasa de 5 minutos. Por eso:

- Se espera a que el motor esté listo (`/health`) con su propio plazo, aparte del de la
  respuesta.
- El prompt fijo (sin nada de la persona: lo que recuerda va después) se guarda procesado
  en el disco del motor (`/slots/0?action=save`) y se recupera al volver a cargarlo, en
  vez de procesarlo de nuevo. Si algo falla, se sigue sin caché.

Para que la espera no se note (decisión 58): `prepare()` deja el modelo cargado y el prompt
fijo procesado antes de la primera pregunta; `chat_stream()` entrega la respuesta según se
escribe, y `cancel()` corta la petición en curso (el motor deja de trabajar en ella).
"""

from __future__ import annotations

import contextlib
import hashlib
import http.client
import json
import os
import socket
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable

DEFAULT_SOCKET = Path("/run/soia-ia/llama.sock")
# El modelo activo (lo pone soia-modelos): su nombre forma parte de la clave de la caché.
DEFAULT_MODEL_LINK = Path("/var/lib/soia/modelos/actual.gguf")
KV_FORMAT = "k-q8_0"  # --cache-type-k de soia-ia-llama.service
# Con la IA apagada («soia-ia apagar») tampoco hay motor, pero no porque falte el modelo.
DISABLED_MARK = Path("/etc/soia/ia-desactivada")
NO_MODEL = (
    "Todavía no puedo contestar: falta descargar el modelo de IA, que no viene con el sistema. "
    "El equipo lo descarga solo unos minutos después de encenderse, si tiene internet y la "
    "conexión no es de uso medido. Vuelve a preguntarme dentro de un rato."
)
READY_TIMEOUT = 900.0  # cargar el modelo (TimeoutStartSec de soia-ia-llama.service)
REPLY_TIMEOUT = 600.0  # procesar el prompt y contestar (con 2 núcleos, unos 5 min)
# El motor se descarga tras 10 min sin uso (soia-ia-proxy): pasado este rato, al volver se
# intenta recuperar el prompt fijo de la caché.
IDLE_RELOAD = 540.0


# Tope de lo que escribe: unas 400 palabras. Sin él, un modelo que se atasca repitiendo algo
# seguiría hasta llenar el contexto (minutos en un equipo sin GPU).
MAX_REPLY_TOKENS = 600


class LlmError(Exception):
    """El motor no responde o devuelve algo inesperado."""


class NoModelError(LlmError):
    """El modelo aún no se ha descargado (equipo recién instalado). No es una avería: el texto
    se le enseña tal cual a la persona."""


class ContextFullError(LlmError):
    """Lo que se le enseña al modelo no cabe en su contexto (`--ctx-size` del servicio)."""


def _status_error(status: int, payload: bytes) -> LlmError:
    if status == 400 and b"exceed_context_size" in payload:
        return ContextFullError("el texto no cabe en el contexto del modelo.")
    return LlmError(f"el motor de IA respondió {status}.")


class ChatModel(Protocol):
    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str: ...


@runtime_checkable
class StreamingModel(Protocol):
    """Un modelo que además entrega lo que lleva escrito (`on_raw`) mientras contesta."""

    def chat_stream(
        self,
        messages: Sequence[dict[str, str]],
        schema: dict[str, object],
        on_raw: Callable[[str], None],
    ) -> str: ...


class _UnixConnection(http.client.HTTPConnection):
    """HTTP sobre un socket Unix (nunca TCP)."""

    def __init__(self, path: Path, timeout: float) -> None:
        super().__init__("localhost", timeout=timeout)
        self._path = path
        self._wire: socket.socket | None = None

    def connect(self) -> None:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.connect(str(self._path))
        self.sock = self._wire = sock

    def abort(self) -> None:
        """Corta la conexión desde otro hilo: quien esté leyendo de ella termina ya."""
        if self._wire is not None:
            with contextlib.suppress(OSError):
                self._wire.shutdown(socket.SHUT_RDWR)


def _delta(data: bytes) -> str:
    """El trozo de texto de un evento de la respuesta (vacío si el evento no trae texto)."""
    try:
        event = json.loads(data)
        if "error" in event:
            raise LlmError("el motor de IA ha fallado mientras contestaba.")
        choices = event["choices"]
        piece = choices[0]["delta"].get("content") if choices else None
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        raise LlmError("respuesta del motor de IA con un formato inesperado.") from exc
    return piece if isinstance(piece, str) else ""


class LlamaClient:
    def __init__(
        self,
        socket_path: Path = DEFAULT_SOCKET,
        timeout: float = REPLY_TIMEOUT,
        temperature: float = 0.2,
        ready_timeout: float = READY_TIMEOUT,
        model_link: Path = DEFAULT_MODEL_LINK,
    ) -> None:
        self.socket_path = socket_path
        self.timeout = timeout
        self.ready_timeout = ready_timeout
        self.temperature = temperature  # 0: siempre la respuesta más probable (evaluar)
        self.model_link = model_link
        # Comienzo fijo del mensaje de sistema (instrucciones y herramientas). Lo pone el
        # agente; nunca lleva datos de la persona.
        self.prompt_prefix: str | None = None
        self._last_use: float | None = None
        self._engine = threading.Lock()  # una petición al motor cada vez
        self._cancelled = threading.Event()
        self._active: _UnixConnection | None = None  # la de la pregunta en curso
        self._not_ready: LlmError | None = None  # por qué falló la última preparación

    def start(self) -> None:
        """Empieza una pregunta (que puede ser varias peticiones): `cancel()` la corta entera."""
        self._cancelled.clear()

    def cancel(self) -> None:
        """Corta la pregunta en curso, si la hay (la persona ha pulsado «Cancelar»)."""
        self._cancelled.set()
        active = self._active
        if active is not None:
            active.abort()

    def _check_cancelled(self) -> None:
        if self._cancelled.is_set():
            raise LlmError("cancelado.")

    def warm(self) -> bool:
        """Si el modelo sigue cargado con el prompt fijo procesado, por lo que se sabe aquí."""
        return self._last_use is not None and time.monotonic() - self._last_use <= IDLE_RELOAD

    def forget_prompt(self) -> None:
        """Otra tarea (ayudar con un texto) ha ocupado la memoria del motor: la próxima pregunta
        tiene que recuperar antes el prompt fijo. Con 2 núcleos, releerlo son minutos."""
        self._last_use = None

    def prepare(self) -> bool:
        """Deja el motor listo para contestar: modelo cargado y prompt fijo procesado. Para
        llamarla al abrir el Asistente, antes de que la persona termine de escribir. Si ya
        lo está, no hace nada; si falla, la pregunta lo intentará y dirá qué pasa."""
        with self._engine:
            self._not_ready = None
            if self.warm():
                return True
            try:
                self._wait_ready()
                if self.prompt_prefix:
                    self._prepare_cache(self.prompt_prefix)
            except LlmError as exc:
                self._not_ready = exc
                return False
            self._last_use = time.monotonic()
            return True

    def prime(self, messages: Sequence[dict[str, str]]) -> None:
        """Lee ya la conversación hasta aquí, para que la pregunta siguiente empiece antes.
        Se hace mientras la persona lee la respuesta. Solo es una ayuda: no falla nunca."""
        if not self._engine.acquire(blocking=False):
            return  # ya hay otra pregunta: la leerá ella
        try:
            self._read_only(messages)
        except LlmError:
            return
        finally:
            self._engine.release()

    def _read_only(self, messages: Sequence[dict[str, str]]) -> int:
        """Procesa unos mensajes sin pedir respuesta: quedan en la memoria del motor."""
        status, _ = self._post(
            "/v1/chat/completions",
            {
                "messages": list(messages),
                "max_tokens": 1,
                "temperature": 0.0,
                "chat_template_kwargs": {"enable_thinking": False},
            },
            self.timeout,
        )
        return status

    @contextlib.contextmanager
    def _turn(self) -> Iterator[None]:
        """Reserva el motor, ya listo, para una petición. Se puede cancelar mientras espera:
        la preparación va en otro hilo y no se tira (le servirá a la pregunta siguiente)."""
        if not self.warm():
            preparing = threading.Thread(target=self.prepare, name="preparar", daemon=True)
            preparing.start()
            while preparing.is_alive():
                preparing.join(0.2)
                self._check_cancelled()
        while not self._engine.acquire(timeout=0.2):
            self._check_cancelled()
        try:
            self._check_cancelled()
            if self._not_ready is not None:
                raise self._not_ready
            yield
            self._last_use = time.monotonic()
        except LlmError:
            self._check_cancelled()  # si se cortó por cancelar, se dice eso y no el corte
            self._last_use = None  # la próxima vez se comprueba otra vez que esté listo
            raise
        finally:
            self._active = None
            self._engine.release()

    def _body(
        self, messages: Sequence[dict[str, str]], schema: dict[str, object], stream: bool
    ) -> dict[str, object]:
        return {
            "messages": list(messages),
            "response_format": {"type": "json_schema", "json_schema": {"schema": schema}},
            "temperature": self.temperature,
            "max_tokens": MAX_REPLY_TOKENS,
            "stream": stream,
            # Qwen3: sin el modo «pensar». La gramática ya obliga a contestar solo con el
            # JSON; así la plantilla de chat coincide con lo que espera el modelo. Las
            # plantillas que no conocen esta opción la ignoran.
            "chat_template_kwargs": {"enable_thinking": False},
        }

    def chat_stream(
        self,
        messages: Sequence[dict[str, str]],
        schema: dict[str, object],
        on_raw: Callable[[str], None],
    ) -> str:
        """Como `chat`, pero llama a `on_raw` con todo lo escrito cada vez que llega algo."""
        with self._turn():
            connection = self._active = _UnixConnection(self.socket_path, self.timeout)
            raw, finished = "", False
            try:
                connection.request(
                    "POST",
                    "/v1/chat/completions",
                    json.dumps(self._body(messages, schema, stream=True)),
                    {"Content-Type": "application/json"},
                )
                self._check_cancelled()  # pudo cancelar justo antes de conectar
                response = connection.getresponse()
                if response.status != 200:
                    raise _status_error(response.status, response.read())
                for line in response:  # eventos SSE: «data: {…}» y, al final, «data: [DONE]»
                    data = line.strip().removeprefix(b"data:").strip()
                    if not line.startswith(b"data:"):
                        continue
                    if data == b"[DONE]":
                        finished = True
                        break
                    piece = _delta(data)
                    if piece:
                        raw += piece
                        on_raw(raw)
            except (OSError, http.client.HTTPException) as exc:
                raise self._unreachable(exc) from exc
            finally:
                connection.close()
            if not finished:
                raise LlmError("el motor de IA ha cortado la respuesta.")
            return raw

    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
        with self._turn():
            status, payload = self._post(
                "/v1/chat/completions", self._body(messages, schema, stream=False), self.timeout
            )
        if status != 200:
            raise _status_error(status, payload)
        try:
            data = json.loads(payload)
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LlmError("respuesta del motor de IA con un formato inesperado.") from exc
        if not isinstance(content, str):
            raise LlmError("el motor de IA no devolvió texto.")
        return content

    def _unreachable(self, exc: Exception) -> LlmError:
        """Por qué no contesta el motor. Sin modelo, su socket ni siquiera se crea."""
        if (
            isinstance(exc, FileNotFoundError)
            and not self.model_link.exists()
            and not DISABLED_MARK.exists()
        ):
            return NoModelError(NO_MODEL)
        return LlmError(f"no se puede hablar con el motor de IA ({exc}).")

    def _request(
        self, method: str, path: str, body: str | None, timeout: float
    ) -> tuple[int, bytes]:
        connection = _UnixConnection(self.socket_path, timeout)
        try:
            headers = {"Content-Type": "application/json"} if body is not None else {}
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            return response.status, response.read()
        except OSError as exc:
            raise self._unreachable(exc) from exc
        finally:
            connection.close()

    def _post(self, path: str, body: dict[str, object], timeout: float) -> tuple[int, bytes]:
        return self._request("POST", path, json.dumps(body), timeout)

    def _wait_ready(self) -> None:
        """Espera a que el motor haya cargado el modelo (la primera conexión lo arranca)."""
        deadline = time.monotonic() + self.ready_timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise LlmError("el motor de IA no ha terminado de cargar el modelo a tiempo.")
            status, _ = self._request("GET", "/health", None, remaining)
            if status in (200, 404, 501):  # listo, o un motor sin /health: se sigue
                return
            if status != 503:  # 503: todavía cargando
                raise LlmError(f"el motor de IA respondió {status}.")
            time.sleep(min(1.0, max(0.0, deadline - time.monotonic())))

    def cache_name(self, prefix: str) -> str | None:
        """Archivo de la caché: depende del modelo activo y del prompt fijo."""
        try:
            model = os.readlink(self.model_link)
        except OSError:
            return None  # sin saber qué modelo es, no se arriesga a usar una caché ajena
        # Una caché escrita con otro formato de memoria no se puede leer (ver el servicio).
        digest = hashlib.sha256(f"{model}\n{KV_FORMAT}\n{prefix}".encode()).hexdigest()
        return f"prompt-{digest[:32]}.bin"

    def _prepare_cache(self, prefix: str) -> None:
        """Deja el prompt fijo ya procesado en el motor: de la caché o procesándolo y
        guardándolo. Es solo una ayuda: si falla, la pregunta sigue igual."""
        name = self.cache_name(prefix)
        if name is None:
            return
        try:
            status, _ = self._post("/slots/0?action=restore", {"filename": name}, self.timeout)
            if status == 200:
                return
            if self._read_only([{"role": "system", "content": prefix}]) == 200:
                self._post("/slots/0?action=save", {"filename": name}, self.timeout)
        except LlmError:
            return


# --- Búsqueda semántica (f6-busqueda-semantica) ---------------------------------------------

DEFAULT_EMBEDDING_SOCKET = Path("/run/soia-ia/busqueda.sock")
EMBEDDING_TIMEOUT = 300.0  # un lote de trozos en un equipo lento


class EmbeddingClient:
    """Vectores de texto del motor de búsqueda (`llama-server --embeddings`, sin red).

    Solo recibe texto: el servicio no ve los archivos de nadie (lo lee el agente, que es de
    la persona). El motor se carga con la primera petición y se para solo tras un rato.
    """

    def __init__(
        self,
        socket_path: Path = DEFAULT_EMBEDDING_SOCKET,
        timeout: float = EMBEDDING_TIMEOUT,
        ready_timeout: float = READY_TIMEOUT,
    ) -> None:
        self._client = LlamaClient(socket_path, timeout=timeout, ready_timeout=ready_timeout)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        client = self._client
        client._wait_ready()
        status, payload = client._post("/v1/embeddings", {"input": list(texts)}, client.timeout)
        if status != 200:
            raise LlmError(f"el motor de búsqueda respondió {status}.")
        try:
            data = sorted(json.loads(payload)["data"], key=lambda item: item["index"])
            vectors = [[float(x) for x in item["embedding"]] for item in data]
        except (ValueError, KeyError, TypeError) as exc:
            raise LlmError("respuesta del motor de búsqueda con un formato inesperado.") from exc
        if len(vectors) != len(texts) or any(not v for v in vectors):
            raise LlmError("el motor de búsqueda no devolvió un vector por texto.")
        return vectors
