"""Pruebas de organize_folder, con una carpeta personal de mentira, incluida la del deshacer."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from soia_core.tool import ArgumentError
from tests import fake_home
from tests.fake_home import tree


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    return fake_home.make(tmp_path, monkeypatch)


@pytest.fixture
def tool() -> ModuleType:
    path = Path(__file__).with_name("tool.py")
    spec = importlib.util.spec_from_file_location("organize_folder_tool", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_organize_and_undo(home: Path, tool: ModuleType) -> None:
    (home / "Descargas/Imágenes").mkdir()  # si ya la tiene, se usa
    before = tree(home)
    args = {"carpeta": "descargas"}
    plan = tool.plan(args)
    assert plan.summary == "Ordenar ~/Descargas: 5 archivos sueltos, por tipo."
    assert plan.changes == ("Documentos: 2", "Imágenes: 2", "Programas: 1")
    assert tree(home) == before and not plan.already
    assert tool.apply(args, plan).result == {"movidos": 5}
    after = tree(home)
    assert {name for name in after if name.startswith("Descargas/")} == {
        "Descargas/Documentos/Factura agua.pdf",
        "Descargas/Documentos/factura-luz-noviembre.pdf",
        "Descargas/Imágenes/gato.jpg",
        "Descargas/Imágenes/perro.PNG",
        "Descargas/Programas/instalador.iso",
        "Descargas/cosa.xyz",  # no se sabe qué es: se queda
        "Descargas/pelicula.mkv.part",  # aún se está descargando
        "Descargas/viejo/apuntes.txt",  # lo que ya está en una carpeta no se toca
    }
    assert tool.plan(args).already == "En ~/Descargas no hay nada suelto que ordenar."
    tool.undo(plan.undo_data)
    assert tree(home) == before
    assert (home / "Descargas/Imágenes").is_dir() and not (home / "Descargas/Programas").exists()


def test_not_the_whole_home(home: Path, tool: ModuleType) -> None:
    with pytest.raises(ArgumentError, match="entera no se ordena"):
        tool.plan({"carpeta": "mi carpeta personal"})


@pytest.mark.parametrize(
    ("request_", "carpeta"),
    [
        ("Ordena Descargas", "Descargas"),
        ("¿Puedes organizarme la carpeta de Descargas?", None),
        ("organiza la carpeta de descargas, por favor", "la carpeta de descargas"),
        ("ordena mi escritorio", "mi escritorio"),
        ("ordena esta lista", None),
        ("ordena la carpeta personal", None),
    ],
)
def test_clear_phrases(home: Path, tool: ModuleType, request_: str, carpeta: str | None) -> None:
    assert tool.understand(request_) == ({"carpeta": carpeta} if carpeta else None)
