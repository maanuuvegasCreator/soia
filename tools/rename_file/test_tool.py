"""Pruebas de rename_file, con una carpeta personal de mentira, incluida la del deshacer."""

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
    spec = importlib.util.spec_from_file_location("rename_file_tool", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("que", "nombre", "path"),
    [
        ("la foto del gato", "Mi gato", "Descargas/Mi gato.jpg"),  # conserva la extensión
        ("gato.jpg", "«minino.jpg»", "Descargas/minino.jpg"),
        ("el informe", "informe v1.2", "Documentos/informe v1.2.docx"),
        ("la carpeta casa", "Hogar", "Documentos/Hogar/gastos.ods"),
    ],
)
def test_rename_and_undo(home: Path, tool: ModuleType, que: str, nombre: str, path: str) -> None:
    before = tree(home)
    plan = tool.plan({"que": que, "nombre": nombre})
    assert tree(home) == before
    tool.apply(plan.fixed_arguments, tool.plan(plan.fixed_arguments))
    assert path in tree(home)
    tool.undo(plan.undo_data)
    assert tree(home) == before


@pytest.mark.parametrize(
    ("que", "nombre", "why"),
    [
        ("el informe", "informe anual", "ya hay otro que se llama"),
        ("las facturas", "facturas", "hay 2 archivos así"),
        ("la foto del gato", "../gato", "no vale como nombre"),
        ("la foto del gato", ".gato", "no vale como nombre"),
        ("~/Documentos", "Papeles", "no se cambia"),
    ],
)
def test_refused(home: Path, tool: ModuleType, que: str, nombre: str, why: str) -> None:
    with pytest.raises(ArgumentError, match=why):
        tool.plan({"que": que, "nombre": nombre})


def test_already_called_that(home: Path, tool: ModuleType) -> None:
    with pytest.raises(NothingToDo, match=r"Ya se llama «gato\.jpg»"):
        tool.plan({"que": "la foto del gato", "nombre": "gato"})


@pytest.mark.parametrize(
    ("request_", "args"),
    [
        (
            "Cambia el nombre de informe.docx a informe final",
            {"que": "informe.docx", "nombre": "informe final"},
        ),
        ("renombra la foto del gato como Minino", {"que": "la foto del gato", "nombre": "Minino"}),
        ("cambia el nombre del equipo a pepe", None),
        ("renombra las facturas como facturas de casa", None),
    ],
)
def test_clear_phrases(
    home: Path, tool: ModuleType, request_: str, args: dict[str, str] | None
) -> None:
    assert tool.understand(request_) == args
