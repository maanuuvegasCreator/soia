"""Pruebas de move_files, con una carpeta personal de mentira, incluida la del deshacer."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from soia_core.tool import ArgumentError, NothingToDo
from tests import fake_home
from tests.fake_home import tree


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    return fake_home.make(tmp_path, monkeypatch)


@pytest.fixture
def tool() -> ModuleType:
    path = Path(__file__).with_name("tool.py")
    spec = importlib.util.spec_from_file_location("move_files_tool", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_move_and_undo(home: Path, tool: ModuleType) -> None:
    before = tree(home)
    plan = tool.plan({"que": "las fotos de Descargas", "destino": "Imágenes"})
    assert plan.summary == "Mover 2 archivos a ~/Imágenes."
    assert plan.changes == ("De ~/Descargas", "perro.PNG, gato.jpg")
    assert tree(home) == before
    assert tool.apply({}, plan).result == {"movidos": 2, "carpeta": "~/Imágenes"}
    assert "Imágenes/gato.jpg" in tree(home) and "Descargas/gato.jpg" not in tree(home)
    tool.undo(plan.undo_data)
    assert tree(home) == before


def test_what_is_shown_is_what_is_moved(home: Path, tool: ModuleType) -> None:
    """Otra foto que llegue mientras la persona se lo piensa no se mueve."""
    plan = tool.plan({"que": "las fotos de Descargas", "destino": "Documentos/Fotos nuevas"})
    assert "Se crea la carpeta ~/Documentos/Fotos nuevas" in plan.changes
    (home / "Descargas/otra.jpg").write_text("otra", encoding="utf-8")
    again = tool.plan(plan.fixed_arguments)
    assert again.undo_data == plan.undo_data
    tool.apply(plan.fixed_arguments, again)
    assert (home / "Descargas/otra.jpg").exists()
    assert (home / "Documentos/Fotos nuevas/gato.jpg").exists()
    tool.undo(again.undo_data)
    assert not (home / "Documentos/Fotos nuevas").exists()


def test_one_with_the_same_name(home: Path, tool: ModuleType) -> None:
    (home / "Imágenes/gato.jpg").write_text("otro gato", encoding="utf-8")
    plan = tool.plan({"que": "~/Descargas/gato.jpg", "destino": "Imágenes"})
    assert plan.summary == "Mover el archivo «gato.jpg» a ~/Imágenes."
    assert plan.changes[-1] == "Ya hay otros con ese nombre: se llamarán gato (2).jpg"
    tool.apply({}, plan)
    assert (home / "Imágenes/gato.jpg").read_text(encoding="utf-8") == "otro gato"


def test_already_there_or_not_clear(home: Path, tool: ModuleType) -> None:
    with pytest.raises(NothingToDo, match="Ya está en ~/Descargas"):
        tool.plan({"que": "la foto del gato", "destino": "Descargas"})
    with pytest.raises(ArgumentError, match="hay 2 archivos así"):
        tool.plan({"que": "la factura", "destino": "Documentos"})
    with pytest.raises(ArgumentError, match="no hay ninguna carpeta «Facturas»"):
        tool.plan({"que": "las facturas", "destino": "Facturas"})


@pytest.mark.parametrize(
    ("request_", "args"),
    [
        (
            "Mueve las fotos de Descargas a Imágenes",
            {"que": "las fotos de Descargas", "destino": "Imágenes"},
        ),
        (
            "pasa lo último que he descargado al escritorio",
            {"que": "lo último que he descargado", "destino": "escritorio"},
        ),
        ("guarda el contrato en Documentos", {"que": "el contrato", "destino": "Documentos"}),
        ("mueve la factura a Documentos", None),  # hay dos: que lo pregunte el modelo
        ("pasa la foto del gato a blanco y negro", None),
        ("mueve la ventana a la izquierda", None),
        ("guarda el documento", None),
    ],
)
def test_clear_phrases(
    home: Path, tool: ModuleType, request_: str, args: dict[str, str] | None
) -> None:
    assert tool.understand(request_) == args
