"""El daemon del agente: escucha a la interfaz en un socket Unix de la sesión del usuario.

Protocolo (una línea JSON por petición y por respuesta, UTF-8):

    → {"peticion": "¿Por qué va lento?"}
    ← {"respuesta": "...", "acciones": [...], "pendiente": {...} | null, "error": null}

Acciones que cambian algo (fase 4; solo las envía la interfaz, cuando el usuario pulsa):

    → {"confirmar": "<id de pendiente>"}   ← ... "hecho": {entrada del historial}
    → {"cancelar": "<id de pendiente>"}
    → {"deshacer": "<id del historial>"}   ← ... "deshecho": {entrada del historial}
    → {"historial": true}                  ← ... "historial": [entradas, la última primero]
    → {"borrar_historial": true}

Memoria de preferencias (lo que el asistente recuerda de la persona; visible y borrable):

    → {"memoria": true}                    ← ... "memoria": [{id, texto, fecha}]
    → {"olvidar": "<id>"}
    → {"borrar_memoria": true}

Automatizaciones (rutinas locales con herramientas del catálogo; fase 6):

    → {"automatizaciones": true}           ← ... "automatizaciones": [{...}]
    → {"activar_automatizacion": "<id>"}   ← ... "automatizacion": {...}
    → {"pausar_automatizacion": "<id>"}    ← ... "automatizacion": {...}
    → {"ejecutar_automatizacion": "<id>"}  ← ... "hecho": {...}
    → {"borrar_automatizacion": "<id>"}
    → {"borrar_automatizaciones": true}

El socket está en `$XDG_RUNTIME_DIR/soia/agente.sock` (carpeta 0700: solo el usuario). El
servicio (`soia-agente.service`, de usuario) va sin red: solo AF_UNIX.
"""

from __future__ import annotations

import contextlib
import json
import os
import socket
import socketserver
import sys
import threading
from dataclasses import asdict
from pathlib import Path

from .agent import Agent, Reply
from .automations import AutomationStoreError
from .executor import ExecutorError
from .history import HistoryError
from .memory import MemoryStoreError

MAX_REQUEST = 16_000  # bytes por petición
SCHEDULER_INTERVAL = 30.0  # segundos entre comprobaciones de rutinas programadas


def default_socket() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(runtime) / "soia" / "agente.sock"


def _reply(text: str, error: str | None = None, **extra: object) -> dict[str, object]:
    data = Reply(text, error=error).to_dict()
    data.update(extra)
    return data


def _text_field(data: dict[str, object], key: str) -> str:
    value = data[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError
    return value.strip()


def answer(agent: Agent, line: bytes) -> dict[str, object]:
    """Atiende una línea del protocolo. Nunca lanza: siempre devuelve una respuesta."""
    if len(line) > MAX_REQUEST:
        return _reply("La petición es demasiado larga.", "peticion demasiado larga")
    try:
        data = json.loads(line)
        if not isinstance(data, dict) or len(data) != 1:
            raise ValueError
        key = next(iter(data))
        executor = agent.executor
        if key == "peticion":
            return agent.handle(_text_field(data, key)).to_dict()
        if key == "confirmar":
            done = executor.confirm(_text_field(data, key))
            return _reply(f"Hecho: {done['resumen']}", hecho=done)
        if key == "cancelar":
            executor.cancel(_text_field(data, key))
            return _reply("De acuerdo, no cambio nada.")
        if key == "deshacer":
            undone = executor.undo(_text_field(data, key))
            return _reply(f"Deshecho: {undone['resumen']}", deshecho=undone)
        if key == "historial" and data[key] is True:
            entries = [e.public() for e in executor.history.entries()]
            return _reply("", historial=entries)
        if key == "borrar_historial" and data[key] is True:
            executor.history.clear()
            return _reply("He borrado el historial de acciones.")
        if key == "memoria" and data[key] is True:
            return _reply("", memoria=[asdict(i) for i in agent.memory.items()])
        if key == "olvidar":
            if not agent.memory.remove(_text_field(data, key)):
                return _reply("Eso ya no estaba en la memoria.", "no existe")
            return _reply("Olvidado.")
        if key == "borrar_memoria" and data[key] is True:
            agent.memory.clear()
            return _reply("He olvidado todo lo que recordaba de ti.")
        if key == "automatizaciones" and data[key] is True:
            return _reply("", automatizaciones=[a.public() for a in agent.automations.items()])
        if key == "activar_automatizacion":
            item = agent.automations.set_active(_text_field(data, key), True)
            return _reply(f"Automatización activada: {item.nombre}.", automatizacion=item.public())
        if key == "pausar_automatizacion":
            item = agent.automations.set_active(_text_field(data, key), False)
            return _reply(f"Automatización pausada: {item.nombre}.", automatizacion=item.public())
        if key == "ejecutar_automatizacion":
            done = agent.run_automation(_text_field(data, key))
            return _reply(f"Hecho: {done['resumen']}", hecho=done)
        if key == "borrar_automatizacion":
            if not agent.automations.remove(_text_field(data, key)):
                return _reply("Esa automatización ya no existía.", "no existe")
            return _reply("Automatización borrada.")
        if key == "borrar_automatizaciones" and data[key] is True:
            agent.automations.clear()
            return _reply("He borrado todas las automatizaciones.")
        raise ValueError
    except (ValueError, KeyError, TypeError):
        return _reply("No he entendido la petición.", "formato no válido")
    except ExecutorError as exc:
        return _reply(str(exc), str(exc))
    except (HistoryError, MemoryStoreError, AutomationStoreError, OSError) as exc:
        return _reply("No puedo leer o guardar mis datos locales.", str(exc))


if sys.platform != "win32":  # SOIA es Linux; en Windows (desarrollo) no hay sockets Unix

    class _Handler(socketserver.StreamRequestHandler):
        server: _Server

        def handle(self) -> None:
            line = self.rfile.readline(MAX_REQUEST + 1)
            if not line:
                return
            with self.server.lock:  # una petición al modelo cada vez
                try:
                    reply = answer(self.server.agent, line)
                except Exception as exc:  # la interfaz siempre recibe una respuesta
                    reply = _reply("Algo ha fallado dentro del asistente.", f"error interno: {exc}")
            self.wfile.write((json.dumps(reply, ensure_ascii=False) + "\n").encode("utf-8"))

    class _Server(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True

        def __init__(self, path: Path, agent: Agent) -> None:
            self.agent = agent
            self.lock = threading.Lock()
            super().__init__(str(path), _Handler)


class AutomationScheduler:
    """Hilo ligero dentro del daemon que dispara rutinas activas cuando llega su hora."""

    def __init__(
        self, agent: Agent, lock: threading.Lock, interval: float = SCHEDULER_INTERVAL
    ) -> None:
        self.agent = agent
        self.lock = lock
        self.interval = interval
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._loop, name="soia-automatizaciones", daemon=True
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2.0)

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            with self.lock, contextlib.suppress(Exception):
                # Una rutina rota nunca puede tumbar el daemon.
                self.agent.run_due_automations()


def serve(agent: Agent, path: Path) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    if path.exists():
        path.unlink()
    with _Server(path, agent) as server:
        os.chmod(path, 0o600)
        scheduler = AutomationScheduler(agent, server.lock)
        scheduler.start()
        try:
            server.serve_forever()
        finally:
            scheduler.stop()


# Confirmar o deshacer puede instalar o quitar una aplicación (soia-instalador): hasta una
# hora de descarga más margen. Igual que ActionTimeoutMs de la app (agentclient.cpp).
ACTION_TIMEOUT = 3900.0


def ask(path: Path, request: str, timeout: float = 330.0) -> dict[str, object]:
    """Cliente: envía una pregunta al daemon y devuelve su respuesta (pruebas y terminal)."""
    return send(path, {"peticion": request}, timeout)


def send(path: Path, message: dict[str, object], timeout: float = 330.0) -> dict[str, object]:
    """Cliente: envía un mensaje del protocolo y devuelve la respuesta."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        sock.connect(str(path))
        sock.sendall((json.dumps(message, ensure_ascii=False) + "\n").encode())
        data = b""
        while not data.endswith(b"\n"):
            chunk = sock.recv(65536)
            if not chunk:
                break
            data += chunk
    result: dict[str, object] = json.loads(data)
    return result
