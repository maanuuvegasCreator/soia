"""Pruebas de system_updates con un rpm-ostree falso."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import time
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

OLD, NOW, NEW = 1_766_400_000, 1_766_486_400, 1_766_572_800  # tres días seguidos


def deployment(checksum: str, built: int, **state: bool) -> dict[str, object]:
    name = "0.1.0." + time.strftime("%Y%m%d", time.localtime(built))
    return {"checksum": checksum, "version": name, "timestamp": built} | state


def change(name: str, before: str = "", after: str = "") -> list[object]:
    detail = {}
    if before:
        detail["PreviousPackage"] = [name, before, "x86_64"]
    if after:
        detail["NewPackage"] = [name, after, "x86_64"]
    return [name, 2, detail]


PACKAGES = [
    change("bash", "5.3.0-1.fc45", "5.3.0-2.fc45"),
    change("kernel-core", "6.17.1-300.fc45", "6.17.3-300.fc45"),
    change("mesa-dri-drivers", "1:26.2.1-1.fc45", "1:26.2.1-2.fc45"),  # solo recompilado
    change("plasma-workspace", "6.5.3-1.fc45", "6.5.4-1.fc45"),
    change("nuevo", after="1.0-1"),
]


class FakeSystem:
    def __init__(self, *deployments: dict[str, object]) -> None:
        self.deployments = deployments
        self.diff: object = {"pkgdiff": PACKAGES}
        self.last_search = f"@{NOW}"
        self.asked: list[list[str]] = []

    def run(self, command: Sequence[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert kwargs.get("check") is True and "shell" not in kwargs and kwargs["timeout"]
        line = list(command)
        self.asked.append(line)
        if "status" in line:
            answer = json.dumps({"deployments": self.deployments})
        elif "diff" in line:
            if self.diff is None:
                raise subprocess.CalledProcessError(1, line)
            answer = json.dumps(self.diff)
        else:
            assert line[1] == "show", line
            answer = self.last_search + "\n"
        return subprocess.CompletedProcess(line, 0, answer, "")


@pytest.fixture
def module(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    path = Path(__file__).with_name("tool.py")
    spec = importlib.util.spec_from_file_location("system_updates_tool", path)
    assert spec and spec.loader
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    monkeypatch.setattr(loaded, "PAUSE_MARK", tmp_path / "pausa")
    return loaded


def look(
    module: ModuleType, fake: FakeSystem, monkeypatch: pytest.MonkeyPatch
) -> tuple[dict[str, object], str]:
    monkeypatch.setattr(module.subprocess, "run", fake.run)
    outcome = module.apply({}, module.plan({}))
    return dict(outcome.result), outcome.brief


def test_an_update_is_waiting_for_a_restart(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeSystem(
        deployment("nueva", NEW, staged=True),
        deployment("actual", NOW, booted=True),
        deployment("vieja", OLD),
    )
    data, text = look(module, fake, monkeypatch)
    assert data["falta_reiniciar"] is True
    assert "falta reiniciar" in text and "paquetes actualizados: 4, nuevos: 1. Entre ellos" in text
    assert "el núcleo de Linux (6.17.1 → 6.17.3); el escritorio Plasma (6.5.3 → 6.5.4)" in text
    assert "gráficos" not in text  # el mismo programa, vuelto a compilar
    diff = next(line for line in fake.asked if "diff" in line)
    assert diff[-2:] == ["actual", "nueva"]


def test_up_to_date_tells_what_the_last_one_changed(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeSystem(deployment("actual", NOW, booted=True), deployment("vieja", OLD))
    data, text = look(module, fake, monkeypatch)
    assert data["falta_reiniciar"] is False
    assert "No falta reiniciar" in text and "Desde ella ha cambiado" in text
    assert "la última vez, el " in text
    diff = next(line for line in fake.asked if "diff" in line)
    assert diff[-2:] == ["vieja", "actual"]


def test_freshly_installed(module: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeSystem(deployment("actual", NOW, booted=True))
    fake.last_search = ""
    data, text = look(module, fake, monkeypatch)
    assert data.keys() == {"version", "falta_reiniciar"}
    assert "busca solo las versiones nuevas cada día." in text


def test_chosen_to_go_back_and_paused(module: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    module.PAUSE_MARK.write_text(f"{int(time.time()) + 86400}\n", encoding="ascii")
    fake = FakeSystem(deployment("vieja", OLD), deployment("actual", NOW, booted=True))
    data, text = look(module, fake, monkeypatch)
    assert data["falta_reiniciar"] is True
    assert "arrancará otra versión" in text and "en pausa hasta el" in text


@pytest.mark.parametrize("mark", ["", "1", "mañana", "9" * 30])
def test_a_pause_that_makes_no_sense_is_not_a_pause(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch, mark: str
) -> None:
    module.PAUSE_MARK.write_text(mark, encoding="utf-8")
    fake = FakeSystem(deployment("actual", NOW, booted=True))
    assert "en_pausa_hasta" not in look(module, fake, monkeypatch)[0]


@pytest.mark.parametrize("diff", [None, {}, {"pkgdiff": [["roto"]]}, {"pkgdiff": [["a", 2, 3]]}])
def test_not_knowing_the_changes_is_not_an_error(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch, diff: object
) -> None:
    fake = FakeSystem(deployment("actual", NOW, booted=True), deployment("vieja", OLD))
    fake.diff = diff
    data, text = look(module, fake, monkeypatch)
    assert "cambios" not in data and "La versión anterior era" in text


def test_only_reads(module: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """Principio 4 y decisión 24: ni cambia de versión ni busca otra."""
    fake = FakeSystem(deployment("actual", NOW, booted=True), deployment("vieja", OLD))
    look(module, fake, monkeypatch)
    assert {tuple(line[1:3]) for line in fake.asked} == {
        ("status", "--json"),
        ("db", "diff"),
        ("show", "-P"),
    }


def test_explains_when_the_system_does_not_answer(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(command: Sequence[str], **kwargs: object) -> None:
        raise FileNotFoundError(command[0])

    monkeypatch.setattr(module.subprocess, "run", broken)
    with pytest.raises(ValueError, match="no dice qué versiones"):
        module.apply({}, module.plan({}))
