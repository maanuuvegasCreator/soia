"""Un PipeWire de mentira para las pruebas del sonido: contesta a `pw-dump` y a `wpctl`."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence

SPEAKERS = "alsa_output.pci-0000_00_1f.3.analog-stereo"
SCREEN = "alsa_output.pci-0000_01_00.1.hdmi-stereo"
HEADSET = "bluez_output.AA_BB_CC.1"


def _node(number: int, name: str, title: str, **props: str) -> dict[str, object]:
    fixed = {"media.class": "Audio/Sink", "node.name": name, "node.description": title}
    return {"id": number, "type": "PipeWire:Interface:Node", "info": {"props": fixed | props}}


class FakeSound:
    def __init__(self) -> None:
        self.nodes = {
            51: _node(51, SPEAKERS, "Audio interno Estéreo analógico"),
            52: _node(52, SCREEN, "HDA NVidia HDMI", **{"device.api": "alsa"}),
            60: _node(60, HEADSET, "JBL Tune 520BT", **{"device.api": "bluez5"}),
        }
        self.default = SPEAKERS
        self.volume = {51: 0.4, 52: 1.0, 60: 0.55}
        self.muted = {51: False, 52: False, 60: False}
        self.changes: list[list[str]] = []
        self.broken = False

    def run(self, command: Sequence[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert kwargs.get("check") is True and "shell" not in kwargs
        env = kwargs["env"]
        assert isinstance(env, dict) and env["LC_ALL"] == "C.UTF-8"
        if self.broken:
            raise subprocess.CalledProcessError(2, list(command))
        return subprocess.CompletedProcess(list(command), 0, self._answer(list(command)), "")

    def _answer(self, command: list[str]) -> str:
        if command == ["/usr/bin/pw-dump"]:
            entry = {"subject": 0, "key": "default.audio.sink", "value": {"name": self.default}}
            microphone = _node(70, "alsa_input.usb", "Micrófono", **{"media.class": "Audio/Source"})
            metadata = {"id": 33, "metadata": [entry]}
            return json.dumps([{"id": 0}, metadata, microphone, *self.nodes.values()])
        assert command[0] == "/usr/bin/wpctl"
        number = int(command[2])
        if command[1] == "get-volume":
            muted = " [MUTED]" if self.muted[number] else ""
            return f"Volume: {self.volume[number]:.2f}{muted}\n"
        self.changes.append(command[1:])
        if command[1] == "set-volume":
            self.volume[number] = float(command[3])
        elif command[1] == "set-mute":
            self.muted[number] = command[3] == "1"
        else:
            assert command[1] == "set-default"
            info = self.nodes[number]["info"]
            assert isinstance(info, dict)
            self.default = info["props"]["node.name"]
        return ""
