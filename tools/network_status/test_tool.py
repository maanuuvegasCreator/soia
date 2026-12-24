"""Pruebas de network_status con un NetworkManager y un DNS falsos."""

from __future__ import annotations

import importlib.util
import subprocess
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest


def device(
    kind: str, state: int, *, carrier: str = "", gateway: str = "", reason: int = 0, name: str = ""
) -> str:
    lines = [f"GENERAL.TYPE:{kind}", f"GENERAL.STATE:{state} (algo)"]
    lines += [f"GENERAL.REASON:{reason} (motivo)", f"GENERAL.CONNECTION:{name}"]
    if carrier:
        lines.append(f"WIRED-PROPERTIES.CARRIER:{carrier}")
    return "\n".join([*lines, f"IP4.GATEWAY:{gateway}", "IP6.GATEWAY:"])


LOOPBACK = device("loopback", 100)
CABLE = device("ethernet", 100, carrier="on", gateway="192.168.1.1", name="Cableada 1")
WIFI = device("wifi", 100, gateway="192.168.1.1", name="Casa: arriba")
NO_CABLE = device("ethernet", 20, carrier="off")
NO_WIFI = device("wifi", 30)


class FakeNetwork:
    def __init__(self, *devices: str) -> None:
        self.devices = devices
        self.networking = "enabled"
        self.radio = "enabled:enabled"
        self.signal = 72
        self.dns = True
        self.broken = False
        self.asked: list[list[str]] = []

    def run(self, command: Sequence[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert kwargs.get("check") is True and "shell" not in kwargs and kwargs["timeout"]
        env = kwargs["env"]
        assert isinstance(env, dict) and env["LC_ALL"] == "C.UTF-8"
        line = list(command)
        self.asked.append(line)
        if self.broken or ("ResolveHostname" in line and not self.dns):
            raise subprocess.CalledProcessError(1, line)
        return subprocess.CompletedProcess(line, 0, self._answer(line), "")

    def _answer(self, line: list[str]) -> str:
        if "networking" in line:
            return self.networking + "\n"
        if "radio" in line:
            return self.radio + "\n"
        if "show" in line:
            return "\n\n".join((LOOPBACK, *self.devices)) + "\n"
        if "list" in line:
            return f" :90\n*:{self.signal}\n :15\n"
        assert "ResolveHostname" in line, line
        return 'a(iiay)st 1 2 2 4 140 82 121 33 "ghcr.io" 1048577\n'


@pytest.fixture
def module() -> ModuleType:
    path = Path(__file__).with_name("tool.py")
    spec = importlib.util.spec_from_file_location("network_status_tool", path)
    assert spec and spec.loader
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def look(module: ModuleType, fake: FakeNetwork, monkeypatch: pytest.MonkeyPatch) -> tuple[str, str]:
    monkeypatch.setattr(module.subprocess, "run", fake.run)
    outcome = module.apply({}, module.plan({}))
    return str(outcome.result["estado"]), outcome.brief


@pytest.mark.parametrize(
    ("devices", "changes", "state", "says"),
    [
        ((CABLE,), {}, "funciona", "conectado por cable"),
        ((NO_CABLE, WIFI), {}, "funciona", "wifi «Casa: arriba», con una señal del 72 %"),
        ((WIFI,), {"signal": 20}, "funciona", "señal es débil"),
        ((CABLE,), {"dns": False}, "dns", "sin línea"),
        ((NO_CABLE,), {}, "cable_suelto", "cable de red no está conectado"),
        ((device("ethernet", 30, carrier="on"),), {}, "router", "Apaga el router"),
        ((device("ethernet", 100, carrier="on"),), {}, "router", "Apaga el router"),
        ((device("ethernet", 70, carrier="on"),), {}, "conectando", "medio minuto"),
        ((NO_CABLE, device("wifi", 50)), {}, "conectando", "medio minuto"),
        ((NO_CABLE, NO_WIFI), {}, "wifi_sin_red", "Elige la tuya"),
        ((device("wifi", 30, reason=7),), {}, "wifi_contrasena", "contraseña"),
        ((device("wifi", 20),), {"radio": "enabled:disabled"}, "wifi_apagada", "modo avión"),
        ((device("wifi", 20),), {"radio": "disabled:enabled"}, "wifi_boton", "interruptor"),
        ((NO_CABLE,), {"networking": "disabled"}, "redes_apagadas", "desactivadas"),
        ((device("bridge", 100, gateway="10.0.0.1"),), {}, "sin_tarjeta", "ninguna tarjeta"),
        ((CABLE,), {"broken": True}, "sin_servicio", "Reiniciar"),
    ],
)
def test_says_what_is_wrong_and_how_to_fix_it(
    module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    devices: tuple[str, ...],
    changes: dict[str, object],
    state: str,
    says: str,
) -> None:
    fake = FakeNetwork(*devices)
    for name, value in changes.items():
        setattr(fake, name, value)
    found, text = look(module, fake, monkeypatch)
    assert found == state
    assert says in text


def test_a_vpn_may_be_the_cause(module: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeNetwork(CABLE, device("wireguard", 100))
    assert "VPN" not in look(module, fake, monkeypatch)[1]
    fake.dns = False
    assert "Hay una VPN activada" in look(module, fake, monkeypatch)[1]


def test_the_only_thing_asked_outside_is_a_fixed_name(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Principio 1: nada de la persona ni del modelo sale por el DNS, y solo se pregunta si hace
    falta."""
    fake = FakeNetwork(CABLE)
    look(module, fake, monkeypatch)
    outside = [line for line in fake.asked if "ResolveHostname" in line]
    assert len(outside) == 1 and "ghcr.io" in outside[0]
    fake = FakeNetwork(NO_CABLE, NO_WIFI)
    look(module, fake, monkeypatch)
    assert not any("ResolveHostname" in line for line in fake.asked)
    manifest = Path(__file__).with_name("manifest.toml").read_text(encoding="utf-8")
    assert "[argumentos" not in manifest and "red = true" in manifest


def test_every_state_has_advice(module: ModuleType) -> None:
    source = Path(__file__).with_name("tool.py").read_text(encoding="utf-8")
    for state in module.ADVICE:
        assert source.count(f'"{state}"') >= 2, state  # se explica y se usa
