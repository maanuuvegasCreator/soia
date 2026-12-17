"""El daemon del agente: escucha a la interfaz en un socket Unix de la sesión del usuario.

Protocolo (una línea JSON por petición y por respuesta, UTF-8):

    → {"peticion": "¿Por qué va lento?"}
    ← {"respuesta": "...", "acciones": [...], "pendiente": {...} | null, "error": null}

El socket está en `$XDG_RUNTIME_DIR/soia/agente.sock` (carpeta 0700: solo el usuario). El
servicio (`soia-agente.service`, de usuario) va sin red: solo AF_UNIX.
"""

from __future__ import annotations

import json
import os
import socket
import socketserver
import sys
import threading
from pathlib import Path

from .agent import Agent, Reply

MAX_REQUEST = 16_000  # bytes por petición


def default_socket() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(runtime) / "soia" / "agente.sock"


def answer(agent: Agent, line: bytes) -> dict[str, object]:
    """Atiende una línea del protocolo. Nunca lanza: siempre devuelve una respuesta."""
    if len(line) > MAX_REQUEST:
        return Reply("La petición es demasiado larga.", error="peticion demasiado larga").to_dict()
    try:
        data = json.loads(line)
        request = data["peticion"]
        if not isinstance(request, str) or not request.strip():
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return Reply("No he entendido la petición.", error="formato no válido").to_dict()
    return agent.handle(request.strip()).to_dict()


if sys.platform != "win32":  # SOIA es Linux; en Windows (desarrollo) no hay sockets Unix

    class _Handler(socketserver.StreamRequestHandler):
        server: _Server

        def handle(self) -> None:
            line = self.rfile.readline(MAX_REQUEST + 1)
            if not line:
                return
            with self.server.lock:  # una petición al modelo cada vez
                reply = answer(self.server.agent, line)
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
        server.serve_forever()


def ask(path: Path, request: str, timeout: float = 180.0) -> dict[str, object]:
    """Cliente: envía una petición al daemon y devuelve su respuesta (para pruebas y la UI)."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        sock.connect(str(path))
        sock.sendall((json.dumps({"peticion": request}, ensure_ascii=False) + "\n").encode())
        data = b""
        while not data.endswith(b"\n"):
            chunk = sock.recv(65536)
            if not chunk:
                break
            data += chunk
    result: dict[str, object] = json.loads(data)
    return result
