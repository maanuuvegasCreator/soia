"""Recordatorios (f10-recordatorios, decisión 70): «recuérdame a las 6 llamar al médico».

Un recordatorio solo es un texto y cuándo enseñarlo: a su hora sale un aviso en el escritorio, y
no hace nada más. Una sola vez, o cada día, semana o mes. Como las rutinas:
- solo se crean si la persona acepta la propuesta (`create_reminder`), y se pueden deshacer;
- son locales, visibles y borrables: `$XDG_STATE_HOME/soia/recordatorios.json` (0600);
- los mira el agente cada minuto (`daemon.Scheduler`), sin red y sin despertar al modelo.

Van en un archivo aparte de las rutinas para que una versión anterior del sistema, si la persona
vuelve a ella, no se encuentre con algo que no conoce.
"""

from __future__ import annotations

import json
import secrets
import threading
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timedelta
from pathlib import Path

from .routines import default_path as routines_path
from .routines import next_time, repeat_text, write_private
from .when import When, day_text

MAX_REMINDERS = 50
LATE = timedelta(minutes=5)  # más tarde que esto, el aviso dice para cuándo era


class ReminderError(Exception):
    """El recordatorio no es válido o no se puede guardar (mensaje en español)."""


@dataclass
class Reminder:
    id: str
    texto: str
    toca: str  # la próxima vez (ISO, hora local)
    frecuencia: str | None = None  # diaria | semanal | mensual; None: una sola vez
    dia: int | None = None  # como en las rutinas
    hora: str = ""  # HH:MM

    @property
    def moment(self) -> datetime:
        return datetime.fromisoformat(self.toca)

    def when(self, now: datetime | None = None) -> str:
        if self.frecuencia:
            return repeat_text(self.frecuencia, self.dia, self.hora)
        return day_text(self.moment, now or datetime.now())


def new(text: str, when: When) -> Reminder:
    """Un recordatorio nuevo, sin guardar."""
    clean = " ".join(text.split())
    if not clean:
        raise ReminderError("falta decir qué hay que recordar")
    return Reminder(
        secrets.token_hex(6), clean, when.moment.isoformat(), when.frequency, when.day, when.hour
    )


def from_dict(data: Mapping[str, object]) -> Reminder:
    names = {f.name for f in fields(Reminder)}
    try:
        found = Reminder(**{k: v for k, v in data.items() if k in names})  # type: ignore[arg-type]
        _ = found.moment
        return found
    except (TypeError, ValueError) as exc:
        raise ReminderError("los recordatorios no tienen el formato esperado") from exc


class Reminders:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or routines_path().with_name("recordatorios.json")
        self._lock = threading.Lock()

    def _read(self) -> list[Reminder]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError) as exc:
            raise ReminderError(f"no se pueden leer los recordatorios ({exc})") from exc
        if not isinstance(raw, list) or not all(isinstance(item, dict) for item in raw):
            raise ReminderError("los recordatorios no tienen el formato esperado")
        return [from_dict(item) for item in raw]

    def _write(self, reminders: list[Reminder]) -> None:
        write_private(self.path, [asdict(r) for r in reminders])

    def items(self) -> list[Reminder]:
        """Por orden: primero el que antes toca."""
        with self._lock:
            return sorted(self._read(), key=lambda r: r.toca)

    def add(self, reminder: Reminder) -> Reminder:
        with self._lock:
            found = self._read()
            if len(found) >= MAX_REMINDERS:
                raise ReminderError(f"ya hay {MAX_REMINDERS} recordatorios: quita alguno antes")
            self._write([*found, reminder])
        return reminder

    def remove(self, reminder_id: str) -> Reminder | None:
        with self._lock:
            found = self._read()
            gone = next((r for r in found if r.id == reminder_id), None)
            if gone is not None:
                self._write([r for r in found if r.id != reminder_id])
            return gone

    def due(self, now: datetime) -> list[Reminder]:
        return [r for r in self.items() if r.moment <= now]

    def shown(self, reminder_id: str, now: datetime) -> None:
        """Ya se ha avisado: el de una sola vez se quita; el que se repite espera al siguiente.
        Lo que tocó con el equipo apagado se avisa una vez, no una por cada día perdido."""
        with self._lock:
            kept = []
            for reminder in self._read():
                if reminder.id == reminder_id:
                    if not reminder.frecuencia:
                        continue
                    following = next_time(reminder.frecuencia, reminder.dia, reminder.hora, now)
                    reminder.toca = following.isoformat()
                kept.append(reminder)
            self._write(kept)

    def public(self) -> list[dict[str, object]]:
        """Para la app, con los mismos nombres que las rutinas."""
        return [
            {"id": r.id, "nombre": r.texto, "cuando": r.when(), "proxima": r.toca}
            for r in self.items()
        ]


def notice(reminder: Reminder, now: datetime) -> tuple[str, str]:
    """El aviso: título y texto. Lo que hay que recordar va en el título, que es lo que se lee."""
    if now - reminder.moment > LATE:
        return reminder.texto, f"Recordatorio. Era para {day_text(reminder.moment, now)}."
    return reminder.texto, "Recordatorio"
