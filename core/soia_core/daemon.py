"""El daemon del agente: escucha a la interfaz en un socket Unix de la sesión del usuario.

Protocolo (una línea JSON por petición y por respuesta, UTF-8):

    → {"peticion": "¿Por qué va lento?"}
    ← {"respuesta": "...", "acciones": [...], "pendiente": {...} | null, "error": null}

Con `"seguir": true` en la petición, sigue la conversación anterior («¿y el disco?»); si no,
empieza otra. Cada ventana lleva la suya con `"conversacion": "<nombre>"` (decisión 76).
Con `"en_directo": true`, antes de esa línea llegan otras con lo que va pasando (decisión 58);
la última, con `respuesta`, es la que cuenta y sustituye a lo escrito:

    ← {"consultando": "Medir el uso del procesador y de la memoria."}
    ← {"consultado": "Memoria: quedan libres 3,7 GB de 7,7 GB. …"}      (los datos, ya)
    ← {"parcial": "Tienes 3,7 GB libres de"}      (todo lo escrito hasta ahora)

Si la interfaz cierra la conexión antes de tiempo, la pregunta se cancela y el motor para.

    → {"preparar": true}                   al abrir el Asistente: carga ya el modelo
    → {"conversacion": "<nombre>"}         ← ... "conversacion": [lo que se ha enseñado en ella]

  Cada elemento es una respuesta con su "peticion" (null si fue un botón). Las propuestas que ya
  se contestaron van en "contestados". Sirve para seguir en la ventana lo de la barra rápida.

Ayuda con un texto seleccionado (f11-texto). Sin herramientas y sin guardar nada; el resultado
solo se devuelve. `accion`: resumir, corregir, traducir (con `idioma`) o explicar. Admite
`"en_directo": true`, con las líneas `parcial`:

    → {"texto": "...", "accion": "traducir", "idioma": "inglés"}
    ← {"respuesta": "...", "listo": true, "error": null}

  `listo` es false si no hay resultado y `respuesta` es solo un aviso. Al corregir llega también
  "cambios": [["igual", "..."], ["quita", "..."], ["pone", "..."]], vacío si no hay ninguno.

Acciones que cambian algo (fase 4; solo las envía la interfaz, cuando el usuario pulsa):

    → {"confirmar": "<id de pendiente>"}   ← ... "hecho": {entrada del historial}
    → {"cancelar": "<id de pendiente>"}
    → {"deshacer": "<id del historial>"}   ← ... "deshecho": {entrada del historial}

  Si la petición pide varios cambios, la respuesta los trae en "pendientes" (y "pendiente" es null).
  Esas tres acciones admiten varios ids separados por espacios («hacer todo»), y entonces devuelven
  la lista: "hechos" o "deshechos". "contado" es lo que ya está contestado de esa petición, y
  "despues", lo que se hará cuando se contesten los cambios («Abrir Firefox.»).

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
import select
import shutil
import socket
import socketserver
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .agent import Agent, Progress, Reply
from .executor import ExecutorError
from .history import HistoryError
from .llm import EmbeddingClient, LlamaClient
from .memory import MemoryStoreError
from .reminders import ReminderError, notice
from .routines import RoutineError
from .search import Index, Indexer
from .suggestions import SuggestionError
from .talk import NAME
from .text_help import MAX_TEXT, TextHelpError, TextResult, check, help_with_text

MAX_REQUEST = 16_000  # bytes por petición
# Con un texto seleccionado: cada carácter puede ocupar hasta 6 bytes en JSON (\u00e1).
MAX_TEXT_REQUEST = 6 * MAX_TEXT + 1_000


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


def _talk_name(value: object) -> str:
    if value == "":
        return ""
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError
    return value


def _text_help(
    agent: Agent, data: dict[str, object], progress: Progress | None
) -> dict[str, object]:
    """Resumir, corregir, traducir o explicar un texto. No pasa por el catálogo."""
    live = data.pop("en_directo", False)
    if not isinstance(live, bool) or not data.keys() <= {"texto", "accion", "idioma"}:
        raise ValueError
    try:
        action, language = check(data.get("accion"), data["texto"], data.get("idioma"))
    except TextHelpError as exc:
        return TextResult(str(exc), "texto no válido").to_dict()

    def on_partial(text: str) -> None:
        if progress is not None:
            progress({"parcial": text})

    text = str(data["texto"])
    shown = on_partial if live else None
    return help_with_text(agent.model, action, text, language, shown).to_dict()


def _change(
    do: Callable[[str], dict[str, object]], ids: Sequence[str], key: str
) -> dict[str, object]:
    """Hace (o deshace) uno o varios cambios. Si uno falla, los demás se hacen igual."""
    if len(ids) == 1:
        entry = do(ids[0])
        return {**_reply(f"{key.capitalize()}: {entry['resumen']}"), key: entry}
    entries, failed = [], []
    for each in ids:
        try:
            entries.append(do(each))
        except ExecutorError as exc:
            failed.append(str(exc))
    done = " ".join(str(entry["resumen"]) for entry in entries)
    text = " ".join([f"{key.capitalize()}: {done}" if done else "", *failed]).strip()
    return {**_reply(text, " ".join(failed) or None), f"{key}s": entries}


def answer(agent: Agent, line: bytes, progress: Progress | None = None) -> dict[str, object]:
    """Atiende una línea del protocolo. Nunca lanza: siempre devuelve una respuesta."""
    if len(line) > (MAX_TEXT_REQUEST if b'"texto"' in line else MAX_REQUEST):
        return _reply("La petición es demasiado larga.", "peticion demasiado larga")
    try:
        data = json.loads(line)
        if not isinstance(data, dict):
            raise ValueError
        if "texto" in data:
            return _text_help(agent, data, progress)
        options = {
            name: data.pop(name)
            for name in ("en_directo", "seguir")
            if "peticion" in data and name in data
        }
        talk = _talk_name(data.pop("conversacion", "")) if "peticion" in data else ""
        if len(data) != 1 or not all(isinstance(value, bool) for value in options.values()):
            raise ValueError
        key = next(iter(data))
        executor = agent.executor
        if key == "peticion":
            live = progress if options.get("en_directo") else None
            follow = options.get("seguir", False)
            return agent.handle(_text_field(data, key), live, follow, talk).to_dict()
        if key == "conversacion":
            return _reply("", conversacion=agent.talks.seen(_talk_name(data[key])))
        if key == "preparar" and data[key] is True:
            agent.prepare()
            return _reply("")
        if key in ("confirmar", "cancelar"):
            ids = _text_field(data, key).split()
            try:
                if key == "confirmar":
                    reply = _change(executor.confirm, ids, "hecho")
                else:
                    reply = _reply("De acuerdo, no cambio nada.")
                    for proposal in ids:
                        executor.cancel(proposal)
            except ExecutorError as exc:  # lo que esperaba a que se contestara se hace igual
                reply = _reply(str(exc), str(exc))
            reply["respuesta"] = f"{reply['respuesta']} {agent.settled(ids)}".strip()
            agent.talks.answered(ids, reply)
            return reply
        if key == "deshacer":  # lo último que se hizo, lo primero
            ids = _text_field(data, key).split()[::-1]
            reply = _change(executor.undo, ids, "deshecho")
            agent.talks.answered(ids, reply)
            return reply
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
            agent.new_conversation()  # olvidar es olvidar: tampoco en lo que se hablaba
            return _reply("Olvidado.")
        if key == "borrar_memoria" and data[key] is True:
            agent.memory.clear()
            agent.new_conversation()
            return _reply("He olvidado todo lo que recordaba de ti.")
        if key == "rutinas" and data[key] is True:
            reminders = agent.reminders.public()
            return _reply("", rutinas=agent.routines.public(), recordatorios=reminders)
        if key == "borrar_rutina":
            wanted_id = _text_field(data, key)
            if gone := agent.reminders.remove(wanted_id):
                return _reply(f"He quitado el recordatorio «{gone.texto}».")
            removed = agent.routines.remove(wanted_id)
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
    except (HistoryError, MemoryStoreError, ReminderError, RoutineError) as exc:
        return _reply("No puedo leer o guardar mis datos locales.", str(exc))
    except (SuggestionError, OSError) as exc:
        return _reply("No puedo leer o guardar mis datos locales.", str(exc))


Notifier = Callable[[str, str], object]


def notify_desktop(title: str, body: str, *hints: str) -> bool:
    """Notificación del escritorio (la ve la persona aunque el Asistente esté cerrado).
    Devuelve si ha salido."""
    program = shutil.which("notify-send")
    if program is None:
        return False
    # Argumentos fijos, sin shell. El texto se escapa: las notificaciones entienden un poco
    # de HTML y el nombre de la rutina lo escribió el modelo (aunque la persona lo confirmó).
    command = [program, "--app-name=Asistente SOIA", "--icon=dialog-information"]
    command += [*hints, "--", html.escape(title), html.escape(body)]
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        return subprocess.run(command, timeout=10, check=False, capture_output=True).returncode == 0
    return False


def remind_desktop(title: str, body: str) -> bool:
    """Un recordatorio: se queda en la pantalla hasta que la persona lo cierra, y suena."""
    sound = "--hint=string:sound-name:alarm-clock-elapsed"
    return notify_desktop(title, body, "--urgency=critical", sound)


def until_next_minute(now: datetime) -> float:
    """Segundos hasta el minuto siguiente: lo de las 9:00 sale a las 9:00, no un rato después."""
    return 60.1 - now.second - now.microsecond / 1e6


class Scheduler:
    """Una vez por minuto, ejecuta las rutinas que tocan (f6-automatizaciones) y enseña los
    recordatorios (f10-recordatorios)."""

    def __init__(
        self,
        agent: Agent,
        lock: threading.Lock,
        notify: Notifier = notify_desktop,
        remind: Callable[[str, str], bool] = remind_desktop,
    ) -> None:
        self.agent = agent
        self.lock = lock
        self.notify = notify
        self.remind = remind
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

    def show_reminders(self, now: datetime | None = None) -> list[str]:
        """Enseña los que tocan. Si el aviso no ha salido (el escritorio aún está cargando), se
        queda para el minuto siguiente: un recordatorio no se puede perder."""
        now = now or datetime.now()
        shown = []
        with contextlib.suppress(ReminderError, OSError):
            for reminder in self.agent.reminders.due(now):
                if self.remind(*notice(reminder, now)):
                    self.agent.reminders.shown(reminder.id, now)
                    shown.append(reminder.texto)
        return shown

    def loop(self) -> None:
        while not self._stop.wait(until_next_minute(datetime.now())):
            self.show_reminders()  # primero: una rutina puede tardar
            self.run_due()

    def start(self) -> None:
        threading.Thread(target=self.loop, name="rutinas", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()


@contextlib.contextmanager
def _cancel_if_closed(connection: socket.socket, cancel: Callable[[], None]) -> Iterator[None]:
    """Mientras dura una petición, si la interfaz cierra la conexión («Cancelar»), la corta."""
    done = threading.Event()

    def watch() -> None:
        while not done.wait(0.3):
            try:
                readable, _, _ = select.select([connection], [], [], 0)
                if readable and not connection.recv(1, socket.MSG_PEEK):
                    cancel()  # sigue avisando: puede haber otra petición al motor después
            except (OSError, ValueError):
                return

    watcher = threading.Thread(target=watch, name="cancelar", daemon=True)
    watcher.start()
    try:
        yield
    finally:
        done.set()
        watcher.join()  # que un aviso tardío no cancele la petición siguiente


WARM_UP_DELAY = 90.0  # segundos tras iniciar sesión: que el escritorio termine de cargar
MODEL_POLL = 10.0  # cada cuánto se mira si ya está el modelo (solo es leer un enlace)
READ_CHUNK = 32 * 1024 * 1024


def warm_up(
    client: LlamaClient, marker: Path, delay: float = WARM_UP_DELAY, poll: float = MODEL_POLL
) -> None:
    """Tras iniciar sesión, adelanta lo que haría esperar a la primera pregunta (decisión 58).

    - Si el modelo o el prompt fijo han cambiado (una actualización), lo procesa una vez y lo
      deja en la caché del motor (decisión 50): en un equipo sin GPU son un par de minutos que
      si no se comería la primera pregunta. `marker` guarda para cuál se hizo ya.
    - Si no, solo lee el archivo del modelo para que esté en la caché de disco: es memoria que
      el sistema recupera cuando la necesita. No carga el motor.
    - En un equipo recién instalado espera a que soia-modelos termine de descargar el modelo.
    """
    time.sleep(delay)
    prefix = client.prompt_prefix or ""
    if client.cache_name(prefix) is None:
        while client.cache_name(prefix) is None:
            time.sleep(poll)
        time.sleep(poll)  # el socket del motor se abre justo después de activar el modelo
    name = client.cache_name(prefix)
    if name is None:
        return  # lo han quitado mientras tanto
    with contextlib.suppress(OSError):
        if marker.is_file() and marker.read_text(encoding="utf-8") == name:
            read_ahead(client.model_link)
        elif client.prepare():
            marker.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            marker.write_text(name, encoding="utf-8")


def read_ahead(model: Path, meminfo: Path = Path("/proc/meminfo"), pause: float = 0.5) -> int:
    """Pide al sistema que lea el modelo a la caché de disco, sin prisa y solo si sobra
    memoria (la mitad más de lo que ocupa). Devuelve los bytes pedidos."""
    size = model.stat().st_size
    available = next(
        int(line.split()[1]) * 1024
        for line in meminfo.read_text(encoding="utf-8").splitlines()
        if line.startswith("MemAvailable:")
    )
    if available < size * 3 // 2 or not hasattr(os, "posix_fadvise"):
        return 0
    with model.open("rb") as file:
        for start in range(0, size, READ_CHUNK):
            os.posix_fadvise(file.fileno(), start, READ_CHUNK, os.POSIX_FADV_WILLNEED)
            time.sleep(pause)
    return size


def default_marker() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "soia" / "prompt-preparado"


if sys.platform != "win32":  # SOIA es Linux; en Windows (desarrollo) no hay sockets Unix

    class _Handler(socketserver.StreamRequestHandler):
        server: _Server

        def handle(self) -> None:
            line = self.rfile.readline(MAX_TEXT_REQUEST + 1)
            if not line:
                return
            agent = self.server.agent
            with self.server.lock, _cancel_if_closed(self.connection, agent.cancel):
                try:  # una petición al modelo cada vez
                    reply = answer(agent, line, self._progress)
                except Exception as exc:  # la interfaz siempre recibe una respuesta
                    reply = _reply("Algo ha fallado dentro del asistente.", f"error interno: {exc}")
            self._progress(reply)
            if "acciones" in reply and b'"peticion"' in line:
                agent.prime()
            elif "acciones" not in reply:  # ayuda con un texto: ha ocupado el motor
                agent.prepare()  # que la próxima pregunta no espere a que relea lo suyo

        def _progress(self, data: dict[str, object]) -> None:
            with contextlib.suppress(OSError):  # la persona ha cancelado o cerrado la ventana
                self._send(data)

        def _send(self, data: dict[str, object]) -> None:
            self.wfile.write((json.dumps(data, ensure_ascii=False) + "\n").encode("utf-8"))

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
        if isinstance(agent.model, LlamaClient):
            threading.Thread(
                target=warm_up, args=(agent.model, default_marker()), name="adelantar", daemon=True
            ).start()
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
