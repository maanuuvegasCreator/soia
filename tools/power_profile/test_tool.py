"""Pruebas de power_profile, incluida la del deshacer (con un D-Bus falso)."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
from types import ModuleType

import pytest


class FakeBus:
    def __init__(self, profile: str | None) -> None:
        self.profile = profile
        self.commands: list[list[str]] = []

    def run(self, command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert kwargs.get("check") is True and "shell" not in kwargs
        self.commands.append(command)
        if self.profile is None:
            raise subprocess.CalledProcessError(1, command)
        if command[2] == "set-property":
            self.profile = command[-1]
            return subprocess.CompletedProcess(command, 0, "", "")
        return subprocess.CompletedProcess(command, 0, f's "{self.profile}"\n', "")


def _module(monkeypatch: pytest.MonkeyPatch, bus: FakeBus) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "power_profile_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.subprocess, "run", bus.run)
    return module


def test_power_saver_and_undo(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus("balanced")
    module = _module(monkeypatch, bus)
    plan = module.plan({"perfil": "ahorro"})
    assert plan.undo_data == {"perfil": "balanced"} and bus.profile == "balanced"
    module.apply({"perfil": "ahorro"}, plan)
    assert bus.profile == "power-saver"
    module.undo(plan.undo_data)
    assert bus.profile == "balanced"
    assert all(c[:2] == [module.BUSCTL, "--system"] for c in bus.commands)


def test_already_set_changes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus("performance")
    module = _module(monkeypatch, bus)
    plan = module.plan({"perfil": "rendimiento"})
    assert plan.already and not module.plan({"perfil": "ahorro"}).already
    assert module.apply({"perfil": "rendimiento"}, plan).result["ya_estaba"] is True
    assert not any(c[2] == "set-property" for c in bus.commands)


def test_without_service_it_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    module = _module(monkeypatch, FakeBus(None))
    with pytest.raises(ValueError):
        module.plan({"perfil": "ahorro"})
    with pytest.raises(ValueError):
        module.set_profile("turbo")


def test_refusal_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus("balanced")
    module = _module(monkeypatch, bus)

    def refuse(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.CalledProcessError(1, command, "", "Failed to set property: Unauthorized")

    monkeypatch.setattr(module.subprocess, "run", refuse)
    with pytest.raises(ValueError, match="Unauthorized"):
        module.set_profile("power-saver")
