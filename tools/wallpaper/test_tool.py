"""Pruebas de wallpaper, incluida la del deshacer (sin tocar el escritorio de verdad).

Un Plasma de mentira responde a los tres scripts de la herramienta. Lo que importa es que
los scripts sean siempre los fijos de tool.py y que los valores vayan como literales JSON.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
from types import ModuleType

import pytest


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "wallpaper_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakePlasma:
    """Escritorios de Plasma: id → tipo de fondo e imagen, como los guarda Plasma."""

    def __init__(self, module: ModuleType, desktops: dict[int, tuple[str, str]]) -> None:
        self.module = module
        self.desktops = dict(desktops)
        self.scripts: list[str] = []
        self.fail = False

    def run(self, command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert kwargs.get("check") is True and "shell" not in kwargs
        assert command[:-1] == [
            self.module.BUSCTL,
            "--user",
            "--json=short",
            "call",
            "org.kde.plasmashell",
            "/PlasmaShell",
            "org.kde.PlasmaShell",
            "evaluateScript",
            "s",
        ]
        if self.fail:
            raise subprocess.CalledProcessError(1, command)
        script = command[-1]
        self.scripts.append(script)
        printed = ""
        if script == self.module.READ_SCRIPT:
            printed = json.dumps(
                [{"id": i, "plugin": p, "image": img} for i, (p, img) in self.desktops.items()]
            )
        elif script.startswith(self.module.SET_SCRIPT.split("%s")[0]):
            image = json.loads(script.split("var image = ", 1)[1].split(";\n", 1)[0])
            for i in self.desktops:
                self.desktops[i] = (self.module.IMAGE_PLUGIN, image)
        elif script.startswith(self.module.RESTORE_SCRIPT.split("%s")[0]):
            before = json.loads(script.split("var before = ", 1)[1].split(";\n", 1)[0])
            for b in before:
                if b["id"] in self.desktops:
                    self.desktops[b["id"]] = (b["plugin"], b["image"])
        else:
            raise AssertionError(f"script desconocido: {script!r}")
        stdout = json.dumps({"type": "s", "data": [printed]})
        return subprocess.CompletedProcess(command, 0, stdout=stdout, stderr="")


def _plasma(
    monkeypatch: pytest.MonkeyPatch, desktops: dict[int, tuple[str, str]]
) -> tuple[ModuleType, FakePlasma]:
    module = _load()
    plasma = FakePlasma(module, desktops)
    monkeypatch.setattr(module.subprocess, "run", plasma.run)
    return module, plasma


SOIA = "file:///usr/share/wallpapers/SOIA/"
PHOTO = "file:///home/ana/Imágenes/playa.jpg"


def test_black_background_and_undo(monkeypatch: pytest.MonkeyPatch) -> None:
    module, plasma = _plasma(
        monkeypatch, {1: ("org.kde.image", PHOTO), 7: ("org.kde.slideshow", "")}
    )
    plan = module.plan({"fondo": "negro"})
    assert plasma.scripts == [module.READ_SCRIPT]  # plan solo lee
    assert plan.changes == (
        "Fondo de pantalla: una imagen propia, otro tipo de fondo (p. ej. un pase de "
        "diapositivas) → negro",
    )

    outcome = module.apply({"fondo": "negro"}, plan)
    black = "file:///usr/share/wallpapers/SOIA-Negro/"
    assert outcome.result == {"fondo": "negro"}
    assert plasma.desktops == {1: ("org.kde.image", black), 7: ("org.kde.image", black)}

    module.undo(plan.undo_data)
    # El pase de diapositivas vuelve con su tipo; su configuración no se tocó nunca. La imagen
    # del tipo «imagen», que no se ve, queda en la de S.O.I.A. en vez de vacía.
    assert plasma.desktops == {1: ("org.kde.image", PHOTO), 7: ("org.kde.slideshow", SOIA)}


def test_undo_without_chosen_image_puts_the_soia_one(monkeypatch: pytest.MonkeyPatch) -> None:
    module, plasma = _plasma(monkeypatch, {1: ("org.kde.image", "")})
    plan = module.plan({"fondo": "azul"})
    assert "el del tema → azul" in plan.changes[0]
    module.apply({"fondo": "azul"}, plan)
    module.undo(plan.undo_data)
    assert plasma.desktops == {1: ("org.kde.image", SOIA)}


def test_already_there(monkeypatch: pytest.MonkeyPatch) -> None:
    module, plasma = _plasma(monkeypatch, {1: ("org.kde.image", SOIA)})
    plan = module.plan({"fondo": "soia"})
    assert plan.already and not module.plan({"fondo": "negro"}).already
    assert module.apply({"fondo": "soia"}, plan).result["ya_estaba"] is True
    assert all(s == module.READ_SCRIPT for s in plasma.scripts)


def test_undo_skips_desktops_that_no_longer_exist(monkeypatch: pytest.MonkeyPatch) -> None:
    module, plasma = _plasma(monkeypatch, {1: ("org.kde.image", PHOTO), 2: ("org.kde.image", "")})
    plan = module.plan({"fondo": "verde"})
    module.apply({"fondo": "verde"}, plan)
    del plasma.desktops[2]
    plasma.desktops[3] = ("org.kde.image", "nuevo")
    module.undo(plan.undo_data)
    assert plasma.desktops == {1: ("org.kde.image", PHOTO), 3: ("org.kde.image", "nuevo")}


def test_values_go_as_json_literals(monkeypatch: pytest.MonkeyPatch) -> None:
    """Una imagen con comillas o saltos de línea no puede salirse del literal del script."""
    tricky = 'file:///home/ana/a"; desktops().forEach(function(d){});\n"'
    module, plasma = _plasma(monkeypatch, {1: ("org.kde.image", tricky)})
    plan = module.plan({"fondo": "morado"})
    module.apply({"fondo": "morado"}, plan)
    module.undo(plan.undo_data)
    assert plasma.desktops == {1: ("org.kde.image", tricky)}
    restore = plasma.scripts[-1]
    assert json.dumps(tricky) in restore and '\n"' not in restore.split("var before = ")[1]


@pytest.mark.parametrize(
    "bad",
    [
        [],
        "no",
        [{"id": "1", "plugin": "org.kde.image", "image": ""}],
        [{"id": True, "plugin": "org.kde.image", "image": ""}],
        [{"id": 1, "plugin": 'x"; evil()', "image": ""}],
        [{"id": 1, "plugin": "org.kde.image", "image": "x" * 5000}],
        [{"id": i, "plugin": "org.kde.image", "image": ""} for i in range(100)],
    ],
)
def test_undo_rejects_bad_history(monkeypatch: pytest.MonkeyPatch, bad: object) -> None:
    module, plasma = _plasma(monkeypatch, {1: ("org.kde.image", PHOTO)})
    with pytest.raises(ValueError):
        module.undo({"escritorios": bad})
    assert plasma.scripts == []


def test_plasma_not_answering_is_a_normal_error(monkeypatch: pytest.MonkeyPatch) -> None:
    module, plasma = _plasma(monkeypatch, {1: ("org.kde.image", PHOTO)})
    plasma.fail = True
    with pytest.raises(ValueError, match="Plasma no responde"):
        module.plan({"fondo": "negro"})


def test_backgrounds_exist_in_the_image() -> None:
    """Cada fondo del catálogo es un paquete de Plasma de la imagen, y están todos."""
    module = _load()
    manifest = (Path(__file__).with_name("manifest.toml")).read_text("utf-8")
    for name in module.BACKGROUNDS:
        assert f'"{name}"' in manifest
    wallpapers = Path(__file__).parents[2] / "image/system_files/usr/share/wallpapers"
    for package in module.BACKGROUNDS.values():
        metadata = json.loads((wallpapers / package / "metadata.json").read_text("utf-8"))
        assert metadata["KPlugin"]["Id"] == package
        images = list((wallpapers / package / "contents/images").iterdir())
        assert images and all(
            i.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" or i.suffix == ".jpg" for i in images
        )
