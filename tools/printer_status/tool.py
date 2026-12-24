"""printer_status: por qué no imprime y cómo arreglarlo (f10-impresoras). Solo lectura.

Pregunta a CUPS, el servicio de impresión, por su socket local (`lpstat` y `lpoptions`): el agente
no tiene red ni habla con la impresora. CUPS cuenta lo que supo de ella la última vez que le habló.
Si no hay ninguna añadida, mira además las que se anuncian en la red de casa (`lpstat -e`): lo mismo
que hace cualquier ventana de imprimir, a través de `avahi-daemon` (docs/conexiones.md).
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
from collections.abc import Mapping
from typing import NamedTuple

from soia_core.tool import Outcome, Plan

LPSTAT, LPOPTIONS = "/usr/bin/lpstat", "/usr/bin/lpoptions"
SETTINGS = "Preferencias del sistema → Impresoras"
PRINTER = re.compile(r"^printer (\S+) (is idle|now printing|disabled)", re.MULTILINE)
UNREACHABLE = re.compile(
    r"may not exist|unavailable|unreachable|not responding|[Uu]nable to (?:locate|connect)|offline"
)
MAX_SHOWN = 3  # impresoras que se cuentan; un equipo de casa tiene una o dos

# Los avisos de la impresora (RFC 8011, sin «-error», «-warning» ni «-report»), de más a menos
# urgente: qué le pasa y qué hacer. Solo se cuenta el primero que haya.
PROBLEMS: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("media-jam",), "tiene un atasco de papel", "Ábrela y saca el papel con cuidado."),
    (("media-empty", "media-needed"), "se ha quedado sin papel", "Ponle papel y seguirá sola."),
    (
        ("cover-open", "door-open", "interlock-open"),
        "tiene una tapa abierta",
        "Cierra bien todas las tapas y seguirá sola.",
    ),
    (
        ("marker-supply-empty", "toner-empty"),
        "se ha quedado sin tinta o sin tóner",
        "Cambia el cartucho.",
    ),
    (
        ("input-tray-missing",),
        "no tiene puesta la bandeja del papel",
        "Colócala y seguirá sola.",
    ),
    (
        ("offline", "shutdown", "timed-out", "connecting-to-device"),
        "no contesta",
        "Comprueba que está encendida y con el cable puesto o en la misma red que el ordenador.",
    ),
    (
        ("cups-missing-filter", "cups-insecure-filter"),
        "no tiene un controlador que funcione",
        f"Quítala y vuelve a añadirla en {SETTINGS}.",
    ),
    (
        ("paused",),
        "está en pausa, así que no imprime nada",
        f"Suele pasar después de un fallo. Se reanuda en {SETTINGS}.",
    ),
    (("media-low",), "tiene poco papel", ""),
    (("marker-supply-low", "toner-low"), "tiene poca tinta o poco tóner", ""),
)


class Printer(NamedTuple):
    id: str
    nombre: str
    estado: str  # libre | imprimiendo | parada
    avisos: tuple[str, ...]
    esperando: int  # documentos en su cola
    tinta: dict[str, int]  # de cada cartucho, en %


def _run(*order: str) -> str | None:
    """Lo que contesta, en inglés para poder leerlo; None si no hay servicio de impresión."""
    try:
        done = subprocess.run(
            order,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            env={**os.environ, "LC_ALL": "C.UTF-8", "LANGUAGE": ""},
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout


def _ink(options: str) -> dict[str, int]:
    """Los niveles que da la impresora, si los da: marker-names y marker-levels."""
    try:
        values = dict(o.split("=", 1) for o in shlex.split(options) if "=" in o)
    except ValueError:
        return {}
    levels = values.get("marker-levels", "").split(",")
    names = values.get("marker-names", "").split(",")
    if len(levels) != len(names):
        return {}
    return {
        name.strip(): int(level)
        for name, level in zip(names, levels, strict=True)
        if name.strip()
        and level.strip().isdigit()
        and int(level) <= 100  # los negativos son «no se sabe»
    }


def printers() -> list[Printer]:
    text = _run(LPSTAT, "-l", "-p") or ""
    waiting = [line.split()[0].rsplit("-", 1)[0] for line in _lines(_run(LPSTAT, "-o"))]
    found = []
    starts = [*PRINTER.finditer(text)]
    for n, start in enumerate(starts):
        block = text[start.start() : starts[n + 1].start() if n + 1 < len(starts) else None]
        name, state = start.groups()
        fields = {k: v.strip() for k, _, v in (x.strip().partition(":") for x in _lines(block))}
        alerts = [a for a in fields.get("Alerts", "").replace(",", " ").split() if a != "none"]
        alerts = [re.sub(r"-(error|warning|report)$", "", a) for a in alerts]
        # Lo que cuenta CUPS va antes de los datos fijos («Form mounted:»).
        if UNREACHABLE.search(block.split("Form mounted:")[0].partition("\n")[2]):
            alerts.append("offline")
        found.append(
            Printer(
                id=name,
                nombre=fields.get("Description") or name.replace("_", " "),
                estado={"is idle": "libre", "now printing": "imprimiendo"}.get(state, "parada"),
                avisos=tuple(alerts),
                esperando=waiting.count(name),
                tinta=_ink(_run(LPOPTIONS, "-p", name) or ""),
            )
        )
    default = (_run(LPSTAT, "-d") or "").rpartition(": ")[2].strip()
    return sorted(found, key=lambda p: p.id != default)  # primero, la de siempre


def _lines(text: str | None) -> list[str]:
    return [line for line in (text or "").splitlines() if line.strip()]


def describe(printer: Printer) -> str:
    reasons = {*printer.avisos} | ({"paused"} if printer.estado == "parada" else set())
    problem = next((p for p in PROBLEMS if reasons.intersection(p[0])), None)
    jobs = "un documento" if printer.esperando == 1 else f"{printer.esperando} documentos"
    if problem is not None:
        text = " ".join(filter(None, (f"{printer.nombre} {problem[1]}.", problem[2])))
    elif printer.estado == "imprimiendo":
        text = f"{printer.nombre} está imprimiendo."
    else:
        text = f"{printer.nombre} está lista y sin avisos."
    if printer.esperando and printer.estado != "imprimiendo":
        text += f" Hay {jobs} esperando."
    elif printer.esperando > 1 or (printer.esperando and problem):
        text += f" Hay {jobs} en la cola."
    if printer.tinta:
        text += " Tinta: " + ", ".join(f"{n} {v} %" for n, v in printer.tinta.items()) + "."
    return text


def plan(args: Mapping[str, object]) -> Plan:
    return Plan(summary="Mirar cómo están las impresoras.")


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    if "is running" not in (_run(LPSTAT, "-r") or ""):
        brief = "El servicio de impresión no responde. Reiniciar el ordenador suele arreglarlo."
        return Outcome(result={"servicio": False, "impresoras": []}, brief=brief)
    found = printers()
    result: dict[str, object] = {"servicio": True, "impresoras": [p._asdict() for p in found]}
    if found:
        return Outcome(result=result, brief=" ".join(map(describe, found[:MAX_SHOWN])))
    near = [name.replace("_", " ") for name in _lines(_run(LPSTAT, "-e"))]
    if near:
        which = ", ".join(near[:MAX_SHOWN])
        brief = f"En tu red hay impresoras listas para usar: {which}. Elígela al imprimir."
    else:
        brief = (
            "No hay ninguna impresora. Enciéndela y conéctala por USB o a la misma red que el "
            f"ordenador; si no aparece sola, añádela en {SETTINGS}."
        )
    return Outcome(result={**result, "en_la_red": near}, brief=brief)


def undo(undo_data: Mapping[str, object]) -> None:
    """No cambia nada: no hay nada que deshacer."""
