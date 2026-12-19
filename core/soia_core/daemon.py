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

Rutinas (f6-automatizaciones; se crean con el asistente y se ven y borran aquí):

    → {"rutinas": true}                    ← ... "rutinas": [{id, nombre, cuando, proxima, ...}]
    → {"borrar_rutina": "<id>"}
    → {"pausar_rutina": "<id>"} / {"reactivar_rutina": "<id>"}
    → {"ejecutar_rutina": "<id>"}           ← ... "hecho": {entrada del historial} (se deshace)

Sugerencias aprendidas del uso (f6-sugerencias-uso; se calculan del historial, en local):

    → {"sugerencias": true}                ← ... "sugerencias": [{id, texto, cuando, ...}],
                                                   "sugerencias_activadas": true | false
    → {"aceptar_sugerencia": "<id>"}       ← ... "pendiente": {create_routine} (hay que confirmar)
    → {"descartar_sugerencia": "<id>"}
    → {"activar_sugerencias": true | false}

También lee en segundo plano lo nuevo de las carpetas de la búsqueda de documentos (`Indexer`,
f6-busqueda-semantica) y solo si la persona ha añadido alguna.

Las rutinas las ejecuta este mismo proceso (`Scheduler`): cada minuto mira cuáles tocan y
las hace con el ejecutor, como si la persona las confirmara (cada una queda en el historial
y se puede deshacer). Avisa con una notificación del escritorio.

El socket está en `$XDG_RUNTIME_DIR/soia/agente.sock` (carpeta 0700: solo el usuario). El
servicio (`soia-agente.service`, de usuario) va sin red: solo AF_UNIX.
"""

from __future__ import annotations

import contextlib
import html
import json
import os
import shutil
import socket
import socketserver
import subprocess
import sys
import threading
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .agent import Agent, Reply
from .executor import ExecutorError
from .history import HistoryError
from .llm import EmbeddingClient
from .memory import MemoryStoreError
from .routines import RoutineError
from .search import Index, Indexer
from .suggestions import SuggestionError

MAX_REQUEST = 16_000  # bytes por petición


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
        if key == "rutinas" and data[key] is True:
            return _reply("", rutinas=agent.routines.public())
        if key == "borrar_rutina":
            removed = agent.routines.remove(_text_field(data, key))
            if removed is None:
                return _reply("Esa rutina ya no existía.", "no existe")
            return _reply(f"He quitado la rutina «{removed.nombre}».")
        if key in ("pausar_rutina", "reactivar_rutina"):
            paused = key == "pausar_rutina"
            routine = agent.routines.set_paused(_text_field(data, key), paused)
            if paused:
                return _reply(f"He pausado «{routine.nombre}»: no se hará hasta que la reactives.")
            return _reply(f"He reactivado «{routine.nombre}»: {routine.when()}.")
        if key == "ejecutar_rutina":
            wanted = agent.routines.find(_text_field(data, key))
            if wanted is None:
                return _reply("Esa rutina ya no existe.", "no existe")
            # Como el Scheduler: por el ejecutor, al historial con su origen y con «Deshacer».
            # No cambia cuándo toca la siguiente.
            done = executor.run_routine(wanted)
            return _reply(f"Hecho: {done['resumen']}", hecho=done)
        if key == "sugerencias" and data[key] is True:
            found = [s.public() for s in agent.suggestion_list()]
            return _reply("", sugerencias=found, sugerencias_activadas=agent.suggestions.enabled)
        if key == "aceptar_sugerencia":
            return agent.accept_suggestion(_text_field(data, key)).to_dict()
        if key == "descartar_sugerencia":
            agent.suggestions.dismiss(_text_field(data, key))
            return _reply("De acuerdo, no te lo vuelvo a sugerir.")
        if key == "activar_sugerencias" and isinstance(data[key], bool):
            agent.suggestions.set_enabled(data[key])
            if data[key]:
                return _reply("Te avisaré si veo algo que sueles hacer y puedo hacer yo solo.")
            return _reply("No te sugeriré nada más. Puedes volver a activarlo cuando quieras.")
        raise ValueError
    except (ValueError, KeyError, TypeError):
        return _reply("No he entendido la petición.", "formato no válido")
    except ExecutorError as exc:
        return _reply(str(exc), str(exc))
    except (HistoryError, MemoryStoreError, RoutineError, SuggestionError, OSError) as exc:
        return _reply("No puedo leer o guardar mis datos locales.", str(exc))


Notifier = Callable[[str, str], None]


def notify_desktop(title: str, body: str) -> None:
    """Notificación del escritorio (la ve la persona aunque el Asistente esté cerrado)."""
    program = shutil.which("notify-send")
    if program is None:
        return
    # Argumentos fijos, sin shell. El texto se escapa: las notificaciones entienden un poco
    # de HTML y el nombre de la rutina lo escribió el modelo (aunque la persona lo confirmó).
    command = [program, "--app-name=Asistente SOIA", "--icon=dialog-information"]
    command += [html.escape(title), html.escape(body)]
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run(command, timeout=10, check=False, capture_output=True)


class Scheduler:
    """Ejecuta las rutinas que tocan (f6-automatizaciones), una vez por minuto."""

    def __init__(
        self, agent: Agent, lock: threading.Lock, notify: Notifier = notify_desktop
    ) -> None:
        self.agent = agent
        self.lock = lock
        self.notify = notify
        self._stop = threading.Event()

    def run_due(self, now: datetime | None = None) -> list[dict[str, object]]:
        try:
            due = self.agent.routines.due(now)
        except RoutineError:
            return []
        done: list[dict[str, object]] = []
        for routine in due:
            # Se anota antes de hacerla: si falla, no se reintenta cada minuto.
            self.agent.routines.mark_run(routine.id, now or datetime.now().replace(second=0))
            with self.lock:
                try:
                    entry = self.agent.executor.run_routine(routine)
                except ExecutorError as exc:
                    self.notify(f"Rutina «{routine.nombre}»: no se ha hecho", str(exc))
                    done.append({"rutina": routine.nombre, "error": str(exc)})
                    continue
            self.notify(
                f"Rutina «{routine.nombre}»",
                f"Hecho: {entry['resumen']} Puedes deshacerlo desde el Historial del Asistente.",
            )
            done.append({"rutina": routine.nombre, "hecho": entry})
        return done

    def loop(self, interval: float = 60) -> None:
        while not self._stop.wait(interval):
            self.run_due()

    def start(self) -> None:
        threading.Thread(target=self.loop, name="rutinas", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()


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


def serve(agent: Agent, path: Path) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    if path.exists():
        path.unlink()
    with _Server(path, agent) as server:
        os.chmod(path, 0o600)
        scheduler = Scheduler(agent, server.lock)
        scheduler.run_due()  # lo que tocó con el equipo apagado, una vez al arrancar
        scheduler.start()
        # Búsqueda de documentos: lee en segundo plano lo nuevo de las carpetas añadidas.
        Indexer(Index(), EmbeddingClient).start()
        server.serve_forever()


# Confirmar o deshacer puede instalar o quitar una aplicación (soia-instalador): hasta una
# hora de descarga más margen. Igual que ActionTimeoutMs de la app (agentclient.cpp).
ACTION_TIMEOUT = 3900.0
# Una pregunta: en un equipo lento, cargar el modelo y hasta varias llamadas al motor
# (decisión 50). La persona puede cancelar antes. Igual que TimeoutMs de la app.
REPLY_TIMEOUT = 1800.0


def ask(path: Path, request: str, timeout: float = REPLY_TIMEOUT) -> dict[str, object]:
    """Cliente: envía una pregunta al daemon y devuelve su respuesta (pruebas y terminal)."""
    return send(path, {"peticion": request}, timeout)


def send(
    path: Path, message: dict[str, object], timeout: float = REPLY_TIMEOUT
) -> dict[str, object]:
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
