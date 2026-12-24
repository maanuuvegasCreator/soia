"""Instalador de aplicaciones Flatpak del sistema (`f4-flatpak`, decisión 43).

El agente no tiene red (principio 2), así que no puede descargar aplicaciones. Este proceso
aparte, `soia-instalador.service` (root, activado por su socket), es el único que la usa, y
solo para una cosa: ejecutar `flatpak` con una lista de argumentos **fija** sobre una
aplicación de Flathub cuyo identificador se ha validado. Nunca ejecuta texto del modelo.

Peticiones (una línea JSON por conexión, respuesta igual):

- `{"accion": "info", "id": "org.gimp.GIMP"}`: nombre, versión y tamaño (sin permisos).
- `{"accion": "buscar", "texto": "gimp"}`: hasta 5 aplicaciones del catálogo local de Flathub.
- `{"accion": "pendientes"}`: qué aplicaciones instaladas tienen una versión nueva.
- `{"accion": "instalar" | "desinstalar" | "actualizar", "id": ...}`: solo si polkit lo autoriza
  para el proceso que pregunta (`org.soia.instalador.gestionar`, el mismo criterio que Flatpak).
- `{"accion": "volver", "id": ..., "commit": ...}`: la versión que había antes de actualizar.
  Una versión antigua quita arreglos de seguridad: polkit pide siempre la contraseña
  (`org.soia.instalador.volver`), como para volver a la versión anterior del sistema.

Quién pregunta se sabe por el socket (`SO_PEERCRED`), no por lo que diga la petición.
Solo biblioteca estándar; el socket es Unix (la red la usa `flatpak`, no este código).
"""

from __future__ import annotations

import json
import os
import re
import socket
import struct
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

SOCKET = Path("/run/soia-instalador.sock")
FLATPAK = "/usr/bin/flatpak"
PKCHECK = "/usr/bin/pkcheck"
REMOTE = "flathub"
ACTION = "org.soia.instalador.gestionar"
ROLLBACK_ACTION = "org.soia.instalador.volver"
APP_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*(\.[A-Za-z0-9_-]+){2,}$")
COMMIT = re.compile(r"[0-9a-f]{64}")  # una versión exacta de una aplicación
MAX_REQUEST = 4096
SEARCH_LIMIT = 5
IDLE_SECONDS = 120  # sin peticiones, el servicio termina (el socket lo vuelve a arrancar)
INSTALL_TIMEOUT = 3600
QUERY_TIMEOUT = 120

Runner = Callable[[Sequence[str], float], subprocess.CompletedProcess[str]]


class InstallerError(Exception):
    """Algo que se le puede decir tal cual a la persona."""


def _run(command: Sequence[str], timeout: float) -> subprocess.CompletedProcess[str]:
    # En inglés: se leen las etiquetas de `flatpak remote-info` («Version:», «Download Size:»).
    env = dict(os.environ, LC_ALL="C.UTF-8", LANGUAGE="")
    return subprocess.run(
        list(command), capture_output=True, text=True, timeout=timeout, check=False, env=env
    )


def valid_id(app_id: object) -> str:
    if not isinstance(app_id, str) or len(app_id) > 255 or not APP_ID.match(app_id):
        raise InstallerError(
            f"«{app_id}» no es un identificador de aplicación de Flathub (p. ej. org.gimp.GIMP)."
        )
    return app_id


@dataclass
class Flatpak:
    """Las órdenes de flatpak que se permiten, con argumentos fijos."""

    run: Runner = _run
    arch: str = ""

    def _arch(self) -> str:
        if not self.arch:
            done = self.run([FLATPAK, "--default-arch"], QUERY_TIMEOUT)
            self.arch = done.stdout.strip() or "x86_64"
        return self.arch

    def ref(self, app_id: str) -> str:
        return f"app/{valid_id(app_id)}/{self._arch()}/stable"

    def installed(self, app_id: str) -> bool:
        done = self.run([FLATPAK, "info", "--system", self.ref(app_id)], QUERY_TIMEOUT)
        return done.returncode == 0

    def version_in_use(self, app_id: str) -> tuple[str, str]:
        """(de dónde viene, su versión exacta) de una aplicación instalada."""
        done = self.run(
            [FLATPAK, "info", "--system", "--show-origin", "--show-commit", self.ref(app_id)],
            QUERY_TIMEOUT,
        )
        origin, _, commit = done.stdout.strip().partition(" ")
        if done.returncode != 0 or not COMMIT.fullmatch(commit):
            raise InstallerError(f"{app_id} no está instalada para todo el equipo.")
        return origin, commit

    def info(self, app_id: str) -> dict[str, object]:
        done = self.run(
            [FLATPAK, "remote-info", "--system", REMOTE, self.ref(app_id)], QUERY_TIMEOUT
        )
        if done.returncode != 0:
            raise InstallerError(f"No hay ninguna aplicación «{app_id}» en Flathub.")
        fields = _fields(done.stdout)
        there = self.installed(app_id)
        return {
            "id": app_id,
            "nombre": _title(done.stdout) or app_id,
            "version": fields.get("Version", ""),
            "descarga": fields.get("Download Size", ""),
            "instalada": there,
            "origen": self.version_in_use(app_id)[0] if there else "",
        }

    def search(self, text: str) -> list[dict[str, str]]:
        words = " ".join(str(text).split())[:100]
        if not words:
            return []
        found = self._search(words)
        if not found:
            # El catálogo local de Flathub puede faltar o estar viejo: se refresca una vez.
            self.run([FLATPAK, "update", "--system", "--appstream", REMOTE], QUERY_TIMEOUT)
            found = self._search(words)
        return found

    def _search(self, words: str) -> list[dict[str, str]]:
        done = self.run(
            [FLATPAK, "search", "--columns=application,name,description,remotes", "--", words],
            QUERY_TIMEOUT,
        )
        found: dict[str, dict[str, str]] = {}  # sin repetidos (flatpak repite algunas)
        for line in done.stdout.splitlines():
            cells = line.split("\t")
            if len(cells) < 4 or REMOTE not in cells[3].split(","):
                continue
            if APP_ID.match(cells[0]) and cells[0] not in found:
                found[cells[0]] = {"id": cells[0], "nombre": cells[1], "resumen": cells[2]}
        # Primero lo que se llama justo así: «gimp» → org.gimp.GIMP (por delante de su manual
        # y sus complementos, que flatpak lista antes) o la aplicación cuyo nombre es ese.
        wanted = words.casefold()

        def rank(app: dict[str, str]) -> int:
            if app["id"].rsplit(".", 1)[-1].casefold() == wanted:
                return 0
            return 1 if app["nombre"].casefold() == wanted else 2

        return sorted(found.values(), key=rank)[:SEARCH_LIMIT]

    def install(self, app_id: str) -> dict[str, object]:
        if self.installed(app_id):
            return {"id": app_id, "instalada": True, "ya_estaba": True}
        done = self.run(
            [FLATPAK, "install", "--system", "--noninteractive", "-y", REMOTE, self.ref(app_id)],
            INSTALL_TIMEOUT,
        )
        if done.returncode != 0 or not self.installed(app_id):
            raise InstallerError(f"No se ha podido instalar {app_id}: {_last_line(done)}")
        return {"id": app_id, "instalada": True, "ya_estaba": False}

    def uninstall(self, app_id: str) -> dict[str, object]:
        if not self.installed(app_id):
            return {"id": app_id, "instalada": False, "ya_estaba": True}
        # Se quita la aplicación, no los datos de la persona (~/.var/app), que se conservan.
        done = self.run(
            [FLATPAK, "uninstall", "--system", "--noninteractive", "-y", self.ref(app_id)],
            INSTALL_TIMEOUT,
        )
        if done.returncode != 0 or self.installed(app_id):
            raise InstallerError(f"No se ha podido desinstalar {app_id}: {_last_line(done)}")
        return {"id": app_id, "instalada": False, "ya_estaba": False}

    def outdated(self) -> list[dict[str, str]]:
        """Las aplicaciones de Flathub con una versión nueva, y la exacta que hay ahora."""
        columns = "--columns=application,branch,name,version"
        done = self.run(
            [FLATPAK, "remote-ls", "--system", "--updates", "--app", columns, REMOTE],
            QUERY_TIMEOUT,
        )
        if done.returncode != 0:
            raise InstallerError("No puedo consultar Flathub ahora mismo. ¿Hay internet?")
        found = []
        for line in done.stdout.splitlines():
            cells = [*line.split("\t"), "", "", ""]
            if cells[1] != "stable" or not APP_ID.match(cells[0]):
                continue
            commit = self.version_in_use(cells[0])[1]
            name = cells[2] or cells[0]
            found.append({"id": cells[0], "nombre": name, "version": cells[3], "commit": commit})
        return found

    def update(self, app_id: str) -> dict[str, object]:
        before = self.version_in_use(app_id)[1]
        done = self.run(
            [FLATPAK, "update", "--system", "--noninteractive", "-y", self.ref(app_id)],
            INSTALL_TIMEOUT,
        )
        if done.returncode != 0:
            raise InstallerError(f"No se ha podido actualizar {app_id}: {_last_line(done)}")
        return {"id": app_id, "actualizada": self.version_in_use(app_id)[1] != before}

    def rollback(self, app_id: str, commit: object) -> dict[str, object]:
        if not isinstance(commit, str) or not COMMIT.fullmatch(commit):
            raise InstallerError("Esa versión no es válida.")
        if self.version_in_use(app_id)[1] != commit:
            done = self.run(
                [
                    *(FLATPAK, "update", "--system", "--noninteractive", "-y"),
                    *(f"--commit={commit}", self.ref(app_id)),
                ],
                INSTALL_TIMEOUT,
            )
            if done.returncode != 0 or self.version_in_use(app_id)[1] != commit:
                raise InstallerError(
                    f"No se ha podido volver a la versión anterior de {app_id}: {_last_line(done)}"
                )
        return {"id": app_id, "commit": commit}


def _fields(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in text.splitlines():
        key, sep, value = line.strip().partition(":")
        if sep and key and key.replace(" ", "").isalpha():
            fields[key] = value.strip()
    return fields


def _title(text: str) -> str:
    # La primera línea con texto es «Nombre - resumen».
    for line in text.splitlines():
        if line.strip():
            return line.strip().split(" - ", 1)[0][:100]
    return ""


def _last_line(done: subprocess.CompletedProcess[str]) -> str:
    lines = [line.strip() for line in (done.stderr or done.stdout or "").splitlines()]
    lines = [line for line in lines if line]
    return lines[-1][:200] if lines else f"código {done.returncode}"


# --- Quién pregunta y si puede -----------------------------------------------------------


def peer(conn: socket.socket) -> tuple[int, int]:
    """(pid, uid) del proceso al otro lado del socket, según el núcleo."""
    raw = conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    pid, uid, _gid = struct.unpack("3i", raw)
    return pid, uid


def start_time(pid: int, proc: Path = Path("/proc")) -> str:
    stat = (proc / str(pid) / "stat").read_text(encoding="utf-8")
    # El nombre del programa va entre paréntesis y puede tener espacios: se corta tras «)».
    return stat.rsplit(")", 1)[1].split()[19]


def authorized(pid: int, uid: int, run: Runner = _run, action: str = ACTION) -> bool:
    """polkit decide (y, si hace falta, pide la contraseña en el escritorio)."""
    subject = f"{pid},{start_time(pid)},{uid}"
    done = run(
        [PKCHECK, "--action-id", action, "--process", subject, "--allow-user-interaction"],
        300,
    )
    return done.returncode == 0


# --- Peticiones ----------------------------------------------------------------------------


def handle(
    request: object, pid: int, uid: int, flatpak: Flatpak, run: Runner = _run
) -> dict[str, object]:
    if not isinstance(request, dict):
        raise InstallerError("Petición no válida.")
    action = request.get("accion")
    if action == "buscar":
        return {"resultados": flatpak.search(str(request.get("texto", "")))}
    if action == "pendientes":
        return {"pendientes": flatpak.outdated()}
    app_id = valid_id(request.get("id"))
    if action == "info":
        return flatpak.info(app_id)
    changes = {
        "instalar": flatpak.install,
        "desinstalar": flatpak.uninstall,
        "actualizar": flatpak.update,
    }
    if action in changes:
        if not authorized(pid, uid, run):
            raise InstallerError("No tienes permiso para instalar o quitar aplicaciones.")
        return changes[action](app_id)
    if action == "volver":
        if not authorized(pid, uid, run, ROLLBACK_ACTION):
            raise InstallerError("Hace falta la contraseña de administrador para volver atrás.")
        return flatpak.rollback(app_id, request.get("commit"))
    raise InstallerError(f"Acción desconocida: {action!r}.")


def _serve_one(conn: socket.socket, flatpak: Flatpak) -> None:
    with conn:
        conn.settimeout(30)
        data = b""
        while not data.endswith(b"\n") and len(data) <= MAX_REQUEST:
            chunk = conn.recv(MAX_REQUEST)
            if not chunk:
                break
            data += chunk
        try:
            if len(data) > MAX_REQUEST:
                raise InstallerError("Petición demasiado larga.")
            pid, uid = peer(conn)
            reply: dict[str, object] = handle(json.loads(data or b"null"), pid, uid, flatpak)
            reply["error"] = None
        except (InstallerError, ValueError, OSError, subprocess.SubprocessError) as exc:
            reply = {"error": str(exc)}
        conn.settimeout(None)
        conn.sendall(json.dumps(reply, ensure_ascii=False).encode("utf-8") + b"\n")


def serve(listener: socket.socket, flatpak: Flatpak | None = None) -> None:
    """Atiende peticiones de una en una hasta que pasan IDLE_SECONDS sin ninguna."""
    flatpak = flatpak or Flatpak()
    listener.settimeout(IDLE_SECONDS)
    while True:
        try:
            conn, _ = listener.accept()
        except TimeoutError:
            return
        _serve_one(conn, flatpak)


def listener_from_systemd() -> socket.socket:
    """El socket que abre soia-instalador.socket (activación por socket, fd 3)."""
    if os.environ.get("LISTEN_PID") != str(os.getpid()) or os.environ.get("LISTEN_FDS") != "1":
        raise InstallerError("soia-instalador se arranca desde soia-instalador.socket.")
    return socket.socket(socket.AF_UNIX, socket.SOCK_STREAM, fileno=3)


# --- Cliente (lo usa la herramienta install_app, desde el agente) ---------------------------


def request(
    message: dict[str, object], path: Path = SOCKET, timeout: float = 120
) -> dict[str, object]:
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(str(path))
            sock.sendall(json.dumps(message, ensure_ascii=False).encode("utf-8") + b"\n")
            data = b""
            while not data.endswith(b"\n"):
                chunk = sock.recv(65536)
                if not chunk:
                    break
                data += chunk
    except OSError as exc:
        raise InstallerError(
            "El instalador de aplicaciones no responde (¿está la IA apagada?)."
        ) from exc
    reply = json.loads(data or b"{}")
    if not isinstance(reply, dict):
        raise InstallerError("Respuesta no válida del instalador.")
    if reply.get("error"):
        raise InstallerError(str(reply["error"]))
    return reply
