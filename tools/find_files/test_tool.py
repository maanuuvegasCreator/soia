"""Pruebas de find_files, con una carpeta personal de mentira."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from tests import fake_home
from tests.fake_home import tree


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    return fake_home.make(tmp_path, monkeypatch)


@pytest.fixture
def tool() -> ModuleType:
    path = Path(__file__).with_name("tool.py")
    spec = importlib.util.spec_from_file_location("find_files_tool", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_one_file(home: Path, tool: ModuleType) -> None:
    before = tree(home)
    args = {"que": "la foto del gato"}
    outcome = tool.apply(args, tool.plan(args))
    assert outcome.brief == "Es gato.jpg, en ~/Descargas (1 KB, 21/12/2026)."
    assert outcome.result == {"encontrados": 1, "archivos": ["~/Descargas/gato.jpg"]}
    assert tree(home) == before


def test_several_and_none(home: Path, tool: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tool, "SHOWN", 2)
    args = {"que": "fotos"}
    brief = tool.apply(args, tool.plan(args)).brief
    assert brief.startswith("Hay 5:\n- ") and brief.endswith("\nY 3 más.")
    nothing = {"que": "la foto del unicornio"}
    assert "No hay ningún archivo así" in tool.apply(nothing, tool.plan(nothing)).brief


@pytest.mark.parametrize(
    ("request_", "que"),
    [
        ("¿Dónde está la foto del gato?", "la foto del gato"),
        ("Oye, búscame los PDF de Descargas, por favor", "los PDF de Descargas"),
        ("¿Qué es lo último que he descargado?", "lo último que he descargado"),
        ("encuentra la carpeta Casa", "la carpeta Casa"),
        ("busca la factura del agua", None),  # puede estar escrito dentro: que elija el modelo
        ("busca la foto del unicornio", None),  # si no la hay, que lo cuente el modelo
        ("busca una foto", None),
        ("busca recetas de tortilla", None),
        ("¿dónde está Teruel?", None),
        ("no busques la foto del gato", None),
    ],
)
def test_clear_phrases(home: Path, tool: ModuleType, request_: str, que: str | None) -> None:
    assert tool.understand(request_) == ({"que": que} if que else None)
