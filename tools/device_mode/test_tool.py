"""Pruebas de device_mode, incluida la del deshacer (con un D-Bus falso)."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
from types import ModuleType

import pytest


class FakeBus:
    def __init__(self, profile: str | None, baloo: int | None) -> None:
        self.profile = profile
        self.baloo = baloo  # estado de Baloo (1 = en pausa); None = no está en marcha
        self.commands: list[list[str]] = []

    def run(self, command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert kwargs.get("check") is True and "shell" not in kwargs
        self.commands.append(command)
        bus, verb = command[1], command[2]
        if bus == "--system":
            if self.profile is None:
                raise subprocess.CalledProcessError(1, command)
            if verb == "set-property":
                self.profile = command[-1]
                return subprocess.CompletedProcess(command, 0, "", "")
            return subprocess.CompletedProcess(command, 0, f's "{self.profile}"\n', "")
        if self.baloo is None:
            raise subprocess.CalledProcessError(1, command)
        if verb == "call":
            self.baloo = 1 if command[-1] == "suspend" else 0
            return subprocess.CompletedProcess(command, 0, "", "")
        return subprocess.CompletedProcess(command, 0, f"i {self.baloo}\n", "")


def _module(monkeypatch: pytest.MonkeyPatch, bus: FakeBus) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "device_mode_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.subprocess, "run", bus.run)
    return module


def test_game_mode_and_undo(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus("balanced", 0)
    module = _module(monkeypatch, bus)
    plan = module.plan({"modo": "juego"})
    assert plan.undo_data == {"perfil": "balanced", "baloo_en_pausa": False}
    assert len(plan.changes) == 2 and (bus.profile, bus.baloo) == ("balanced", 0)
    outcome = module.apply({"modo": "juego"}, plan)
    assert (bus.profile, bus.baloo) == ("performance", 1)
    assert not plan.already
    again = module.plan({"modo": "juego"})
    assert again.already == "Ya está puesto el modo juego." and again.changes == ()
    assert outcome.result["indexacion_en_pausa"] is True
    module.undo(plan.undo_data)
    assert (bus.profile, bus.baloo) == ("balanced", 0)


def test_battery_respects_a_paused_indexer(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus("performance", 1)  # la persona ya tenía Baloo en pausa
    module = _module(monkeypatch, bus)
    plan = module.plan({"modo": "bateria"})
    assert len(plan.changes) == 1
    module.apply({"modo": "bateria"}, plan)
    module.undo(plan.undo_data)
    assert (bus.profile, bus.baloo) == ("performance", 1)
    assert not any(c[-1] == "resume" for c in bus.commands)


def test_without_baloo_only_power(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus("balanced", None)
    module = _module(monkeypatch, bus)
    plan = module.plan({"modo": "bateria"})
    outcome = module.apply({"modo": "bateria"}, plan)
    assert bus.profile == "power-saver" and outcome.result["indexacion_en_pausa"] is False
    module.undo(plan.undo_data)
    assert bus.profile == "balanced"


def test_without_power_service_it_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    module = _module(monkeypatch, FakeBus(None, 0))
    with pytest.raises(ValueError):
        module.plan({"modo": "juego"})
