"""Pruebas de audio_output, incluida la del deshacer (con un PipeWire falso)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest
from soia_core.tool import ArgumentError
from tests.fake_sound import HEADSET, SCREEN, SPEAKERS, FakeSound


@pytest.fixture
def loaded(monkeypatch: pytest.MonkeyPatch) -> tuple[ModuleType, FakeSound]:
    path = Path(__file__).with_name("tool.py")
    spec = importlib.util.spec_from_file_location("audio_output_tool", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fake = FakeSound()
    monkeypatch.setattr(module.sound.subprocess, "run", fake.run)
    return module, fake


def test_change_and_undo(loaded: tuple[ModuleType, FakeSound]) -> None:
    module, fake = loaded
    args = {"salida": "los auriculares"}
    plan = module.plan(args)
    assert plan.changes == ("Salida: Audio interno Estéreo analógico → JBL Tune 520BT",)
    assert not fake.changes
    assert module.apply(args, plan).result == {"salida": "JBL Tune 520BT"}
    assert fake.default == HEADSET
    module.undo(plan.undo_data)
    assert fake.default == SPEAKERS


def test_already_there_changes_nothing(loaded: tuple[ModuleType, FakeSound]) -> None:
    module, fake = loaded
    args = {"salida": "altavoces"}
    assert module.plan(args).already.startswith("Ya suena por")
    assert module.apply(args, module.plan(args)).result["ya_estaba"] is True
    assert not fake.changes


def test_an_unknown_output_names_the_ones_there_are(
    loaded: tuple[ModuleType, FakeSound],
) -> None:
    module, _ = loaded
    with pytest.raises(ArgumentError, match=r"Hay: Audio interno.*JBL"):
        module.plan({"salida": "el tostador"})


def test_two_that_match(loaded: tuple[ModuleType, FakeSound]) -> None:
    module, fake = loaded
    twin = json.loads(json.dumps(fake.nodes[52]).replace(SCREEN, "otra").replace("HDA", "LG"))
    fake.nodes[53] = twin | {"id": 53}
    with pytest.raises(ArgumentError, match="más de una"):
        module.plan({"salida": "el monitor"})
    fake.default = SCREEN  # si ya suena por uno, quiere el otro
    assert module.plan({"salida": "el monitor"}).summary == "Hacer que suene por «LG NVidia HDMI»."


def test_undo_when_it_is_gone(loaded: tuple[ModuleType, FakeSound]) -> None:
    module, fake = loaded
    plan = module.plan({"salida": "la tele"})
    del fake.nodes[51]
    with pytest.raises(ValueError, match="ya no está conectada"):
        module.undo(plan.undo_data)
