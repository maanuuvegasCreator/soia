"""Memoria de preferencias de la persona (f4-memoria-preferencias, decisión 33).

Lo que el asistente recuerda («prefiero el modo oscuro», «uso el equipo para editar vídeo»)
para adaptarse a cada persona, siempre:
- **local**: `$XDG_STATE_HOME/soia/memoria.json` (0600, carpeta 0700); nunca sale del equipo;
- **con permiso**: solo se guarda algo si la persona confirma la propuesta del asistente
  (herramienta `remember_preference`, nivel `usuario`, que se puede deshacer);
- **visible y borrable**: la app enseña la lista entera y deja olvidar cada cosa o todo.

Se añade al prompt de sistema en cada petición, así que el modelo no se reentrena: olvidar
algo es inmediato y completo.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

MAX_ITEMS = 50
MAX_TEXT = 200


def default_path() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "soia" / "memoria.json"


@dataclass
class Item:
    id: str
    texto: str
    fecha: str


class MemoryStoreError(Exception):
    """La memoria no se puede leer o escribir."""


class Memory:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_path()
        self._lock = threading.Lock()

    def _read(self) -> list[Item]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError) as exc:
            raise MemoryStoreError(f"no se puede leer la memoria ({exc}).") from exc
        try:
            return [Item(**item) for item in raw]
        except TypeError as exc:
            raise MemoryStoreError("la memoria no tiene el formato esperado.") from exc

    def _write(self, items: list[Item]) -> None:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = self.path.with_name(f".{self.path.name}.{os.getpid()}.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps([asdict(i) for i in items], ensure_ascii=False))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.path)

    def add(self, text: str) -> Item:
        text = " ".join(text.split())[:MAX_TEXT]
        if not text:
            raise ValueError("no hay nada que recordar")
        item = Item(secrets.token_hex(6), text, datetime.now(UTC).isoformat(timespec="seconds"))
        with self._lock:
            items = [i for i in self._read() if i.texto != text]
            items.append(item)
            if len(items) > MAX_ITEMS:
                raise ValueError(
                    f"ya recuerdo {MAX_ITEMS} cosas; olvida alguna desde la app antes de añadir más"
                )
            self._write(items)
        return item

    def remove(self, item_id: str) -> bool:
        with self._lock:
            items = self._read()
            kept = [i for i in items if i.id != item_id]
            if len(kept) == len(items):
                return False
            self._write(kept)
            return True

    def items(self) -> list[Item]:
        with self._lock:
            return self._read()

    def clear(self) -> None:
        with self._lock:
            self.path.unlink(missing_ok=True)

    def prompt_text(self) -> str:
        """Para el prompt de sistema. Vacío si no hay nada (o si la memoria no se puede leer)."""
        try:
            items = self.items()
        except MemoryStoreError:
            return ""
        return prompt_section([i.texto for i in items])


def prompt_section(texts: list[str]) -> str:
    """El trozo del prompt con lo recordado (también lo usa `evaluar` con memoria inventada)."""
    if not texts:
        return ""
    lines = "\n".join(f"- {t}" for t in texts)
    return f"\n\nLo que la persona te ha pedido que recuerdes (tenlo en cuenta):\n{lines}"
