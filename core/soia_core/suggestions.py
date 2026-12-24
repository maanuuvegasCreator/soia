"""Sugerencias aprendidas del uso (f6-sugerencias-uso, decisión 33, capa 3; decisión 49).

«Los viernes sueles limpiar Descargas: ¿lo convierto en una rutina?». Se calculan en el
equipo, cada vez que se piden, a partir del historial de acciones (`history.py`):

- solo cuenta lo que la persona pidió y confirmó a mano (no lo que hicieron las rutinas) y
  que sigue hecho (lo deshecho no cuenta: no lo quería);
- solo se sugiere lo que puede ir en una rutina (mismas reglas que `routines.check_call`:
  nivel `usuario`, reversible y sin red) y que no es ya una rutina;
- **propone, no actúa**: aceptar una sugerencia solo prepara la propuesta normal de
  `create_routine`, que la persona confirma («Hacerlo») o no;
- se pueden apagar y descartar una a una. Lo aprendido *es* el historial: borrar el
  historial lo borra. Aparte solo se guarda si están activadas y cuáles se descartaron,
  en `$XDG_STATE_HOME/soia/sugerencias.json` (0600, carpeta 0700).
"""

from __future__ import annotations

import hashlib
import json
import os
import statistics
import threading
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo
from pathlib import Path

from .catalog import Catalog
from .history import Entry, State
from .routines import WEEKDAYS, Routine, RoutineError, check_call

WINDOW = timedelta(weeks=8)  # solo se mira lo reciente: los hábitos cambian
WEEKLY_MIN_WEEKS = 3  # el mismo día de la semana en 3 semanas distintas
DAILY_WINDOW = timedelta(days=14)
DAILY_MIN_DAYS = 7  # 7 días distintos en las últimas 2 semanas
MAX_SUGGESTIONS = 3
MAX_DISMISSED = 200

# Nombre de la rutina que se propone, a partir de la herramienta y sus argumentos. Si la
# herramienta no está aquí, se usa su nombre.
NAMES = {
    "clean_downloads": "Limpiar Descargas",
    "color_scheme": "Poner el tema {modo}",
    "wallpaper": "Poner el fondo {fondo}",
    "power_profile": "Poner el modo de energía {perfil}",
    "device_mode": "Poner el modo {modo}",
}


def routine_name(tool: str, arguments: Mapping[str, object]) -> str:
    template = NAMES.get(tool)
    if template is None:
        return tool
    try:
        return template.format(**{k: str(v) for k, v in arguments.items()})
    except (KeyError, IndexError, ValueError):
        return template.split(" {")[0]


def default_path() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "soia" / "sugerencias.json"


class SuggestionError(Exception):
    """No se pueden leer o guardar los ajustes de las sugerencias (mensaje en español)."""


@dataclass(frozen=True)
class Suggestion:
    id: str
    nombre: str
    herramienta: str
    argumentos: dict[str, object]
    frecuencia: str  # diaria | semanal
    dia: int | None  # semanal: 1 (lunes) a 7
    hora: str  # HH:MM, hora local
    veces: int

    def when(self) -> str:
        if self.frecuencia == "semanal" and self.dia:
            return f"cada {WEEKDAYS[self.dia - 1]} a las {self.hora}"
        return f"cada día a las {self.hora}"

    def text(self) -> str:
        """Lo que ve la persona: qué ha visto el asistente y qué propone."""
        if self.frecuencia == "semanal" and self.dia:
            habit = f"Los {_plural(WEEKDAYS[self.dia - 1])} sueles pedirme «{self.nombre}»"
        else:
            habit = f"Casi todos los días me pides «{self.nombre}»"
        return f"{habit}. ¿Lo hago yo solo, {self.when()}?"

    def routine_arguments(self) -> dict[str, object]:
        """Los argumentos de `create_routine` para esta sugerencia."""
        args: dict[str, object] = {
            "nombre": self.nombre,
            "herramienta": self.herramienta,
            "argumentos": dict(self.argumentos),
            "cada": WEEKDAYS[self.dia - 1] if self.dia else "día",
            "hora": self.hora,
        }
        return args

    def public(self) -> dict[str, object]:
        return {
            "id": self.id,
            "texto": self.text(),
            "nombre": self.nombre,
            "herramienta": self.herramienta,
            "argumentos": self.argumentos,
            "cuando": self.when(),
            "veces": self.veces,
        }


def _plural(weekday: str) -> str:
    # «los sábados», «los domingos»; de lunes a viernes no cambia.
    return weekday + "s" if weekday in ("sábado", "domingo") else weekday


def _key(tool: str, arguments: Mapping[str, object]) -> str:
    return json.dumps([tool, arguments], ensure_ascii=False, sort_keys=True)


def _typical_time(times: Iterable[datetime]) -> str:
    """La hora típica (mediana), redondeada al cuarto de hora: «18:00», «09:15»."""
    minutes = statistics.median_low(t.hour * 60 + t.minute for t in times)
    minutes = min(round(minutes / 15) * 15, 23 * 60 + 45)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _id(tool: str, arguments: Mapping[str, object], frequency: str, day: int | None) -> str:
    raw = f"{_key(tool, arguments)}|{frequency}|{day}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def find(
    entries: Iterable[Entry],
    catalog: Catalog,
    routines: Iterable[Routine],
    now: datetime,
    dismissed: Iterable[str] = (),
    tz: tzinfo | None = None,
) -> list[Suggestion]:
    """Las sugerencias que salen del historial (`now` con zona horaria)."""
    taken = {_key(r.herramienta, r.argumentos) for r in routines}
    skip = set(dismissed)
    groups: dict[str, list[tuple[datetime, Entry]]] = defaultdict(list)
    for entry in entries:
        if entry.state is not State.DONE or entry.origen is not None:
            continue
        try:
            when = datetime.fromisoformat(entry.fecha).astimezone(tz)
        except (ValueError, TypeError):
            continue
        if not now - WINDOW <= when <= now:
            continue
        key = _key(entry.herramienta, entry.argumentos)
        if key in taken:
            continue
        groups[key].append((when, entry))

    found: list[Suggestion] = []
    for items in groups.values():
        entry = items[0][1]
        try:
            check_call(catalog, entry.herramienta, entry.argumentos)
        except RoutineError:
            continue
        suggestion = _daily(items, now) or _weekly(items)
        if suggestion is not None and suggestion.id not in skip:
            found.append(suggestion)
    found.sort(key=lambda s: (-s.veces, s.nombre))
    return found[:MAX_SUGGESTIONS]


def _make(items: list[tuple[datetime, Entry]], frequency: str, day: int | None) -> Suggestion:
    entry = items[0][1]
    return Suggestion(
        id=_id(entry.herramienta, entry.argumentos, frequency, day),
        nombre=routine_name(entry.herramienta, entry.argumentos),
        herramienta=entry.herramienta,
        argumentos=dict(entry.argumentos),
        frecuencia=frequency,
        dia=day,
        hora=_typical_time(when for when, _ in items),
        veces=len(items),
    )


def _daily(items: list[tuple[datetime, Entry]], now: datetime) -> Suggestion | None:
    recent = [(w, e) for w, e in items if w >= now - DAILY_WINDOW]
    if len({w.date() for w, _ in recent}) < DAILY_MIN_DAYS:
        return None
    return _make(recent, "diaria", None)


def _weekly(items: list[tuple[datetime, Entry]]) -> Suggestion | None:
    by_day: dict[int, list[tuple[datetime, Entry]]] = defaultdict(list)
    for when, entry in items:
        by_day[when.isoweekday()].append((when, entry))
    best: tuple[int, int] | None = None  # (semanas distintas, día)
    for day, day_items in by_day.items():
        weeks = len({w.isocalendar()[:2] for w, _ in day_items})
        if weeks >= WEEKLY_MIN_WEEKS and (best is None or (weeks, -day) > (best[0], -best[1])):
            best = (weeks, day)
    if best is None:
        return None
    return _make(by_day[best[1]], "semanal", best[1])


class Settings:
    """Si se sugieren rutinas, si se ofrece recordar lo que la persona cuenta de sí (`acquaint`) y
    qué ha descartado o ya se le ha ofrecido."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_path()
        self._lock = threading.Lock()

    def _read(self) -> dict[str, object]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"activadas": True, "recordar": True, "descartadas": []}
        except (OSError, ValueError) as exc:
            raise SuggestionError(f"No se pueden leer los ajustes ({exc}).") from exc
        if not isinstance(raw, dict):
            raise SuggestionError("Los ajustes de las sugerencias no tienen el formato esperado.")
        dismissed = raw.get("descartadas")
        return {
            "activadas": raw.get("activadas") is not False,
            "recordar": raw.get("recordar") is not False,
            "descartadas": [str(i) for i in dismissed] if isinstance(dismissed, list) else [],
        }

    def _write(self, data: Mapping[str, object]) -> None:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = self.path.with_name(f".{self.path.name}.{os.getpid()}.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(data, ensure_ascii=False))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.path)

    @property
    def enabled(self) -> bool:
        with self._lock:
            return self._read()["activadas"] is True

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            data = self._read()
            data["activadas"] = enabled
            self._write(data)

    @property
    def offers_memories(self) -> bool:
        with self._lock:
            return self._read()["recordar"] is True

    def set_offers_memories(self, offers: bool) -> None:
        with self._lock:
            data = self._read()
            data["recordar"] = offers
            self._write(data)

    def forget_offers(self, prefix: str) -> None:
        """Quita las huellas de lo ofrecido que empiezan así."""
        with self._lock:
            data = self._read()
            dismissed = data["descartadas"]
            assert isinstance(dismissed, list)
            data["descartadas"] = [i for i in dismissed if not i.startswith(prefix)]
            self._write(data)

    def dismissed(self) -> list[str]:
        with self._lock:
            value = self._read()["descartadas"]
            return list(value) if isinstance(value, list) else []

    def dismiss(self, suggestion_id: str) -> None:
        with self._lock:
            data = self._read()
            dismissed = data["descartadas"]
            assert isinstance(dismissed, list)
            if suggestion_id not in dismissed:
                dismissed.append(suggestion_id)
            data["descartadas"] = dismissed[-MAX_DISMISSED:]
            self._write(data)
