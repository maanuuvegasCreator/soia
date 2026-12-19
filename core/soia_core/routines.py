"""Rutinas del asistente (f6-automatizaciones): «cada viernes a las 18:00, limpia Descargas».

Una rutina es una llamada fija a una herramienta del catálogo (con sus argumentos ya
validados) y cuándo repetirla. Siempre:
- **con permiso**: solo se crea si la persona confirma la propuesta (`create_routine`, nivel
  `usuario`, que se puede deshacer);
- **con las mismas reglas**: solo herramientas de nivel `usuario`, reversibles y sin red. Cada
  ejecución pasa por el ejecutor: instantánea en el historial antes de actuar y «Deshacer»;
- **local, visible y borrable**: `$XDG_STATE_HOME/soia/rutinas.json` (0600, carpeta 0700).

Las ejecuta el propio agente (sin red, `Scheduler`), que mira cada minuto qué toca. Si el
equipo estaba apagado a la hora prevista, la rutina se hace una sola vez al volver.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import threading
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timedelta
from pathlib import Path

from .catalog import Catalog
from .manifest import Permission, validate_arguments

MAX_ROUTINES = 20
FREQUENCIES = ("diaria", "semanal", "mensual")
WEEKDAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
TIME = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
# Herramientas que no tienen sentido (o no deben) repetirse solas.
NOT_ALLOWED = frozenset(
    {
        "create_routine",
        "delete_routine",
        "remember_preference",
        "remember_expression",
        "add_search_folder",
        "remove_search_folder",
    }
)


def default_path() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "soia" / "rutinas.json"


class RoutineError(Exception):
    """La rutina no es válida o no se puede guardar (mensaje para la persona, en español)."""


@dataclass
class Routine:
    id: str
    nombre: str
    herramienta: str
    argumentos: dict[str, object]
    frecuencia: str  # diaria | semanal | mensual
    dia: int | None  # semanal: 1 (lunes) a 7; mensual: 1 a 28; diaria: None
    hora: str  # HH:MM, hora local
    creada: str  # ISO, hora local
    ultima: str | None = None  # última vez que se intentó (ISO, hora local)
    pausada: bool = False  # en pausa no se ejecuta (f6-rutinas-mejoras)

    def when(self) -> str:
        """Cuándo se repite, en palabras: «cada viernes a las 18:00»."""
        if self.frecuencia == "semanal" and self.dia:
            return f"cada {WEEKDAYS[self.dia - 1]} a las {self.hora}"
        if self.frecuencia == "mensual" and self.dia:
            return f"el día {self.dia} de cada mes a las {self.hora}"
        return f"cada día a las {self.hora}"


def _now() -> datetime:
    return datetime.now().replace(second=0, microsecond=0)


def schedule(
    frequency: str, weekday: str | None, month_day: int | None, hour: str
) -> tuple[str, int | None, str]:
    """Valida cuándo se repite y lo deja normalizado: (frecuencia, día, HH:MM)."""
    if frequency not in FREQUENCIES:
        raise RoutineError(f"La frecuencia tiene que ser {', '.join(FREQUENCIES)}.")
    match = TIME.match(hour.strip())
    if not match:
        raise RoutineError(f"«{hour}» no es una hora (usa HH:MM, por ejemplo 18:00).")
    hhmm = f"{int(match.group(1)):02d}:{match.group(2)}"
    if frequency == "semanal":
        if weekday is None or weekday.strip().lower() not in WEEKDAYS:
            raise RoutineError("Para una rutina semanal hace falta el día de la semana.")
        return frequency, WEEKDAYS.index(weekday.strip().lower()) + 1, hhmm
    if frequency == "mensual":
        if month_day is None or not 1 <= month_day <= 28:
            raise RoutineError("Para una rutina mensual hace falta un día del 1 al 28.")
        return frequency, month_day, hhmm
    return frequency, None, hhmm


def next_run(routine: Routine, after: datetime) -> datetime:
    """La primera vez que toca estrictamente después de `after` (hora local)."""
    hour, minute = (int(x) for x in routine.hora.split(":"))
    candidate = after.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if routine.frecuencia == "diaria":
        return candidate if candidate > after else candidate + timedelta(days=1)
    if routine.frecuencia == "semanal":
        assert routine.dia is not None
        candidate += timedelta(days=(routine.dia - 1 - candidate.weekday()) % 7)
        return candidate if candidate > after else candidate + timedelta(days=7)
    assert routine.dia is not None
    candidate = candidate.replace(day=routine.dia)
    if candidate > after:
        return candidate
    year, month = (after.year + 1, 1) if after.month == 12 else (after.year, after.month + 1)
    return candidate.replace(year=year, month=month)


def is_due(routine: Routine, now: datetime) -> bool:
    if routine.pausada:
        return False
    since = datetime.fromisoformat(routine.ultima or routine.creada)
    return next_run(routine, since) <= now


def check_call(catalog: Catalog, tool_name: str, arguments: Mapping[str, object]) -> None:
    """Que la herramienta pueda ir en una rutina y sus argumentos cumplan el manifiesto."""
    tool = catalog.get(tool_name)
    if tool is None:
        raise RoutineError(f"No hay ninguna herramienta «{tool_name}».")
    manifest = tool.manifest
    if (
        tool_name in NOT_ALLOWED
        or manifest.permission is not Permission.USER
        or not manifest.reversible
        or manifest.network
    ):
        raise RoutineError(
            f"«{tool_name}» no puede ir en una rutina: solo cambios de tu usuario que se "
            "puedan deshacer y sin internet."
        )
    errors = validate_arguments(manifest, dict(arguments))
    if errors:
        raise RoutineError("Argumentos no válidos: " + "; ".join(errors))


class Routines:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_path()
        self._lock = threading.Lock()

    def _read(self) -> list[Routine]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError) as exc:
            raise RoutineError(f"No se pueden leer las rutinas ({exc}).") from exc
        names = {f.name for f in fields(Routine)}
        try:
            return [Routine(**{k: v for k, v in item.items() if k in names}) for item in raw]
        except (TypeError, AttributeError) as exc:
            raise RoutineError("Las rutinas no tienen el formato esperado.") from exc

    def _write(self, routines: list[Routine]) -> None:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = self.path.with_name(f".{self.path.name}.{os.getpid()}.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps([asdict(r) for r in routines], ensure_ascii=False))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.path)

    def add(self, routine: Routine) -> Routine:
        with self._lock:
            routines = self._read()
            if any(r.nombre.casefold() == routine.nombre.casefold() for r in routines):
                raise RoutineError(f"Ya hay una rutina que se llama «{routine.nombre}».")
            if len(routines) >= MAX_ROUTINES:
                raise RoutineError(f"Ya hay {MAX_ROUTINES} rutinas: borra alguna antes.")
            routines.append(routine)
            self._write(routines)
        return routine

    def new(
        self,
        name: str,
        tool: str,
        arguments: Mapping[str, object],
        when: tuple[str, int | None, str],
    ) -> Routine:
        """Una rutina nueva (sin guardar): empieza a contar desde ahora."""
        name = " ".join(name.split())[:80]
        if not name:
            raise RoutineError("La rutina necesita un nombre.")
        frequency, day, hour = when
        return Routine(
            secrets.token_hex(6),
            name,
            tool,
            dict(arguments),
            frequency,
            day,
            hour,
            _now().isoformat(),
        )

    def remove(self, routine_id: str) -> Routine | None:
        with self._lock:
            routines = self._read()
            found = next((r for r in routines if r.id == routine_id), None)
            if found is not None:
                self._write([r for r in routines if r.id != routine_id])
            return found

    def find(self, text: str) -> Routine | None:
        """Por id o por nombre (sin distinguir mayúsculas)."""
        wanted = " ".join(text.split()).casefold()
        return next(
            (r for r in self.items() if r.id == text or r.nombre.casefold() == wanted), None
        )

    def mark_run(self, routine_id: str, when: datetime) -> None:
        with self._lock:
            routines = self._read()
            for routine in routines:
                if routine.id == routine_id:
                    routine.ultima = when.isoformat()
            self._write(routines)

    def set_paused(self, routine_id: str, paused: bool, now: datetime | None = None) -> Routine:
        """Pausa o reactiva. Al reactivar se cuenta desde ahora: lo que tocó durante la pausa
        no se recupera (la persona la pausó para que no se hiciera)."""
        with self._lock:
            routines = self._read()
            found = next((r for r in routines if r.id == routine_id), None)
            if found is None:
                raise RoutineError("Esa rutina ya no existe.")
            if found.pausada and not paused:
                found.ultima = (now or _now()).isoformat()
            found.pausada = paused
            self._write(routines)
            return found

    def items(self) -> list[Routine]:
        with self._lock:
            return self._read()

    def due(self, now: datetime | None = None) -> list[Routine]:
        now = now or _now()
        return [r for r in self.items() if is_due(r, now)]

    def public(self) -> list[dict[str, object]]:
        out: list[dict[str, object]] = []
        for routine in self.items():
            data: dict[str, object] = asdict(routine)
            data["cuando"] = routine.when()
            data["proxima"] = (
                None
                if routine.pausada
                else next_run(
                    routine, datetime.fromisoformat(routine.ultima or routine.creada)
                ).isoformat()
            )
            out.append(data)
        return out


def from_dict(data: Mapping[str, object]) -> Routine:
    """Para deshacer un borrado: la rutina tal como estaba."""
    names = {f.name for f in fields(Routine)}
    try:
        return Routine(**{k: v for k, v in data.items() if k in names})  # type: ignore[arg-type]
    except TypeError as exc:
        raise RoutineError("No se puede recuperar la rutina.") from exc
