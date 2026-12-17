"""Automatizaciones locales del asistente (f6-automatizaciones).

Permite definir rutinas manuales, diarias o semanales que ejecutan únicamente herramientas del
catálogo cerrado (`tools/`). Reglas de seguridad y privacidad:
- **Local y privado:** `$XDG_STATE_HOME/soia/automatizaciones.json` (0600, carpeta 0700).
- **Sin comandos libres:** solo herramientas válidas del catálogo con argumentos validados
  contra su `manifest.toml` (principio 3).
- **Seguras y reversibles:** solo herramientas de nivel `leer` o `usuario` reversibles. Nunca
  herramientas de nivel `sistema` sin supervisión ni la propia `create_automation`.
- **Reversibles en el historial:** cada ejecución que cambia algo pasa por `History` guardando
  su `undo_data`, para poder deshacerla con un clic (principio 4).
"""

from __future__ import annotations

import json
import os
import re
import secrets
import threading
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from .manifest import Manifest, Permission, validate_arguments

MAX_AUTOMATIONS = 50
MAX_NAME = 100
FREQUENCIES = ("manual", "diaria", "semanal")
WEEKDAYS = (
    "lunes",
    "martes",
    "miercoles",
    "jueves",
    "viernes",
    "sabado",
    "domingo",
)
WEEKDAY_LABELS = {
    "lunes": "lunes",
    "martes": "martes",
    "miercoles": "miércoles",
    "jueves": "jueves",
    "viernes": "viernes",
    "sabado": "sábado",
    "domingo": "domingo",
}
TIME_PATTERN = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
DISALLOWED_TOOLS = frozenset({"create_automation"})


def default_path() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "soia" / "automatizaciones.json"


class AutomationStoreError(Exception):
    """Las automatizaciones no se pueden leer o escribir."""


def check_manifest_automatable(manifest: Manifest) -> None:
    """Comprueba que una herramienta del catálogo puede usarse en una automatización."""
    if manifest.name in DISALLOWED_TOOLS:
        raise ValueError(f"la herramienta «{manifest.name}» no se puede automatizar")
    if manifest.permission is Permission.SYSTEM:
        raise ValueError(
            f"la herramienta «{manifest.name}» es de nivel sistema y no puede ejecutarse "
            "automáticamente sin confirmación en el momento"
        )
    if manifest.permission is Permission.USER and not manifest.reversible:
        raise ValueError(f"la herramienta «{manifest.name}» no es reversible")


def validate_schedule(
    frequency: str, day: str | None = None, time_of_day: str | None = None
) -> tuple[str, str | None, str | None]:
    """Valida y normaliza la programación (manual | diaria | semanal)."""
    freq = frequency.strip().lower()
    if freq not in FREQUENCIES:
        raise ValueError(f"frecuencia no válida «{frequency}» (usa manual, diaria o semanal)")
    clean_day = day.strip().lower() if isinstance(day, str) and day.strip() else None
    clean_time = (
        time_of_day.strip() if isinstance(time_of_day, str) and time_of_day.strip() else None
    )
    if freq == "manual":
        return freq, None, None
    match = TIME_PATTERN.match(clean_time) if clean_time is not None else None
    if match is None:
        raise ValueError("la hora es obligatoria y debe ir en formato HH:MM (de 00:00 a 23:59)")
    clean_time = f"{int(match.group(1)):02d}:{match.group(2)}"
    if freq == "diaria":
        return freq, None, clean_time
    if clean_day is None or clean_day not in WEEKDAYS:
        raise ValueError(
            "el día de la semana es obligatorio para rutinas semanales "
            "(lunes, martes, miercoles, jueves, viernes, sabado o domingo)"
        )
    return freq, clean_day, clean_time


def schedule_text(frequency: str, day: str | None, time_of_day: str | None) -> str:
    """Descripción legible de cuándo se ejecuta la rutina, en español."""
    if frequency == "manual":
        return "Manual"
    if frequency == "diaria":
        return f"Todos los días a las {time_of_day}"
    label = WEEKDAY_LABELS.get(day or "", day or "")
    return f"Cada {label} a las {time_of_day}"


@dataclass
class Automation:
    id: str
    nombre: str
    herramienta: str
    argumentos: dict[str, object]
    frecuencia: str
    dia: str | None
    hora: str | None
    activa: bool
    creada: str
    ultima_ejecucion: str | None = None
    ultimo_resultado: str | None = None
    ultimo_error: str | None = None

    def public(self) -> dict[str, object]:
        data = asdict(self)
        data["cuando"] = schedule_text(self.frecuencia, self.dia, self.hora)
        return data


def is_due(automation: Automation, now: datetime) -> bool:
    """Devuelve True si la rutina debe ejecutarse en el instante `now` (hora local)."""
    if not automation.activa or automation.frecuencia == "manual":
        return False
    if automation.hora is None:
        return False
    if automation.frecuencia == "semanal" and (
        automation.dia is None or WEEKDAYS[now.weekday()] != automation.dia
    ):
        return False
    if now.strftime("%H:%M") != automation.hora:
        return False
    if automation.ultima_ejecucion is not None:
        try:
            last = datetime.fromisoformat(automation.ultima_ejecucion)
        except ValueError:
            last = None
        if last is not None:
            if last.tzinfo is not None and now.tzinfo is not None:
                last = last.astimezone(now.tzinfo)
            if last.strftime("%Y-%m-%d %H:%M") == now.strftime("%Y-%m-%d %H:%M"):
                return False
    return True


class Automations:
    """Almacén local de automatizaciones (JSON 0600, escritura atómica)."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_path()
        self._lock = threading.Lock()

    def _read(self) -> list[Automation]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError) as exc:
            raise AutomationStoreError(
                f"no se pueden leer las automatizaciones ({exc})."
            ) from exc
        if not isinstance(raw, list):
            raise AutomationStoreError("las automatizaciones no tienen el formato esperado.")
        try:
            return [Automation(**item) for item in raw]
        except TypeError as exc:
            raise AutomationStoreError(
                "las automatizaciones no tienen el formato esperado."
            ) from exc

    def _write(self, items: list[Automation]) -> None:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = self.path.with_name(f".{self.path.name}.{os.getpid()}.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps([asdict(i) for i in items], ensure_ascii=False))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.path)

    def add(
        self,
        *,
        name: str,
        tool: str,
        arguments: Mapping[str, object],
        frequency: str,
        day: str | None = None,
        time_of_day: str | None = None,
        manifest: Manifest | None = None,
    ) -> Automation:
        clean_name = " ".join(name.split())[:MAX_NAME]
        if not clean_name:
            raise ValueError("el nombre de la automatización no puede estar vacío")
        clean_tool = tool.strip()
        if not clean_tool:
            raise ValueError("falta indicar la herramienta")
        args_dict = dict(arguments)
        if manifest is not None:
            check_manifest_automatable(manifest)
            errors = validate_arguments(manifest, args_dict)
            if errors:
                raise ValueError("; ".join(errors))
        elif clean_tool in DISALLOWED_TOOLS:
            raise ValueError(f"la herramienta «{clean_tool}» no se puede automatizar")
        freq, clean_day, clean_time = validate_schedule(frequency, day, time_of_day)
        item = Automation(
            id=secrets.token_hex(6),
            nombre=clean_name,
            herramienta=clean_tool,
            argumentos=args_dict,
            frecuencia=freq,
            dia=clean_day,
            hora=clean_time,
            activa=True,
            creada=datetime.now(UTC).isoformat(timespec="seconds"),
        )
        with self._lock:
            items = self._read()
            if len(items) >= MAX_AUTOMATIONS:
                raise ValueError(
                    f"ya hay {MAX_AUTOMATIONS} automatizaciones; borra alguna antes de añadir más"
                )
            items.append(item)
            self._write(items)
        return item

    def items(self) -> list[Automation]:
        with self._lock:
            return self._read()

    def get(self, automation_id: str) -> Automation:
        with self._lock:
            for item in self._read():
                if item.id == automation_id:
                    return item
        raise AutomationStoreError("esa automatización no existe (o ya se borró).")

    def set_active(self, automation_id: str, active: bool) -> Automation:
        with self._lock:
            items = self._read()
            for item in items:
                if item.id == automation_id:
                    item.activa = active
                    self._write(items)
                    return item
        raise AutomationStoreError("esa automatización no existe (o ya se borró).")

    def record_run(
        self,
        automation_id: str,
        when: datetime,
        summary: str | None = None,
        error: str | None = None,
    ) -> Automation:
        with self._lock:
            items = self._read()
            for item in items:
                if item.id == automation_id:
                    item.ultima_ejecucion = when.isoformat(timespec="seconds")
                    item.ultimo_resultado = summary
                    item.ultimo_error = error
                    self._write(items)
                    return item
        raise AutomationStoreError("esa automatización no existe (o ya se borró).")

    def remove(self, automation_id: str) -> bool:
        with self._lock:
            items = self._read()
            kept = [i for i in items if i.id != automation_id]
            if len(kept) == len(items):
                return False
            self._write(kept)
            return True

    def clear(self) -> None:
        with self._lock:
            self.path.unlink(missing_ok=True)
