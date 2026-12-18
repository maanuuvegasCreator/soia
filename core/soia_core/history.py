"""Historial de acciones del asistente (f4-historial, principio 4).

Cada cambio que hace el asistente queda anotado, con lo necesario para deshacerlo, en
`$XDG_STATE_HOME/soia/historial.json` (normalmente `~/.local/state/soia/`): solo lo lee el
usuario (0600, carpeta 0700), no sale nunca del equipo y se puede ver y borrar entero.

La anotación se escribe ANTES de actuar (estado `aplicando`, con la instantánea del estado
anterior); al terminar pasa a `hecho` o `fallo`. Así, si algo se interrumpe a medias, el
historial ya sabe cómo deshacerlo.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path

MAX_ENTRIES = 500  # las más antiguas se olvidan


def default_path() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "soia" / "historial.json"


class State(Enum):
    APPLYING = "aplicando"
    DONE = "hecho"
    FAILED = "fallo"
    UNDONE = "deshecho"


@dataclass
class Entry:
    id: str
    fecha: str
    herramienta: str
    argumentos: dict[str, object]
    resumen: str
    cambios: list[str]
    permiso: str
    reversible: bool
    deshacer: str
    estado: str = State.APPLYING.value
    resultado: dict[str, object] = field(default_factory=dict)
    error: str | None = None
    datos_deshacer: dict[str, object] | None = None
    fecha_deshecho: str | None = None
    origen: str | None = None  # «rutina: <nombre>» si lo hizo una rutina (f6-automatizaciones)

    @property
    def state(self) -> State:
        return State(self.estado)

    @property
    def can_undo(self) -> bool:
        return (
            self.reversible
            and self.datos_deshacer is not None
            and self.state in (State.DONE, State.FAILED, State.APPLYING)
        )

    def public(self) -> dict[str, object]:
        """Lo que se enseña al usuario (sin los datos internos para deshacer)."""
        data = asdict(self)
        data.pop("datos_deshacer")
        data["se_puede_deshacer"] = self.can_undo
        return data


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class HistoryError(Exception):
    """El historial no se puede leer o escribir, o la entrada no existe."""


class History:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_path()
        self._lock = threading.Lock()

    # --- lectura y escritura (archivo pequeño: se reescribe entero, de forma atómica) ---

    def _read(self) -> list[Entry]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError) as exc:
            raise HistoryError(f"no se puede leer el historial ({exc}).") from exc
        if not isinstance(raw, list):
            raise HistoryError("el historial no tiene el formato esperado.")
        try:
            return [Entry(**item) for item in raw]
        except TypeError as exc:
            raise HistoryError("el historial no tiene el formato esperado.") from exc

    def _write(self, entries: list[Entry]) -> None:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = self.path.with_name(f".{self.path.name}.{os.getpid()}.tmp")
        data = json.dumps([asdict(e) for e in entries[-MAX_ENTRIES:]], ensure_ascii=False)
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.path)

    def _update(self, entry_id: str, **changes: object) -> Entry:
        with self._lock:
            entries = self._read()
            for entry in entries:
                if entry.id == entry_id:
                    for key, value in changes.items():
                        setattr(entry, key, value)
                    self._write(entries)
                    return entry
        raise HistoryError(f"no hay ninguna acción {entry_id} en el historial.")

    # --- operaciones ---

    def start(
        self,
        *,
        tool: str,
        arguments: Mapping[str, object],
        summary: str,
        changes: tuple[str, ...],
        permission: str,
        reversible: bool,
        undo_text: str,
        undo_data: Mapping[str, object] | None,
        origin: str | None = None,
    ) -> Entry:
        """Anota una acción ANTES de hacerla, con la instantánea para deshacerla."""
        entry = Entry(
            id=secrets.token_hex(6),
            fecha=_now(),
            herramienta=tool,
            argumentos=dict(arguments),
            resumen=summary,
            cambios=list(changes),
            permiso=permission,
            reversible=reversible,
            deshacer=undo_text,
            datos_deshacer=dict(undo_data) if undo_data is not None else None,
            origen=origin,
        )
        with self._lock:
            entries = self._read()
            entries.append(entry)
            self._write(entries)
        return entry

    def finish(
        self, entry_id: str, result: Mapping[str, object], undo_data: Mapping[str, object] | None
    ) -> Entry:
        changes: dict[str, object] = {"estado": State.DONE.value, "resultado": dict(result)}
        if undo_data is not None:
            changes["datos_deshacer"] = dict(undo_data)
        return self._update(entry_id, **changes)

    def fail(self, entry_id: str, error: str) -> Entry:
        return self._update(entry_id, estado=State.FAILED.value, error=error)

    def mark_undone(self, entry_id: str) -> Entry:
        return self._update(entry_id, estado=State.UNDONE.value, fecha_deshecho=_now())

    def get(self, entry_id: str) -> Entry:
        with self._lock:
            for entry in self._read():
                if entry.id == entry_id:
                    return entry
        raise HistoryError(f"no hay ninguna acción {entry_id} en el historial.")

    def entries(self, limit: int = 50) -> list[Entry]:
        """Las más recientes primero."""
        with self._lock:
            return list(reversed(self._read()))[:limit]

    def clear(self) -> None:
        """Borra el historial entero (el usuario puede hacerlo cuando quiera)."""
        with self._lock:
            self.path.unlink(missing_ok=True)
