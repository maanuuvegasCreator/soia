"""Pruebas de volume, incluida la del deshacer (con un PipeWire falso)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from tests.fake_sound import HEADSET, FakeSound


@pytest.fixture
def loaded(monkeypatch: pytest.MonkeyPatch) -> tuple[ModuleType, FakeSound]:
    path = Path(__file__).with_name("tool.py")
    spec = importlib.util.spec_from_file_location("volume_tool", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fake = FakeSound()
    monkeypatch.setattr(module.sound.subprocess, "run", fake.run)
    return module, fake


@pytest.mark.parametrize(
    ("args", "volume", "muted"),
    [
        ({"accion": "subir"}, 0.5, False),
        ({"accion": "bajar"}, 0.3, False),
        ({"accion": "silenciar"}, 0.4, True),
        ({"accion": "poner", "porcentaje": 0}, 0.0, False),
        ({"accion": "poner", "porcentaje": 75}, 0.75, False),
    ],
)
def test_change_and_undo(
    loaded: tuple[ModuleType, FakeSound], args: dict[str, object], volume: float, muted: bool
) -> None:
    module, fake = loaded
    plan = module.plan(args)
    assert not fake.changes  # el plan solo mira
    module.apply(args, plan)
    assert (fake.volume[51], fake.muted[51]) == (volume, muted)
    module.undo(plan.undo_data)
    assert (fake.volume[51], fake.muted[51]) == (0.4, False)


def test_the_plan_says_the_volume(loaded: tuple[ModuleType, FakeSound]) -> None:
    module, fake = loaded
    plan = module.plan({"accion": "subir"})
    assert plan.summary == "Poner el volumen al 50 %."
    assert plan.changes == ("Audio interno Estéreo analógico: 40 % → 50 %",)
    fake.muted[51] = True
    plan = module.plan({"accion": "quitar_silencio"})
    assert plan.changes[0].endswith("40 % (en silencio) → 40 %") and not plan.already


@pytest.mark.parametrize(
    ("args", "volume", "muted", "said"),
    [
        ({"accion": "subir"}, 1.0, False, "El volumen ya está al máximo."),
        ({"accion": "bajar"}, 0.0, False, "El volumen ya está al mínimo."),
        ({"accion": "silenciar"}, 0.4, True, "El sonido ya está en silencio."),
        ({"accion": "poner", "porcentaje": 40}, 0.4, False, "El volumen ya está al 40 %."),
        (
            {"accion": "quitar_silencio"},
            0.4,
            False,
            "El sonido no está en silencio: el volumen está al 40 %.",
        ),
    ],
)
def test_already_like_that(
    loaded: tuple[ModuleType, FakeSound],
    args: dict[str, object],
    volume: float,
    muted: bool,
    said: str,
) -> None:
    module, fake = loaded
    fake.volume[51], fake.muted[51] = volume, muted
    assert module.plan(args).already == said


def test_it_stops_at_the_limits(loaded: tuple[ModuleType, FakeSound]) -> None:
    module, fake = loaded
    fake.volume[51] = 0.95
    module.apply({"accion": "subir"}, module.plan({"accion": "subir"}))
    assert fake.volume[51] == 1.0
    fake.volume[51] = 1.3  # ya estaba amplificado: «subir» no lo baja
    assert module.apply({"accion": "subir"}, module.plan({"accion": "subir"})).result["ya_estaba"]
    fake.volume[51] = 0.04
    module.apply({"accion": "bajar"}, module.plan({"accion": "bajar"}))
    assert fake.volume[51] == 0.0


def test_undo_goes_to_the_same_output(loaded: tuple[ModuleType, FakeSound]) -> None:
    module, fake = loaded
    args = {"accion": "silenciar"}
    plan = module.plan(args)
    module.apply(args, plan)
    fake.default = HEADSET  # después se han conectado unos auriculares
    module.undo(plan.undo_data)
    assert fake.muted[51] is False and all(change[1] == "51" for change in fake.changes)
