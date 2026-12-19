"""Pruebas de la búsqueda semántica local (f6-busqueda-semantica), con un modelo falso."""

from __future__ import annotations

import os
import stat
import sys
import zipfile
from collections.abc import Sequence
from pathlib import Path

import pytest

from soia_core.llm import LlmError
from soia_core.search import (
    DOCUMENT_PREFIX,
    QUERY_PREFIX,
    Index,
    Indexer,
    SearchError,
    chunks,
    command,
    read_document,
    resolve_folder,
    shown,
    walk,
)

WORDS = ["perro", "vacuna", "factura", "luz", "receta", "tortilla", "viaje", "roma", "contrato"]


class FakeEmbedder:
    """Un vector por palabra clave: lo que comparte la consulta con el trozo, se parece."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        out = []
        for text in texts:
            lower = text.casefold()
            out.append([float(lower.count(w)) for w in WORDS] + [0.01])
        return out


def _odt(path: Path, paragraphs: list[str]) -> None:
    ns = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    body = "".join(f"<text:p>{p}</text:p>" for p in paragraphs)
    xml = f'<office:document-content xmlns:text="{ns}" xmlns:office="o"><office:body>{body}'
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("content.xml", xml + "</office:body></office:document-content>")


def _docx(path: Path, paragraphs: list[str]) -> None:
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "word/document.xml", f'<w:document xmlns:w="{ns}"><w:body>{body}</w:body></w:document>'
        )


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / ".local" / "share"))
    docs = tmp_path / "Documentos"
    (docs / "Casa").mkdir(parents=True)
    (docs / "Casa" / "perro.txt").write_text("La próxima vacuna del perro es en marzo.", "utf-8")
    (docs / "factura.md").write_text("# Factura de la luz\nImporte: 40 euros.", "utf-8")
    _odt(docs / "receta.odt", ["Receta de tortilla", "Huevos y patatas."])
    _docx(docs / "viaje.docx", ["Viaje a Roma", "Hotel reservado."])
    (docs / "foto.jpg").write_bytes(b"\xff\xd8")  # no se lee
    (docs / ".oculto.txt").write_text("perro secreto", "utf-8")
    (docs / ".git").mkdir()
    (docs / ".git" / "nota.txt").write_text("perro", "utf-8")
    (tmp_path / "Imágenes").mkdir()
    (tmp_path / ".ssh").mkdir()
    return tmp_path


def test_reads_the_supported_formats(home: Path) -> None:
    docs = home / "Documentos"
    assert "vacuna del perro" in read_document(docs / "Casa" / "perro.txt")
    assert read_document(docs / "receta.odt") == "Receta de tortilla\nHuevos y patatas."
    assert read_document(docs / "viaje.docx") == "Viaje a Roma\nHotel reservado."
    broken = docs / "roto.docx"
    broken.write_bytes(b"no es un zip")
    assert read_document(broken) == ""


def test_walk_skips_hidden_and_other_files(home: Path) -> None:
    names = sorted(Path(p).name for p, _, _ in walk(home / "Documentos"))
    assert names == ["factura.md", "perro.txt", "receta.odt", "viaje.docx"]


@pytest.mark.skipif(sys.platform == "win32", reason="enlaces simbólicos")
def test_walk_does_not_follow_links(home: Path) -> None:
    secret = home / "secreto"
    secret.mkdir()
    (secret / "clave.txt").write_text("perro", "utf-8")
    (home / "Documentos" / "enlace").symlink_to(secret)
    (home / "Documentos" / "clave.txt").symlink_to(secret / "clave.txt")
    assert all("clave" not in p for p, _, _ in walk(home / "Documentos"))


def test_chunks() -> None:
    text = "\n".join(" ".join(f"p{i}w{j}" for j in range(100)) for i in range(6))
    pieces = chunks(text, words=250)
    assert all(len(p.split()) <= 250 for p in pieces)
    assert " ".join(pieces).split() == text.split()
    assert chunks("") == []


@pytest.mark.parametrize(
    ("asked", "expected"),
    [
        ("Documentos", "Documentos"),
        ("documentos", "Documentos"),
        ("~/Documentos/Casa", "Casa"),
        ("imagenes", "Imágenes"),
        ("/Documentos/", "Documentos"),
    ],
)
def test_resolve_folder(home: Path, asked: str, expected: str) -> None:
    assert resolve_folder(asked).name == expected


@pytest.mark.parametrize(
    ("asked", "error"),
    [
        ("", "carpeta personal entera"),
        ("~", "carpeta personal entera"),
        (".ssh", "ocultas"),
        ("Documentos/../..", "dentro de la carpeta personal"),
        ("Documentos/.git", "ocultas"),
        ("NoExiste", "no existe"),
    ],
)
def test_resolve_folder_refuses(home: Path, asked: str, error: str) -> None:
    with pytest.raises(SearchError, match=error):
        resolve_folder(asked)


def test_nothing_is_indexed_by_default(home: Path) -> None:
    index = Index()
    embedder = FakeEmbedder()
    assert index.folders() == [] and index.search(embedder, "perro") == []
    assert not index.path.exists()  # ni siquiera se crea el archivo
    assert embedder.calls == []


def test_index_and_search(home: Path) -> None:
    index = Index()
    assert index.add_folder(resolve_folder("Documentos"))
    embedder = FakeEmbedder()
    assert index.refresh(embedder) == 0
    assert all(t.startswith(DOCUMENT_PREFIX) for call in embedder.calls for t in call)
    status = index.status()
    assert status.files == 4 and status.pending == 0
    hits = index.search(embedder, "¿cuándo toca la vacuna del perro?")
    assert embedder.calls[-1] == [QUERY_PREFIX + "¿cuándo toca la vacuna del perro?"]
    assert Path(hits[0].path).name == "perro.txt" and "vacuna" in hits[0].snippet
    assert shown(hits[0].path) == "~/Documentos/Casa/perro.txt"
    assert Path(index.search(embedder, "receta de tortilla")[0].path).name == "receta.odt"


def test_refresh_only_reads_what_changed(home: Path) -> None:
    index = Index()
    index.add_folder(resolve_folder("Documentos"))
    embedder = FakeEmbedder()
    index.refresh(embedder)
    embedder.calls.clear()
    assert index.refresh(embedder) == 0 and embedder.calls == []  # nada nuevo

    note = home / "Documentos" / "contrato.txt"
    note.write_text("Contrato del piso.", "utf-8")
    (home / "Documentos" / "factura.md").unlink()
    index.refresh(embedder)
    assert len(embedder.calls) == 1 and "Contrato" in embedder.calls[0][0]
    names = sorted(Path(p).name for p in index.files())
    assert names == ["contrato.txt", "perro.txt", "receta.odt", "viaje.docx"]
    assert all(Path(h.path).name != "factura.md" for h in index.search(embedder, "factura luz"))


def test_refresh_stops_at_the_deadline_and_continues_later(home: Path) -> None:
    index = Index()
    index.add_folder(resolve_folder("Documentos"))
    ticks = iter([0.0, 0.0, 5.0, 5.0, 5.0])
    assert index.refresh(FakeEmbedder(), deadline=1.0, clock=lambda: next(ticks)) == 2
    assert index.status().pending == 2
    assert index.refresh(FakeEmbedder()) == 0 and index.status().files == 4


def test_add_twice_or_inside_and_remove(home: Path) -> None:
    index = Index()
    docs = resolve_folder("Documentos")
    assert index.add_folder(docs)
    assert not index.add_folder(docs)
    assert not index.add_folder(resolve_folder("Documentos/Casa"))  # ya está dentro
    embedder = FakeEmbedder()
    index.refresh(embedder)
    assert index.remove_folder(str(docs))
    assert not index.remove_folder(str(docs))
    assert index.folders() == [] and index.files() == []
    assert index.search(embedder, "perro") == []
    with index._db() as db:
        assert db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0] == 0


def test_clear_deletes_everything(home: Path) -> None:
    index = Index()
    index.add_folder(resolve_folder("Documentos"))
    index.refresh(FakeEmbedder())
    index.clear()
    assert not index.path.exists() and index.folders() == []


@pytest.mark.skipif(os.name == "nt", reason="permisos POSIX")
def test_index_is_private(home: Path) -> None:
    index = Index()
    index.add_folder(resolve_folder("Documentos"))
    assert stat.S_IMODE(index.directory.stat().st_mode) == 0o700
    assert stat.S_IMODE(index.path.stat().st_mode) == 0o600


def test_indexer_does_nothing_without_folders(home: Path) -> None:
    def no_engine() -> FakeEmbedder:
        raise AssertionError("sin carpetas no se carga el motor")

    assert Indexer(Index(), no_engine).run_once() == 0
    assert not Index().path.exists()


def test_indexer_reads_and_survives_a_missing_engine(home: Path) -> None:
    index = Index()
    index.add_folder(resolve_folder("Documentos"))

    class Broken:
        def embed(self, texts: Sequence[str]) -> list[list[float]]:
            raise LlmError("sin motor")

    assert Indexer(index, Broken).run_once() is None
    assert Indexer(index, FakeEmbedder).run_once() == 0
    assert index.status().files == 4


def test_command_shows_and_deletes(home: Path) -> None:
    index = Index()
    index.add_folder(resolve_folder("Documentos"))
    index.refresh(FakeEmbedder())
    status = command("estado")
    assert status["carpetas"] == ["~/Documentos"]
    documents = status["documentos"]
    assert isinstance(documents, list) and "~/Documentos/Casa/perro.txt" in documents
    assert command("borrar") == {"borrado": True} and not index.path.exists()
