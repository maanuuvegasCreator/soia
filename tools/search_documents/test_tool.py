"""Pruebas de search_documents y de añadir y quitar carpetas, con sus deshacer."""

from __future__ import annotations

import importlib.util
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest
from soia_core.llm import LlmError
from soia_core.search import Index
from soia_core.tool import ArgumentError

TOOLS = Path(__file__).resolve().parents[1]
WORDS = ["perro", "vacuna", "factura", "luz"]


class FakeEmbedder:
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[float(t.casefold().count(w)) for w in WORDS] + [0.01] for t in texts]


def _module(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"{name}_tool", TOOLS / name / "tool.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / ".local" / "share"))
    docs = tmp_path / "Documentos"
    docs.mkdir()
    (docs / "perro.txt").write_text("Vacuna del perro: marzo.", "utf-8")
    (docs / "luz.md").write_text("Factura de la luz.", "utf-8")
    (tmp_path / "Trabajo").mkdir()
    return tmp_path


def _search(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    module = _module("search_documents")
    monkeypatch.setattr(module, "embedder", FakeEmbedder)
    monkeypatch.setattr(module, "ready", lambda: True)
    return module


def test_without_model_says_how_to_enable(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add = _module("add_search_folder")
    monkeypatch.setattr(add, "ready", lambda: False)
    added = add.apply({"carpeta": "Documentos"}, add.plan({"carpeta": "Documentos"})).result
    assert "soia-ia busqueda activar" in added["aviso"]
    assert Index().folders() == [str((home / "Documentos").resolve())]  # queda apuntada

    search = _module("search_documents")
    monkeypatch.setattr(search, "ready", lambda: False)
    monkeypatch.setattr(search, "embedder", lambda: pytest.fail("no debe usar el motor"))
    args = {"consulta": "vacuna"}
    result = search.apply(args, search.plan(args)).result
    assert result == {"aviso": added["aviso"]}
    assert Index().files() == []  # sin modelo no se ha leído nada


def test_search_without_folders_says_how(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    search = _search(monkeypatch)
    args = {"consulta": "vacuna del perro"}
    result = search.apply(args, search.plan(args)).result
    assert result["carpetas"] == [] and "busca también en Documentos" in result["aviso"]
    assert not Index().path.exists()


def test_add_search_and_undo(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add = _module("add_search_folder")
    plan = add.plan({"carpeta": "documentos"})
    assert plan.summary == "Añadir «~/Documentos» a la búsqueda de documentos."
    assert "(2;" in plan.changes[0] and Index().folders() == []  # plan no cambia nada
    outcome = add.apply({"carpeta": "documentos"}, plan)
    assert Index().folders() == [str((home / "Documentos").resolve())]

    search = _search(monkeypatch)
    args = {"consulta": "¿cuándo toca la vacuna del perro?"}
    found = search.apply(args, search.plan(args))
    result = found.result
    assert found.brief and "«~/Documentos/perro.txt»: " in found.brief
    assert result["carpetas"] == ["~/Documentos"]
    assert result["resultados"][0]["archivo"] == "~/Documentos/perro.txt"
    assert "aviso" not in result

    add.undo(outcome.undo_data)
    assert Index().folders() == [] and Index().files() == []


def test_add_twice_undo_keeps_the_first(home: Path) -> None:
    add = _module("add_search_folder")
    first = add.apply({"carpeta": "Documentos"}, add.plan({"carpeta": "Documentos"}))
    second = add.apply({"carpeta": "Documentos"}, add.plan({"carpeta": "Documentos"}))
    assert second.result["ya_estaba"] is True
    add.undo(second.undo_data)
    assert len(Index().folders()) == 1
    add.undo(first.undo_data)
    assert Index().folders() == []


@pytest.mark.parametrize("bad", ["", ".ssh", "../..", "NoExiste"])
def test_add_refuses_bad_folders(home: Path, bad: str) -> None:
    with pytest.raises(ArgumentError):
        _module("add_search_folder").plan({"carpeta": bad})


def test_remove_and_undo(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add = _module("add_search_folder")
    for name in ("Documentos", "Trabajo"):
        add.apply({"carpeta": name}, add.plan({"carpeta": name}))
    search = _search(monkeypatch)
    search.apply({"consulta": "perro"}, search.plan({"consulta": "perro"}))
    assert len(Index().files()) == 2

    remove = _module("remove_search_folder")
    plan = remove.plan({"carpeta": "documentos"})
    assert plan.summary == "Quitar «~/Documentos» de la búsqueda de documentos."
    assert remove.apply({"carpeta": "documentos"}, plan).result == {"quitada": "~/Documentos"}
    assert [Path(f).name for f in Index().folders()] == ["Trabajo"] and Index().files() == []

    remove.undo(plan.undo_data)
    assert sorted(Path(f).name for f in Index().folders()) == ["Documentos", "Trabajo"]


def test_remove_unknown_lists_the_folders(home: Path) -> None:
    add = _module("add_search_folder")
    add.apply({"carpeta": "Trabajo"}, add.plan({"carpeta": "Trabajo"}))
    with pytest.raises(ArgumentError, match="«~/Trabajo»"):
        _module("remove_search_folder").plan({"carpeta": "Documentos"})


def test_search_engine_missing_is_a_normal_error(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    add = _module("add_search_folder")
    add.apply({"carpeta": "Documentos"}, add.plan({"carpeta": "Documentos"}))
    search = _module("search_documents")

    class Broken:
        def embed(self, texts: Sequence[str]) -> list[list[float]]:
            raise LlmError("no se puede hablar con el motor de búsqueda")

    monkeypatch.setattr(search, "embedder", Broken)
    monkeypatch.setattr(search, "ready", lambda: True)
    with pytest.raises(ValueError, match="no está lista"):
        search.apply({"consulta": "perro"}, search.plan({"consulta": "perro"}))


def test_brief_tells_the_text_of_the_closest_ones_only() -> None:
    search = _module("search_documents")

    def told(*scores: float) -> str:
        hits = [(f"~/Documentos/{n}.txt", f"texto {n}", score) for n, score in enumerate(scores)]
        return str(search.brief(["~/Documentos"], hits, 7))

    # Uno destaca (notas medidas en la VM): los demás no se cuentan.
    text = told(0.39, 0.18, 0.14, 0.14, 0.11)
    assert "texto 0" in text and text.count("texto") == 1
    # De los siguientes se dice el nombre: puede hacer falta más de un papel.
    assert "Se parecen menos: «~/Documentos/1.txt», «~/Documentos/2.txt»." in text
    assert "Faltan 7 documentos" in text
    # Varios parecidos: se cuentan, con un tope.
    assert told(0.39, 0.29, 0.26).count("texto") == 2
    assert "Se parecen menos" not in told(0.39, 0.29)
    assert told(0.5, 0.5, 0.5, 0.5, 0.5).count("texto") == search.TOLD
    # Ninguno se parece (nota cero o negativa): al menos el primero.
    assert told(-0.1, -0.2).count("texto") == 1
    assert "ningún documento parecido en ~/Documentos" in search.brief(["~/Documentos"], [], 0)
