"""El sonido del equipo (f10-sonido), con un PipeWire falso."""

from __future__ import annotations

import pytest

from soia_core import sound
from soia_core.sound import Level, SoundError
from tests.fake_sound import HEADSET, SCREEN, SPEAKERS, FakeSound


@pytest.fixture
def pipewire(monkeypatch: pytest.MonkeyPatch) -> FakeSound:
    fake = FakeSound()
    monkeypatch.setattr("soia_core.sound.subprocess.run", fake.run)
    return fake


def test_outputs_and_the_one_in_use(pipewire: FakeSound) -> None:
    found, default = sound.outputs()
    assert [o.name for o in found] == [SPEAKERS, SCREEN, HEADSET]  # el micrófono no es una salida
    assert default is not None and default.title == "Audio interno Estéreo analógico"
    assert sound.current() == default


@pytest.mark.parametrize(
    ("wanted", "expected"),
    [
        ("los altavoces", [SPEAKERS]),
        ("el monitor", [SCREEN]),
        ("la tele", [SCREEN]),
        ("HDMI", [SCREEN]),
        ("los cascos", [HEADSET]),
        ("auriculares", [HEADSET]),
        ("el altavoz bluetooth", [HEADSET]),
        ("JBL", [HEADSET]),
        ("mi jbl tune", [HEADSET]),
        ("el tostador", []),
        ("", []),
    ],
)
def test_find_what_the_person_said(pipewire: FakeSound, wanted: str, expected: list[str]) -> None:
    assert [o.name for o in sound.find(wanted, sound.outputs()[0])] == expected


def test_level(pipewire: FakeSound) -> None:
    speakers = sound.by_name(SPEAKERS)
    assert sound.level(speakers) == Level(40, muted=False)
    sound.set_level(speakers, Level(25, muted=True))
    assert sound.level(speakers) == Level(25, muted=True)
    assert pipewire.changes == [["set-volume", "51", "0.25"], ["set-mute", "51", "1"]]
    with pytest.raises(SoundError):
        sound.set_level(speakers, Level(400, muted=False))


def test_without_sound_it_says_so(pipewire: FakeSound) -> None:
    with pytest.raises(SoundError, match="ya no está conectada"):
        sound.by_name("otra")
    pipewire.nodes = {}
    with pytest.raises(SoundError, match="ninguna salida"):
        sound.current()
    pipewire.broken = True
    with pytest.raises(SoundError, match="no tiene sonido"):
        sound.current()
