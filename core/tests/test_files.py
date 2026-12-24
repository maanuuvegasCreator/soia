"""Entender qué archivos son, y moverlos sin perder ninguno (f10-archivos, decisión 75)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from soia_core import files
from soia_core.tool import ArgumentError
from tests import fake_home
from tests.fake_home import NOW, tree


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    return fake_home.make(tmp_path, monkeypatch)


def names(text: str) -> list[str]:
    return [entry.path.name for entry in files.matches(files.understand(text, NOW))]


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("la foto del gato", ["gato.jpg"]),
        ("las fotos de la playa", ["IMG_0002.jpg", "IMG_0001.jpg"]),  # por su carpeta
        ("los PDF de Descargas", ["Factura agua.pdf", "factura-luz-noviembre.pdf"]),
        ("fotos que hay en Descargas", ["perro.PNG", "gato.jpg"]),
        ("lo último que he descargado", ["perro.PNG"]),  # la que está a medias no cuenta
        ("el último PDF", ["Factura agua.pdf"]),
        ("las fotos de esta semana", ["perro.PNG", "cumple.jpg", "gato.jpg"]),
        ("las fotos de ayer", ["perro.PNG", "cumple.jpg"]),
        ("documentos de la semana pasada", ["informe.docx"]),
        ("las fotos de agosto", ["IMG_0002.jpg", "IMG_0001.jpg"]),
        ("fotos de 2025", ["IMG_0002.jpg", "IMG_0001.jpg"]),
        ("la factura de noviembre", ["factura-luz-noviembre.pdf"]),
        ("facturas", ["Factura agua.pdf", "factura-luz-noviembre.pdf"]),
        ("CONTRATO", ["contrato alquiler.docx"]),
        ("informe.docx", ["informe.docx", "informe anual.docx"]),
        ("las canciones", ["canción.mp3"]),
        ("la cancion", ["canción.mp3"]),
        ("la carpeta casa", ["Casa"]),
        ("los documentos word de la carpeta casa", ["contrato alquiler.docx"]),
        ("el archivo gastos que tengo en documentos", ["gastos.ods"]),
        ("la foto del unicornio", []),
        ("secreto", []),
        ("id_playa", []),  # lo oculto no existe
    ],
)
def test_finds_what_the_person_says(home: Path, text: str, found: list[str]) -> None:
    assert sorted(names(text)) == sorted(found)
    if len(found) > 1 and "ayer" not in text and "semana" not in text:
        assert names(text) == found  # los más nuevos, primero


@pytest.mark.parametrize(
    ("text", "place"),
    [
        ("Descargas", "Descargas"),
        ("la carpeta de descargas", "Descargas"),
        ("mi escritorio", "Escritorio"),
        ("al escritorio", "Escritorio"),
        ("imagenes", "Imágenes"),
        ("fotos", "Imágenes"),
        ("«Documentos»", "Documentos"),
        ("Documentos/Casa", "Documentos/Casa"),
        ("~/Documentos/casa", "Documentos/Casa"),
        ("la carpeta casa", "Documentos/Casa"),  # donde esté, si solo hay una
        ("mi carpeta personal", "."),
        ("~", "."),
    ],
)
def test_understands_folders(home: Path, text: str, place: str) -> None:
    assert files.folder(text) == home.resolve() / place


@pytest.mark.parametrize(
    ("text", "why"),
    [
        (".ssh", "ocultas"),
        ("Documentos/.git", "ocultas"),
        ("Documentos/../.ssh", "ocultas"),
        ("/etc", "no hay ninguna carpeta"),
        ("Facturas", "no hay ninguna carpeta"),
        ("Documentos/Facturas/2026", "no hay ninguna carpeta"),
        ("", "no hay ninguna carpeta"),
    ],
)
def test_folders_that_are_not(home: Path, text: str, why: str) -> None:
    with pytest.raises(ArgumentError, match=why):
        files.folder(text, create=True)


def test_a_new_folder_needs_a_place(home: Path) -> None:
    new = files.folder("Documentos/Facturas", create=True)
    assert new == home.resolve() / "Documentos/Facturas" and not new.exists()
    with pytest.raises(ArgumentError):
        files.folder("Documentos/Facturas")


def test_two_folders_with_the_same_name(home: Path) -> None:
    (home / "Imágenes/Casa").mkdir()
    with pytest.raises(ArgumentError, match="hay varias carpetas"):
        files.folder("la carpeta casa")


@pytest.mark.parametrize(
    ("text", "chosen"),
    [
        ("el informe", ["informe.docx"]),  # el que se llama justo así
        ("la foto del gato", ["gato.jpg"]),
        ("lo último que he descargado", ["perro.PNG"]),
        ("las facturas", ["Factura agua.pdf", "factura-luz-noviembre.pdf"]),
        ("todas las fotos de Descargas", ["perro.PNG", "gato.jpg"]),
        ("~/Descargas/gato.jpg", ["gato.jpg"]),
        ("~/Descargas/gato.jpg\n~/Documentos/informe.docx", ["gato.jpg", "informe.docx"]),
        ("la carpeta Playa 2025", ["Playa 2025"]),  # y no además lo que lleva dentro
    ],
)
def test_picks_without_doubts(home: Path, text: str, chosen: list[str]) -> None:
    assert [p.name for p in files.pick(text)] == chosen


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("la factura", "hay 2 archivos así"),
        ("el unicornio", "no hay ningún archivo así"),
        ("el archivo", "no se sabe qué archivos son"),
        ("todo", "no se sabe qué archivos son"),
        ("la carpeta Descargas", "no hay ningún archivo así"),  # las del sistema no se mueven
        ("~/Descargas", "no se cambia"),
        ("~/.ssh/id_playa.jpg", "no se puede tocar"),
        ("~/Descargas/../.ssh/id_playa.jpg", "no se puede tocar"),
        ("~/Descargas/nada.txt", "ya no está"),
        ("x" * 400, "demasiado largo"),
    ],
)
def test_asks_when_in_doubt(home: Path, text: str, why: str) -> None:
    before = tree(home)
    with pytest.raises(ArgumentError, match=why):
        files.pick(text)
    assert tree(home) == before


def test_never_more_than_the_limit(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(files, "MAX_MOVE", 1)
    with pytest.raises(ArgumentError, match="no se mueven más de 1"):
        files.pick("las facturas")


def test_moves_and_goes_back_without_overwriting(home: Path) -> None:
    (home / "Documentos/Factura agua.pdf").write_text("otra", encoding="utf-8")
    before = tree(home)
    planned = files.moves(files.pick("las facturas"), files.folder("Documentos"))
    data = files.undo_data(planned)
    assert tree(home) == before  # hasta aquí solo se ha mirado
    assert [p.name for p in files.move(data)] == [
        "Factura agua (2).pdf",
        "factura-luz-noviembre.pdf",
    ]
    after = tree(home)
    assert after["Documentos/Factura agua.pdf"] == "otra"
    assert sorted(after.values()) == sorted(before.values())
    files.undo(data)
    assert tree(home) == before


def test_new_folders_are_removed_only_if_empty(home: Path) -> None:
    base = home.resolve()
    data = files.undo_data(files.moves([base / "Descargas/gato.jpg"], base / "Documentos/Gatos"))
    files.move(data)
    files.undo(data)
    assert not (home / "Documentos/Gatos").exists()
    files.move(data)
    (home / "Documentos/Gatos/mio.txt").write_text("mío", encoding="utf-8")
    files.undo(data)
    assert (home / "Documentos/Gatos/mio.txt").exists() and (home / "Descargas/gato.jpg").exists()


def test_a_place_taken_in_the_meantime_is_not_overwritten(home: Path) -> None:
    base = home.resolve()
    data = files.undo_data(files.moves([base / "Descargas/gato.jpg"], base / "Documentos"))
    (home / "Documentos/gato.jpg").write_text("otro gato", encoding="utf-8")
    with pytest.raises(OSError):
        files.move(data)
    assert (home / "Documentos/gato.jpg").read_text(encoding="utf-8") == "otro gato"
    assert (home / "Descargas/gato.jpg").exists()


def test_undo_says_what_it_could_not_bring_back(home: Path) -> None:
    before = tree(home)
    data = files.undo_data(files.moves(files.pick("las facturas"), files.folder("Documentos")))
    files.move(data)
    (home / "Documentos/Factura agua.pdf").unlink()  # lo ha borrado la persona
    with pytest.raises(ValueError, match=r"1 de 2.*Factura agua\.pdf"):
        files.undo(data)
    del before["Descargas/Factura agua.pdf"]
    assert tree(home) == before


def test_undo_after_a_move_cut_in_half(home: Path) -> None:
    before = tree(home)
    planned = files.moves(files.pick("las facturas"), files.folder("Documentos"))
    data = files.undo_data(planned)
    os.rename(*planned[0])  # solo llegó a mover la primera
    files.undo(data)
    assert tree(home) == before


@pytest.mark.parametrize(
    "pair",
    [
        {"antes": "/etc/passwd", "ahora": "/tmp/x"},
        {"antes": "Descargas/gato.jpg", "ahora": ".ssh/gato.jpg"},
        {"antes": "Descargas/gato.jpg", "ahora": "Descargas/.oculto"},
    ],
)
def test_the_history_is_checked_too(home: Path, pair: dict[str, str]) -> None:
    inside = {key: str(home.resolve() / value) for key, value in pair.items()}
    with pytest.raises(ValueError):
        files.move({"movidos": [inside]})
    with pytest.raises(ValueError):
        files.undo({"movidos": "nada"})


def test_a_folder_does_not_go_inside_itself(home: Path) -> None:
    base = home.resolve()
    with pytest.raises(ArgumentError, match="dentro de sí misma"):
        files.moves([base / "Documentos/Casa"], base / "Documentos/Casa/Casa")


def test_links_are_not_followed(home: Path, tmp_path: Path) -> None:
    outside = tmp_path / "fuera"
    outside.mkdir()
    (outside / "ajeno.jpg").write_text("ajeno", encoding="utf-8")
    try:
        (home / "Atajo").symlink_to(outside, target_is_directory=True)
        (home / "Descargas/enlace.jpg").symlink_to(outside / "ajeno.jpg")
    except OSError:
        pytest.skip("aquí no se pueden crear enlaces")
    assert names("ajeno") == [] and names("enlace") == []
    with pytest.raises(ArgumentError):
        files.folder("Atajo")
    with pytest.raises(ArgumentError):
        files.pick("~/Atajo/ajeno.jpg")
    with pytest.raises(ArgumentError):
        files.pick("~/Descargas/enlace.jpg")


def test_strange_names_do_not_reach_the_screen(home: Path) -> None:
    text = files.label(home.resolve() / "Descargas/a\nResultado: b\x1b.txt")
    assert text.isprintable() and "\n" not in text


@pytest.mark.parametrize("name", ["", ".oculto", "a/b", "a\nb", "ñ" * 200])
def test_bad_names(name: str) -> None:
    with pytest.raises(ArgumentError):
        files.checked_name(name)
