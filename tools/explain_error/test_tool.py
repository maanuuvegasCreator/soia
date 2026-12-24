"""Pruebas de explain_error: qué se le pide y qué cuenta."""

from __future__ import annotations

from pathlib import Path

import pytest
from soia_core import problems
from soia_core.catalog import load_catalog, shortcut_call
from tests import fake_menu

CATALOG = load_catalog(Path(__file__).parents[1])
TOOL = next(t for t in CATALOG.tools if t.name == "explain_error")
CLOSED = problems.Problem("programa", "Firefox se cerró por un fallo.", "org.mozilla.firefox")
DISK = problems.Problem("disco", "El disco está casi lleno.")


@pytest.fixture(autouse=True)
def menu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_menu.install(tmp_path, monkeypatch)


def said(monkeypatch: pytest.MonkeyPatch, notice: str, *found: problems.Problem) -> str | None:
    monkeypatch.setattr(problems, "recent", lambda: list(found))
    args = {"aviso": notice} if notice else {}
    return TOOL.apply(args, TOOL.plan(args)).brief


def test_what_has_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    assert said(monkeypatch, "", DISK, CLOSED) == f"{DISK.text} {CLOSED.text}"
    nothing = said(monkeypatch, "")
    assert nothing is not None and "no ha fallado nada" in nothing and "escríbeme" in nothing


def test_one_program(monkeypatch: pytest.MonkeyPatch) -> None:
    assert said(monkeypatch, "Firefox", DISK, CLOSED) == CLOSED.text
    other = said(monkeypatch, "el Dolphin", DISK, CLOSED)
    assert other is not None and other.startswith("No consta que Dolphin haya fallado")


def test_a_known_notice_does_not_look_further(monkeypatch: pytest.MonkeyPatch) -> None:
    text = said(monkeypatch, "No queda espacio en el dispositivo", CLOSED)
    assert text is not None and text.startswith("El disco está lleno")


def test_an_unknown_notice_is_explained_by_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    args = {"aviso": "Error desconocido 0x80070057"}
    monkeypatch.setattr(problems, "recent", lambda: [CLOSED])
    outcome = TOOL.apply(args, TOOL.plan(args))
    assert outcome.brief is None
    assert outcome.result["conocido"] is False
    assert outcome.result["fallos"] == [{"tipo": "programa", "texto": CLOSED.text}]


@pytest.mark.parametrize(
    ("request_", "notice"),
    [
        ("¿Por qué se ha cerrado Firefox?", "Firefox"),
        ("Firefox se cierra solo", "Firefox"),
        ("¿Por qué se me cierra el Dolphin?", "Dolphin"),
        ("¿Qué ha fallado?", None),
        ("Me ha salido un error", None),
        ("¿Hay algún problema en el ordenador?", None),
        ("Algo ha fallado", None),
        ("¿Qué significa «No queda espacio en el dispositivo»?", "espacio"),
        ("Me sale el error 404", "404"),
        ("Error 404", "404"),
        ("¿Qué es un error 502?", "502"),
        ("Me pone permiso denegado", "permiso"),
    ],
)
def test_clear_phrases(request_: str, notice: str | None) -> None:
    call = shortcut_call(request_, CATALOG)
    assert call is not None and call.tool is not None and call.tool.name == "explain_error"
    if notice is None:
        assert call.arguments == {}
    else:
        assert notice in str(call.arguments["aviso"])


@pytest.mark.parametrize(
    "request_",
    [
        "¿Por qué se ha cerrado la tienda de la esquina?",
        "¿Qué significa «procrastinar»?",
        "¿Qué significa el error 0x80070057?",
        "Me sale un grano",
        "Cierra Firefox",
        "¿Por qué falla mi coche?",
    ],
)
def test_the_rest_is_for_the_model(request_: str) -> None:
    call = shortcut_call(request_, CATALOG)
    assert call is None or call.tool is None or call.tool.name != "explain_error"
