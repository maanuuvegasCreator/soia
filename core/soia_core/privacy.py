"""Qué está usando la red y si la IA sigue aislada (`f9-centro`, decisión 71).

Lo enseña la página «Privacidad» del Centro de S.O.I.A. (`soia-privacy-check --json`). Son dos
comprobaciones hechas en el momento, sin contraseña y sin conectarse a nada:

- **La IA no tiene internet.** Se pregunta a systemd si cada pieza (modelo, agente, voz, escucha
  y búsqueda) está aislada y, si el proceso está en marcha y se puede mirar, que de verdad vive
  en otra red que la del equipo.
- **Quién usa la red ahora.** `ss` da las conexiones abiertas y el grupo de systemd del que sale
  cada una. Con `conexiones.list` se reparten en tres: `sistema` (documentado en
  `docs/conexiones.md`), `persona` (programas que ha abierto ella) y `desconocida` (un servicio
  del sistema que no está en la lista).

No se guarda nada ni se enseñan las direcciones: solo qué programa es.
"""

from __future__ import annotations

import contextlib
import os
import re
import subprocess
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

CONNECTIONS_LIST = Path("/usr/share/soia/conexiones.list")
TIMEOUT = 10
MAX_NAME = 60

# Cada pieza de la IA y las unidades que la forman; el agente es un servicio de cada usuario.
AI_PIECES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("modelo", ("soia-ia-llama.service", "soia-ia-proxy.service")),
    ("agente", ("soia-agente.service",)),
    ("voz", ("soia-ia-voz.service", "soia-ia-voz-proxy.service")),
    ("escucha", ("soia-ia-escucha.service", "soia-ia-escucha-proxy.service")),
    ("busqueda", ("soia-ia-busqueda.service", "soia-ia-busqueda-proxy.service")),
)
USER_PIECES = frozenset({"agente"})
UNIT_PROPERTIES = "Id,LoadState,ActiveState,MainPID,PrivateNetwork,RestrictAddressFamilies"

# Conexiones que se están cerrando: ya no son de ningún programa.
CLOSING_STATES = frozenset({"TIME-WAIT", "FIN-WAIT-1", "FIN-WAIT-2", "LAST-ACK", "CLOSING"})

Runner = Callable[[Sequence[str]], str]


@dataclass(frozen=True)
class Piece:
    """Una pieza de la IA. `isolated` es None si no se ha podido comprobar."""

    name: str
    isolated: bool | None
    running: bool


@dataclass(frozen=True)
class Owner:
    """Un programa que está usando la red ahora mismo."""

    kind: str  # sistema | persona | desconocida
    unit: str
    name: str


@dataclass(frozen=True)
class Socket:
    cgroup: str
    process: str


def _run(command: Sequence[str]) -> str:
    """Salida de una orden fija del sistema; vacía si falla."""
    env = {**os.environ, "LC_ALL": "C.UTF-8"}
    try:
        done = subprocess.run(
            list(command),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT,
            check=False,
            env=env,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout if done.returncode == 0 else ""


# --- La IA, aislada ---------------------------------------------------------------------------


def _blocks(output: str) -> dict[str, dict[str, str]]:
    """`systemctl show` de varias unidades: un bloque «clave=valor» por unidad."""
    units: dict[str, dict[str, str]] = {}
    for block in output.split("\n\n"):
        fields = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        if "Id" in fields:
            units[fields["Id"]] = fields
    return units


def _network_of(pid: str) -> str | None:
    """La red en la que vive un proceso; None si no se puede mirar (es de otro usuario)."""
    try:
        return os.readlink(f"/proc/{pid}/ns/net")
    except OSError:
        return None


def _isolated(
    unit: Mapping[str, str], network_of: Callable[[str], str | None], ours: str | None
) -> bool | None:
    if unit.get("LoadState") != "loaded" or "PrivateNetwork" not in unit:
        return None
    declared = unit["PrivateNetwork"] == "yes" and unit.get("RestrictAddressFamilies") == "AF_UNIX"
    pid = unit.get("MainPID", "0")
    if declared and pid not in ("", "0") and ours is not None:
        # Lo que dice systemd y lo que pasa de verdad tienen que coincidir. Si el proceso no se
        # puede mirar (es de otro usuario), vale lo que dice systemd.
        return network_of(pid) != ours
    return declared


def ai_pieces(
    run: Runner = _run, network_of: Callable[[str], str | None] = _network_of
) -> list[Piece]:
    system = [u for name, units in AI_PIECES if name not in USER_PIECES for u in units]
    user = [u for name, units in AI_PIECES if name in USER_PIECES for u in units]
    show = ("show", "-p", UNIT_PROPERTIES)
    found = _blocks(run(["systemctl", *show, *system]))
    found |= _blocks(run(["systemctl", "--user", *show, *user]))
    ours = network_of("self")
    pieces = []
    for name, units in AI_PIECES:
        states = [_isolated(found.get(unit, {}), network_of, ours) for unit in units]
        isolated = False if False in states else None if None in states else True
        running = any(found.get(u, {}).get("ActiveState") == "active" for u in units)
        pieces.append(Piece(name, isolated, running))
    return pieces


# --- Quién usa la red ahora -------------------------------------------------------------------


def documented(text: str) -> tuple[frozenset[str], frozenset[str]]:
    """Unidades y procesos que `conexiones.list` dice que se conectan."""
    units, processes = set(), set()
    for line in text.splitlines():
        fields = line.split("#", 1)[0].split()
        if len(fields) == 2 and fields[0] == "red":
            units.add(fields[1])
        elif len(fields) == 2 and fields[0] == "proceso":
            processes.add(fields[1])
    return frozenset(units), frozenset(processes)


def _loopback(address: str) -> bool:
    host = address.rsplit(":", 1)[0]
    return host.startswith(("127.", "[::1]", "[::ffff:127.")) or host.endswith("%lo")


def _nobody(address: str) -> bool:
    return address.rsplit(":", 1)[0] in ("*", "0.0.0.0", "[::]")


def sockets(output: str) -> list[Socket]:
    """Lee `ss -Htunap --cgroup` y quita lo que no sale del equipo."""
    found = []
    for line in output.splitlines():
        fields = line.split()
        if len(fields) < 6 or fields[1] in CLOSING_STATES:
            continue
        local, peer, rest = fields[4], fields[5], " ".join(fields[6:])
        if _loopback(local) and (_loopback(peer) or _nobody(peer)):
            continue
        process = re.search(r'users:\(\("([^"]*)"', rest)
        cgroup = re.search(r"cgroup:(/\S*)", rest)
        found.append(Socket(cgroup.group(1) if cgroup else "", process.group(1) if process else ""))
    return found


def _processes_in(cgroup: str) -> frozenset[str]:
    """Los procesos de un grupo de systemd: `ss` no dice cuáles son los de otros usuarios."""
    names = set()
    with contextlib.suppress(OSError):
        for pid in (Path("/sys/fs/cgroup") / cgroup.lstrip("/") / "cgroup.procs").open():
            with contextlib.suppress(OSError):
                names.add(Path(f"/proc/{pid.strip()}/comm").read_text(encoding="utf-8").strip())
    return frozenset(names)


def _unit(cgroup: str) -> str:
    """La unidad de systemd más concreta de un grupo («…/chronyd.service» → «chronyd.service»)."""
    names = [part for part in cgroup.split("/") if part.endswith((".service", ".scope"))]
    return names[-1] if names else ""


def _unescape(text: str) -> str:
    return re.sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m.group(1), 16)), text)


def app_id(unit: str) -> str:
    """El programa de una unidad del escritorio (`app-…`), o vacío.

    Son `app-flatpak-ID-NÚMERO.scope`, `app-ID-NÚMERO.scope` y `app-ID@ALGO.service`
    (https://systemd.io/DESKTOP_ENVIRONMENTS/).
    """
    match = re.fullmatch(r"app-(?:flatpak-)?(.+?)(?:-\d+\.scope|@.*\.service|\.service)", unit)
    return _unescape(match.group(1)) if match else ""


def application_directories(environ: Mapping[str, str]) -> list[Path]:
    home = Path(environ.get("HOME", "/"))
    data_home = Path(environ.get("XDG_DATA_HOME") or home / ".local/share")
    system = environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    roots = [
        data_home,
        data_home / "flatpak/exports/share",
        Path("/var/lib/flatpak/exports/share"),
        *(Path(root) for root in system.split(":") if root),
    ]
    return [root / "applications" for root in dict.fromkeys(roots)]


def desktop_name(app: str, directories: Iterable[Path], language: str = "es") -> str:
    """Cómo se llama un programa en el menú; vacío si no está."""
    if not app or "/" in app:
        return ""
    for directory in directories:
        try:
            text = (directory / f"{app}.desktop").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        entry = text.partition("[Desktop Entry]")[2].partition("\n[")[0]
        names = dict(line.split("=", 1) for line in entry.splitlines() if line.startswith("Name"))
        clean = {key.strip(): value.strip() for key, value in names.items()}
        name = clean.get(f"Name[{language}]") or clean.get("Name") or ""
        return "".join(c for c in name if c.isprintable())[:MAX_NAME]
    return ""


def owners(
    found: Iterable[Socket],
    units: frozenset[str],
    processes: frozenset[str],
    name_of: Callable[[str], str],
    processes_in: Callable[[str], frozenset[str]] = _processes_in,
) -> tuple[list[Owner], int]:
    """Los programas que usan la red, sin repetir, y cuántas conexiones no tienen dueño conocido."""
    result: dict[tuple[str, str], Owner] = {}
    unidentified = 0
    for socket in found:
        unit = _unit(socket.cgroup)
        if not unit and not socket.process:
            unidentified += 1
            continue
        known = unit in units or socket.process in processes
        if not known and not socket.process:
            known = not processes.isdisjoint(processes_in(socket.cgroup))
        app = app_id(unit)
        of_person = socket.cgroup.startswith("/user.slice/")
        # Lo que la persona abre es suyo aunque esté en la lista (Firefox); lo que arranca solo
        # con la sesión y está en la lista (KDE Connect) es del sistema.
        opened = bool(app) and not unit.endswith("@autostart.service")
        if unit == "init.scope":
            kind = "sistema"  # systemd abre los puertos en nombre de sus servicios
        elif of_person:
            kind = "sistema" if known and not opened else "persona"
        else:
            kind = "sistema" if known else "desconocida"
        # Los procesos de un programa pueden llamarse de cualquier forma («Socket Process» es
        # Firefox): manda el programa.
        name = (
            name_of(app)
            or (app.rsplit(".", 1)[-1] if opened else "")
            or socket.process
            or unit.rsplit(".", 1)[0]
        )
        # Y puede tener varios procesos y varias unidades: una sola línea.
        same = (app or name) if of_person else unit
        result.setdefault((kind, same), Owner(kind, unit, name[:MAX_NAME]))
    return sorted(result.values(), key=lambda o: (o.kind, o.name.casefold())), unidentified


def report(
    run: Runner = _run,
    list_file: Path = CONNECTIONS_LIST,
    environ: Mapping[str, str] | None = None,
    network_of: Callable[[str], str | None] = _network_of,
    processes_in: Callable[[str], frozenset[str]] = _processes_in,
) -> dict[str, object]:
    environ = os.environ if environ is None else environ
    try:
        units, processes = documented(list_file.read_text(encoding="utf-8"))
    except OSError:
        units, processes = frozenset(), frozenset()
    output = run(["ss", "-Htunap", "--cgroup"])
    directories = application_directories(environ)
    language = (environ.get("LANG") or "es")[:2]
    using, unidentified = owners(
        sockets(output),
        units,
        processes,
        lambda app: desktop_name(app, directories, language),
        processes_in,
    )
    return {
        "ia": [
            {"pieza": p.name, "aislada": p.isolated, "en_marcha": p.running}
            for p in ai_pieces(run, network_of)
        ],
        # Sin la lista o sin `ss` no se puede decir nada: no es lo mismo que «nadie».
        "red": [_owner_dict(o) for o in using] if units and output else None,
        "sin_identificar": unidentified,
    }


def _owner_dict(owner: Owner) -> dict[str, str]:
    fields = asdict(owner)
    return {"clase": fields["kind"], "unidad": fields["unit"], "nombre": fields["name"]}
