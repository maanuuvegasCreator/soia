"""Perfil del equipo según su hardware (f5-perfiles)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from soia_core.__main__ import main
from soia_core.hardware import Cpu, Hardware
from soia_core.profile import ProfileError, apply, classify, decide, read_override


def hw(ram_gib: float, cores: int, laptop: bool = False) -> Hardware:
    cpu = Cpu("x", "x86_64", cores, max(cores // 2, 1), ())
    ram = int(ram_gib * 1024)
    return Hardware(cpu, ram, ram, (), None, laptop)


@pytest.mark.parametrize(
    ("ram", "cores", "expected"),
    [
        (2, 4, "ligero"),
        (4, 8, "ligero"),
        (5.8, 4, "ligero"),  # 6 GiB nominales se ven como algo menos
        (8, 2, "ligero"),  # doble núcleo: ligero aunque tenga memoria
        (8, 4, "equilibrado"),
        (16, 4, "equilibrado"),
        (15.5, 8, "potente"),  # 16 GiB nominales
        (32, 16, "potente"),
    ],
)
def test_classify(ram: float, cores: int, expected: str) -> None:
    name, reasons = classify(hw(ram, cores))
    assert name == expected
    assert reasons and all(r.endswith(".") for r in reasons)


def test_reasons_use_a_decimal_comma() -> None:
    assert classify(hw(7.7, 4))[1] == ("Memoria: 7,7 GiB y 4 núcleos lógicos.",)


def test_unknown_hardware_is_not_light() -> None:
    # Si no se pudo leer nada, no se recorta el escritorio por error.
    assert classify(hw(0, 0))[0] == "equilibrado"


def test_override(tmp_path: Path) -> None:
    path = tmp_path / "perfil"
    assert read_override(path) == "auto"
    path.write_text("Ligero\n", encoding="utf-8")
    assert read_override(path) == "ligero"
    profile = decide(hw(32, 16), read_override(path))
    assert (profile.name, profile.forced) == ("ligero", True)
    path.write_text("", encoding="utf-8")
    assert read_override(path) == "auto"
    path.write_text("turbo", encoding="utf-8")
    with pytest.raises(ProfileError):
        read_override(path)


def test_apply_writes_and_cleans(tmp_path: Path) -> None:
    light = decide(hw(4, 4, laptop=True))
    assert light.laptop and light.files == ("baloofilerc", "kdeglobals", "kwinrc")
    apply(light, tmp_path)
    assert "AnimationDurationFactor=0.5" in (tmp_path / "xdg/kdeglobals").read_text("utf-8")
    assert "only basic indexing=true" in (tmp_path / "xdg/baloofilerc").read_text("utf-8")
    assert json.loads((tmp_path / "perfil.json").read_text("utf-8"))["name"] == "ligero"
    # Si el equipo cambia (o se fija otro perfil), no quedan restos del anterior.
    apply(decide(hw(8, 4)), tmp_path)
    assert not (tmp_path / "xdg").exists()
    apply(decide(hw(4, 4), "ninguno"), tmp_path)
    assert not (tmp_path / "xdg").exists()
    assert json.loads((tmp_path / "perfil.json").read_text("utf-8"))["name"] == "ninguno"


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    override = tmp_path / "perfil"
    override.write_text("ligero", encoding="utf-8")
    out = tmp_path / "run"
    out.mkdir()
    assert main(["perfil", "--forzar", str(override), "--aplicar", str(out)]) == 0
    assert json.loads(capsys.readouterr().out)["name"] == "ligero"
    assert (out / "xdg/kwinrc").is_file()
    override.write_text("turbo", encoding="utf-8")
    assert main(["perfil", "--forzar", str(override)]) == 1
