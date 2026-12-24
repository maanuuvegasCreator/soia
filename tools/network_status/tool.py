"""network_status: qué falla en internet y cómo arreglarlo (f10-internet). Solo lectura.

El agente no tiene red (principio 2), así que no prueba la conexión él mismo. Pregunta a dos
servicios del sistema por sus sockets locales:

- NetworkManager (`nmcli`): si hay cable o wifi, y qué dirección ha dado el router.
- systemd-resolved (`busctl`): solo si lo anterior está bien, le pide que busque la dirección
  del servidor de las actualizaciones. Es la única consulta que sale del equipo, la hace el
  servicio de DNS del sistema con los servidores de siempre, y el nombre es fijo: nada de lo que
  escriban la persona o el modelo puede salir por aquí (decisión 69, docs/conexiones.md).
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from soia_core.tool import Outcome, Plan

NMCLI = "/usr/bin/nmcli"
BUSCTL = "/usr/bin/busctl"
RESOLVED = "org.freedesktop.resolve1"
# El mismo al que se conecta la actualización automática.
UPDATES_HOST = "ghcr.io"
NO_CACHE = 1 << 12 | 1 << 24  # SD_RESOLVED_NO_CACHE | SD_RESOLVED_NO_STALE: preguntar de verdad
DNS_SECONDS = 12
FIELDS = "GENERAL.TYPE,GENERAL.STATE,GENERAL.REASON,GENERAL.CONNECTION,WIRED-PROPERTIES.CARRIER"
FIELDS += ",IP4.GATEWAY,IP6.GATEWAY"

# Estados de NetworkManager (NMDeviceState) y motivos que se pueden explicar mejor.
DISCONNECTED, ACTIVATED = 30, 100
KINDS = {"ethernet": "cable", "wifi": "wifi", "gsm": "móvil", "bt": "móvil"}
WEAK_SIGNAL = 35

# Qué pasa y qué se puede hacer, en palabras de la persona.
ADVICE = {
    "funciona": (
        "La conexión a internet funciona: el router responde y las direcciones se encuentran. Si "
        "solo falla una página o un programa, el problema es suyo y no del equipo."
    ),
    "sin_servicio": (
        "El servicio que gestiona las redes no responde. Reiniciar el ordenador suele arreglarlo."
    ),
    "sin_tarjeta": (
        "El sistema no encuentra ninguna tarjeta de red ni wifi. Si es una wifi por USB, "
        "conéctala; si va dentro del equipo, puede que Linux no la reconozca."
    ),
    "redes_apagadas": (
        "Las conexiones de red están desactivadas. Se activan en el icono de red de la barra, "
        "abajo a la derecha."
    ),
    "wifi_boton": (
        "La wifi está apagada con el interruptor o la tecla del propio ordenador (suele llevar el"
        " dibujo de una antena o de un avión). Hay que encenderla ahí."
    ),
    "wifi_apagada": (
        "La wifi está apagada o en modo avión. Se enciende en el icono de red de la barra, abajo "
        "a la derecha."
    ),
    "wifi_sin_red": (
        "La wifi está encendida, pero no está conectada a ninguna red. Elige la tuya en el icono "
        "de red de la barra. Si ya la has elegido y no conecta, la contraseña puede estar mal o "
        "el router puede estar lejos o apagado."
    ),
    "wifi_contrasena": (
        "La red wifi no acepta la contraseña. Vuelve a escribirla en el icono de red de la barra."
    ),
    "cable_suelto": (
        "El cable de red no está conectado o no llega señal. Mira que esté bien metido en el "
        "ordenador y en el router, y que el router esté encendido. Si sigue igual, prueba otro "
        "cable."
    ),
    "conectando": ("Se está conectando ahora mismo. Espera medio minuto y vuelve a preguntar."),
    "router": (
        "El equipo llega al router, pero el router no le da una dirección para salir a internet. "
        "Apaga el router, espera medio minuto, enciéndelo y espera un par de minutos."
    ),
    "dns": (
        "El equipo está bien conectado al router, pero no consigue encontrar las direcciones de "
        "internet. Lo más probable es que el router se haya quedado sin línea: apágalo, espera "
        "medio minuto y enciéndelo. Si otros aparatos sí tienen internet, falla el DNS. Si "
        "ninguno tiene, avisa a tu compañía."
    ),
}


class Device(NamedTuple):
    kind: str
    state: int
    reason: int
    network: str
    carrier: bool
    gateway: bool


def _run(command: Sequence[str], timeout: float = 15) -> str:
    done = subprocess.run(
        list(command),
        check=True,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=os.environ | {"LC_ALL": "C.UTF-8"},  # los estados, siempre en inglés
    )
    return done.stdout


def _number(value: str) -> int:
    """«100 (connected)» → 100."""
    head = value.split(" ", 1)[0]
    return int(head) if head.isdigit() else 0


def parse_devices(text: str) -> list[Device]:
    """Lo que cuenta `nmcli device show` de cada tarjeta, que empieza por su tipo."""
    blocks: list[dict[str, str]] = []
    for line in text.splitlines():
        key, _, value = line.partition(":")
        if key == "GENERAL.TYPE":
            blocks.append({})
        if blocks and key:
            blocks[-1][key] = value.strip()
    devices = []
    for values in blocks:
        devices.append(
            Device(
                kind=values.get("GENERAL.TYPE", ""),
                state=_number(values.get("GENERAL.STATE", "")),
                reason=_number(values.get("GENERAL.REASON", "")),
                network=values.get("GENERAL.CONNECTION", ""),
                carrier=values.get("WIRED-PROPERTIES.CARRIER") == "on",
                gateway=bool(values.get("IP4.GATEWAY") or values.get("IP6.GATEWAY")),
            )
        )
    return devices


def _signal() -> int | None:
    """Fuerza de la wifi en uso, de 0 a 100. No busca redes: usa lo último que se vio."""
    listing = _run([NMCLI, "-t", "-f", "IN-USE,SIGNAL", "device", "wifi", "list", "--rescan", "no"])
    used = next((line for line in listing.splitlines() if line.startswith("*:")), "")
    value = used.partition(":")[2]
    return int(value) if value.isdigit() else None


def _finds_addresses() -> bool:
    """¿Responde el DNS? Lo pregunta systemd-resolved, no el agente."""
    call = [BUSCTL, "--system", f"--timeout={DNS_SECONDS}", "call", RESOLVED]
    call += ["/org/freedesktop/resolve1", f"{RESOLVED}.Manager", "ResolveHostname"]
    try:
        _run([*call, "isit", "0", UPDATES_HOST, "0", str(NO_CACHE)], timeout=DNS_SECONDS + 5)
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def _without_connection(cards: list[Device]) -> str:
    """Qué falla cuando no hay ninguna tarjeta conectada."""
    wired = [d for d in cards if d.kind == "ethernet"]
    wifi = [d for d in cards if d.kind == "wifi"]
    if any(DISCONNECTED < d.state < ACTIVATED for d in cards):
        return "conectando"
    if any(d.carrier for d in wired):
        return "router"  # el cable está bien, pero nadie contesta al otro lado
    if any(d.reason == 7 for d in wifi):  # NM_DEVICE_STATE_REASON_NO_SECRETS
        return "wifi_contrasena"
    if wifi:
        hardware, _, software = _run([NMCLI, "-t", "-f", "WIFI-HW,WIFI", "radio"]).partition(":")
        if hardware.strip() == "disabled":
            return "wifi_boton"
        if software.strip() == "disabled":
            return "wifi_apagada"
        return "wifi_sin_red"
    return "cable_suelto"


def diagnose() -> dict[str, object]:
    try:
        networking = _run([NMCLI, "-t", "networking"]).strip()
        devices = parse_devices(_run([NMCLI, "-t", "-e", "no", "-f", FIELDS, "device", "show"]))
        cards = [d for d in devices if d.kind in KINDS]
        if not cards:
            return {"estado": "sin_tarjeta"}
        if networking == "disabled":
            return {"estado": "redes_apagadas"}
        active = [d for d in cards if d.state == ACTIVATED]
        if not active:
            return {"estado": _without_connection(cards)}
        card = next((d for d in active if d.gateway), active[0])
        found: dict[str, object] = {"conexion": KINDS[card.kind]}
        if card.kind == "wifi":
            found |= {"red": card.network, "senal": _signal()}
    except (OSError, subprocess.SubprocessError):
        return {"estado": "sin_servicio"}
    if any(d.kind in ("tun", "wireguard", "vpn") and d.state == ACTIVATED for d in devices):
        found["vpn"] = True
    if not card.gateway:
        return found | {"estado": "router"}
    return found | {"estado": "funciona" if _finds_addresses() else "dns"}


def brief(data: Mapping[str, object]) -> str:
    """Lo mismo, como se le cuenta al modelo."""
    state = str(data.get("estado"))
    lines = [ADVICE[state]]
    signal = data.get("senal")
    if data.get("conexion") == "wifi":
        strength = f", con una señal del {signal} %" if isinstance(signal, int) else ""
        lines.append(f"Está conectado a la wifi «{data.get('red')}»{strength}.")
        if isinstance(signal, int) and signal < WEAK_SIGNAL:
            lines.append("La señal es débil: acércate al router o usa un cable si va lento.")
        if state == "funciona":
            lines.append(
                "Si es la wifi de un hotel o de una cafetería, abre el navegador: puede que pida "
                "aceptar algo antes de dejar pasar."
            )
    elif data.get("conexion") == "cable":
        lines.append("Está conectado por cable.")
    if data.get("vpn") and state != "funciona":
        lines.append("Hay una VPN activada: prueba a desconectarla, porque puede ser la causa.")
    return " ".join(lines)


def plan(args: Mapping[str, object]) -> Plan:
    return Plan(summary="Mirar la conexión a internet.")


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    data = diagnose()
    return Outcome(result=data, brief=brief(data))


def undo(undo_data: Mapping[str, object]) -> None:
    return None
