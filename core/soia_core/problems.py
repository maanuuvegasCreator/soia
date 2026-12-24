"""Qué ha fallado en el equipo y qué se puede hacer (f11-explicar-error, decisión 77).

- `recent()`: lo que ha fallado en las últimas 24 horas, según el registro del propio equipo:
  programas que se han cerrado solos, falta de memoria, servicios caídos y disco casi lleno.
- `known(texto)`: qué significa un aviso de los corrientes («no queda espacio en el dispositivo»).

Lo reconocen reglas fijas y no el modelo: un modelo pequeño siempre encuentra una causa, aunque se
la invente. Lo que no afecta a la persona no se cuenta: en un equipo que va bien, el registro
también está lleno de errores. Solo lee, y nada sale del equipo.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import unicodedata
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

from . import apps

JOURNALCTL, SYSTEMCTL = "/usr/bin/journalctl", "/usr/bin/systemctl"
WINDOW = 24 * 3600  # segundos hacia atrás
# Lo que apunta systemd cuando un programa se cierra por un fallo y cuando se queda sin memoria.
CRASH = "fc2e22bc6ee647b6b90729ab34a250b1"
NO_MEMORY = "fe6faa94e7774663a0da52717891d8ef"
FIELDS = "MESSAGE_ID,COREDUMP_UID,COREDUMP_COMM,COREDUMP_CGROUP,UNIT,USER_UNIT"

# La unidad con la que Plasma y Flatpak arrancan un programa del menú.
APP_UNIT = re.compile(r"^app-(?:flatpak-)?(.+?)(?:@[^@]*|-\d+)?\.(?:service|scope)$")
# El disco está casi lleno si queda menos del 5 %, pero nunca con menos de 2 GB ni con más de 20.
LOW_DISK, LOW_DISK_LEAST, LOW_DISK_MOST = 0.05, 2 * 10**9, 20 * 10**9
OFTEN = 3  # a partir de aquí, ya no es algo puntual
MAX_TOLD = 3

RESTART = "Reiniciar el ordenador suele arreglarlo."
# Piezas del escritorio que no están en el menú pero se notan mucho si fallan.
DESKTOP = {
    "plasmashell": "La barra y el escritorio",
    "kwin_wayland": "El gestor de ventanas",
    "soia-asistente": "El Asistente SOIA",
}
# Los servicios que la persona nota si no funcionan. De los demás no se dice nada.
SERVICES = {
    "cups": "la impresión",
    "bluetooth": "el Bluetooth",
    "NetworkManager": "la conexión a la red",
    "systemd-resolved": "encontrar las direcciones de internet",
    "firewalld": "el cortafuegos",
    "avahi-daemon": "encontrar impresoras y otros equipos en casa",
    "tuned": "los modos de energía",
    "tuned-ppd": "los modos de energía",
    "pipewire": "el sonido",
    "wireplumber": "el sonido",
    "rpm-ostreed-automatic": "la actualización automática del sistema",
    "soia-flatpak-actualizar": "la actualización automática de los programas",
    "soia-modelos": "la descarga del modelo de la IA",
    "soia-ia-llama": "la IA",
    "soia-ia-busqueda": "la búsqueda en tus documentos",
    "soia-ia-voz": "la voz del asistente",
    "soia-ia-escucha": "la escucha del asistente",
}
RETRIED = ("rpm-ostreed-automatic", "soia-flatpak-actualizar", "soia-modelos")


@dataclass(frozen=True)
class Problem:
    kind: str  # programa | memoria | servicio | disco
    text: str  # qué ha pasado y qué hacer, para la persona
    app: str = ""  # el identificador del programa, si es de uno


@dataclass(frozen=True)
class Notice:
    meaning: str
    advice: str

    @property
    def text(self) -> str:
        return f"{self.meaning} {self.advice}"


# Los avisos corrientes, en español y en inglés (sin tildes ni mayúsculas). Van de lo más concreto
# a lo más general: vale el primero que encaje.
NOTICES: tuple[tuple[str, Notice], ...] = (
    (
        r"\bsmart\b.*(fail|fall)|(disco|disk|storage device|almacenamiento).*"
        r"(likely to fail|fallo inminente|va a fallar|a punto de fallar|fallara|failing)",
        Notice(
            "El disco está avisando de que puede romperse pronto.",
            "Copia hoy mismo tus archivos importantes a otro sitio y pide que lo cambien.",
        ),
    ),
    (
        r"no (queda|hay) (mas )?espacio|no space left|espacio insuficiente|insufficient space|"
        r"(disco|disk)( \w+)? (casi )?(lleno|full)|not enough (disk )?space|poco espacio",
        Notice(
            "El disco está lleno o casi, y el programa no puede guardar nada más.",
            "Vacía la papelera y pídeme «¿qué ocupa más?» o «limpia Descargas».",
        ),
    ),
    (
        r"read-only file system|sistema de archivos de solo lectura|(is )?write.protected|"
        r"protegido contra escritura",
        Notice(
            "Ahí no se puede escribir.",
            "Si es un USB o una tarjeta, mira si tiene una pestaña de protección; si no la tiene, "
            "puede estar estropeándose: copia lo que haya dentro. Si es una carpeta del sistema, "
            "es normal: en S.O.I.A. están protegidas.",
        ),
    ),
    (
        r"not in the sudoers|no esta en el (archivo|fichero) sudoers|not authorized|"
        r"no (esta |estas )?autorizado|requires? (admin|root)|se necesitan? permisos? de admin",
        Notice(
            "Eso solo puede hacerlo una cuenta de administrador.",
            "Pídeselo a quien instaló el equipo, o entra con esa cuenta.",
        ),
    ),
    (
        r"authentication (failure|failed)|fallo de autenticacion|(incorrect|wrong) password|"
        r"password (is )?incorrect|contrasena (es |no es )?(incorrecta|correcta|valida)|"
        r"lo siento, prueb[ae] otra vez|sorry, try again",
        Notice(
            "La contraseña no es la correcta.",
            "Mira si están puestas las mayúsculas y el idioma del teclado. Si la has escrito mal "
            "varias veces, espera diez minutos: el sistema se bloquea un rato por seguridad.",
        ),
    ),
    (
        r"permission denied|permiso denegado|acceso denegado|access (is )?denied|"
        r"operation not permitted|operacion no permitida",
        Notice(
            "El programa no tiene permiso para tocar ese archivo o esa carpeta.",
            "Prueba con uno de tu carpeta personal. Los programas de Flathub, además, solo ven las "
            "carpetas que se les permiten en Preferencias del sistema → Permisos de aplicaciones.",
        ),
    ),
    (
        r"(target|device|dispositivo|unidad)( \w+)* (is |esta |estaba )?(busy|ocupad[oa]|en uso)",
        Notice(
            "Algún programa sigue usando ese dispositivo.",
            "Cierra las ventanas y los archivos que tengas abiertos de él y vuelve a expulsarlo. "
            "No lo quites sin más: podrías perder lo último que guardaste.",
        ),
    ),
    (
        r"name[_ ]resolution|(could not|couldn't|cannot|can't) resolve|name[_ ]not[_ ]resolved|"
        r"no se (pudo|puede|ha podido) resolver|nxdomain|dns_probe|unknown host|"
        r"servidor no encontrado|server not found|no se (puede|pudo) encontrar el servidor",
        Notice(
            "No encuentra esa dirección en internet.",
            "Mira si otras webs se abren. Si no se abre ninguna, falla la conexión: comprueba la "
            "wifi y reinicia el router. Si se abren, la dirección está mal escrita o ya no existe.",
        ),
    ),
    (
        r"\b(net::)?err_cert|certificad?[oe]?s? (\w+ )*(expired|caducado|no valido|invalid|error)|"
        r"(ssl|tls)\b.*error|sec_error|connection is not (private|secure)|"
        r"conexion no es (privada|segura)|riesgo potencial de seguridad",
        Notice(
            "El navegador no puede comprobar que esa web sea quien dice ser.",
            "Mira que la fecha y la hora del ordenador estén bien, que es la causa más corriente. "
            "Si lo están, no escribas ahí contraseñas ni datos del banco.",
        ),
    ),
    (
        r"(error|http|codigo|code|status)\W*(50[0234])\b|bad gateway|service unavailable|"
        r"internal server error|gateway time-?out",
        Notice(
            "El fallo es de la web, no de tu ordenador.",
            "Prueba otra vez dentro de un rato.",
        ),
    ),
    (
        r"(error|http|codigo|code|status)\W*404\b|page not found|pagina no encontrada",
        Notice(
            "Esa página ya no existe o la dirección está mal escrita.",
            "Entra en la portada de la web y búscala desde ahí.",
        ),
    ),
    (
        r"(error|http|codigo|code|status)\W*40[13]\b|403 forbidden|401 unauthorized",
        Notice(
            "La web no te deja ver esa página.",
            "Suele hacer falta entrar con tu cuenta. Si ya has entrado, no tiene permiso para eso.",
        ),
    ),
    (
        r"(connection|conexion)\W+(\w+ )*(timed? ?out|refused|reset|rechazada|agotad[oa]|perdida)|"
        r"tiempo de espera (de la conexion )?agotado|err_connection|network is unreachable|"
        r"la red es inaccesible",
        Notice(
            "El otro lado no contesta.",
            "Si te pasa en una sola web, el problema es suyo: espera un rato. Si te pasa en todas, "
            "comprueba la wifi y reinicia el router.",
        ),
    ),
    (
        r"out of memory|cannot allocate memory|(sin|no hay|falta de) (suficiente )?memoria|"
        r"memoria (insuficiente|agotada)|not enough memory|low memory",
        Notice(
            "Al ordenador no le queda memoria para ese programa.",
            "Cierra pestañas del navegador y programas que no uses. Si te pasa mucho, pregúntame "
            "«¿qué está gastando más memoria?».",
        ),
    ),
    (
        r"(gpg|pgp|firma|signature)\b.*(invalid|no (es )?valida|not valid|failed|fallid[ao]|error|"
        r"verif|incorrecta)|(invalid|bad|no valida) (gpg |pgp )?signature",
        Notice(
            "Lo descargado no lleva la firma de quien dice hacerlo, y el sistema no se fía.",
            "Es una protección: no te la saltes. Prueba más tarde o descárgalo de su web oficial.",
        ),
    ),
    (
        r"checksum|(archivo|fichero|file|descarga|download|zip)\b.*(corrupt|danad[oa]|damaged)|"
        r"(corrupt(ed)?|damaged) (file|archive|download)",
        Notice(
            "El archivo está incompleto o estropeado.",
            "Bórralo y descárgalo otra vez. Si es tuyo, busca una copia.",
        ),
    ),
    (
        r"codec|formato (de archivo |de video )?no (es )?(compatible|soportado|reconocido)|"
        r"unsupported (file |video |media )?format|no se puede reproducir",
        Notice(
            "Ese programa no entiende el formato del archivo.",
            "Ábrelo con VLC, que reproduce casi todo.",
        ),
    ),
    (
        r"command not found|orden no encontrada",
        Notice(
            "La terminal no conoce esa orden.",
            "O está mal escrita, o el programa no está instalado.",
        ),
    ),
    (
        r"segmentation fault|violacion de segmento|core dumped|core' generado|sigsegv|sigabrt|"
        r"unexpectedly|(se )?(ha cerrado|cerro) (inesperadamente|de forma inesperada)",
        Notice(
            "El programa ha tenido un fallo suyo y se ha cerrado. No es por algo que hayas hecho.",
            "Ábrelo otra vez. Si se repite, actualízalo.",
        ),
    ),
)
_NOTICES = tuple((re.compile(pattern), notice) for pattern, notice in NOTICES)


def _plain(text: str) -> str:
    letters = unicodedata.normalize("NFD", text.casefold().replace("\u2019", "'"))
    return " ".join("".join(c for c in letters if not unicodedata.combining(c)).split())


def known(text: str) -> Notice | None:
    """Qué significa ese aviso, si es de los corrientes."""
    plain = _plain(text)
    return next((notice for pattern, notice in _NOTICES if pattern.search(plain)), None)


def _run(*order: str) -> str:
    """Lo que contesta el sistema; nada si no se puede preguntar."""
    try:
        done = subprocess.run(
            order,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=20,
            check=False,
            env={**os.environ, "LC_ALL": "C.UTF-8", "LANGUAGE": ""},
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout


def _entries(since: float) -> Iterator[dict[str, str]]:
    """Los cierres por un fallo y por falta de memoria, del más antiguo al más reciente."""
    order = [JOURNALCTL, "--no-pager", "-o", "json", f"--since=@{int(since)}"]
    order += [f"--output-fields={FIELDS}", f"MESSAGE_ID={CRASH}", f"MESSAGE_ID={NO_MEMORY}"]
    for line in _run(*order).splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            yield {k: v for k, v in entry.items() if isinstance(v, str)}


def _app_id(unit: str) -> str:
    """«app-flatpak-org.mozilla.firefox-1234.scope» → «org.mozilla.firefox»."""
    unit = re.sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m[1], 16)), unit)
    found = APP_UNIT.match(unit)
    return found[1] if found else ""


def ago(seconds: float) -> str:
    minutes = int(seconds // 60)
    if minutes < 1:
        return "ahora mismo"
    if minutes < 60:
        return "hace un minuto" if minutes == 1 else f"hace {minutes} minutos"
    hours = round(minutes / 60)
    return "hace una hora" if hours == 1 else f"hace {hours} horas"


def _again(app: apps.App | None, times: int) -> str:
    """Qué hacer con un programa que se cierra solo."""
    if app is None:
        return RESTART if times >= OFTEN else "Ya debería haber vuelto solo."
    if times < OFTEN:
        return "Suele ser algo puntual: ábrelo otra vez."
    if app.flatpak:
        return (
            f"Pídeme «actualiza {app.name}». Si sigue igual, quítalo y vuelve a instalarlo: tus "
            "archivos no se tocan."
        )
    return "Es parte de S.O.I.A.: se arreglará con una actualización del sistema."


def _closed(now: float) -> list[Problem]:
    menu = {app.id: app for app in apps.installed()}
    by_command = {app.id.rsplit(".", 1)[-1].casefold(): app for app in menu.values()}
    mine = str(os.getuid()) if hasattr(os, "getuid") else ""
    seen: dict[tuple[str, str], list[float]] = {}  # (qué, programa) → cuándo
    names: dict[str, apps.App | None] = {}
    for entry in _entries(now - WINDOW):
        kind = "memoria" if entry.get("MESSAGE_ID") == NO_MEMORY else "programa"
        if kind == "programa" and entry.get("COREDUMP_UID") != mine:
            continue  # del sistema: si se nota, sale entre los servicios
        unit = entry.get("COREDUMP_CGROUP", "").rsplit("/", 1)[-1]
        unit = unit or entry.get("USER_UNIT") or entry.get("UNIT", "")
        command = entry.get("COREDUMP_COMM", "")
        app = menu.get(_app_id(unit)) or by_command.get(command.casefold())
        name = app.name if app else DESKTOP.get(command, "")
        if not name:
            continue  # una pieza interna que la persona no ha abierto
        names[name] = app
        when = int(entry.get("__REALTIME_TIMESTAMP", "0")) / 1e6
        seen.setdefault((kind, name), []).append(when)
    found = []
    for (kind, name), times in sorted(seen.items(), key=lambda item: -item[1][-1]):
        app, last = names[name], ago(now - times[-1])
        if kind == "memoria":
            text = (
                f"El ordenador se quedó sin memoria {last} y el sistema tuvo que cerrar {name}. "
                "Ten menos pestañas y programas abiertos a la vez."
            )
        elif len(times) == 1:
            text = f"{name} se cerró por un fallo {last}. {_again(app, 1)}"
        else:
            text = (
                f"{name} se ha cerrado por un fallo {len(times)} veces en un día; la última, "
                f"{last}. {_again(app, len(times))}"
            )
        found.append(Problem(kind, text, app.id if app else ""))
    return found


def _failed_services() -> list[Problem]:
    units: list[str] = []
    for scope in ((), ("--user",)):
        out = _run(SYSTEMCTL, *scope, "--failed", "--output=json", "--no-pager")
        try:
            listed = json.loads(out or "[]")
        except ValueError:
            continue
        units += [str(u.get("unit", "")) for u in listed if isinstance(u, dict)]
    broken = [u.removesuffix(".service") for u in units if u.endswith(".service")]
    found: dict[str, Problem] = {}
    for unit in broken:
        what = SERVICES.get(unit)
        if what is None or what in found:
            continue
        advice = (
            "Se volverá a intentar sola; si tienes prisa, reinicia el ordenador."
            if unit in RETRIED
            else RESTART
        )
        verb = "están" if what.startswith("los ") else "está"
        found[what] = Problem("servicio", f"No {verb} funcionando {what}. {advice}")
    return list(found.values())


def _low_disk(home: Path) -> list[Problem]:
    try:
        usage = shutil.disk_usage(home)
    except OSError:
        return []
    if usage.free >= max(LOW_DISK_LEAST, min(usage.total * LOW_DISK, LOW_DISK_MOST)):
        return []
    left = f"{usage.free / 1e9:.1f}".replace(".", ",")
    return [
        Problem(
            "disco",
            f"El disco está casi lleno: quedan {left} GB. Vacía la papelera y pídeme «¿qué ocupa "
            "más?» o «limpia Descargas».",
        )
    ]


def recent(now: float | None = None, home: Path | None = None) -> list[Problem]:
    """Lo que ha fallado en el último día y la persona puede notar, lo más urgente primero."""
    now = time.time() if now is None else now
    # El disco lleno, lo que se le ha cerrado delante y, al final, lo que no funciona.
    return [*_low_disk(home or Path.home()), *_closed(now), *_failed_services()]


def told(found: Iterable[Problem]) -> str:
    """Los más importantes, para la persona."""
    problems = list(found)
    text = " ".join(p.text for p in problems[:MAX_TOLD])
    more = len(problems) - MAX_TOLD
    if more > 0:
        text += f" Y {'otro fallo' if more == 1 else f'otros {more} fallos'} más."
    return text


def as_data(found: Iterable[Problem]) -> list[Mapping[str, str]]:
    return [{"tipo": p.kind, "texto": p.text} for p in found]
