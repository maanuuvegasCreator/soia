"""Pruebas de printer_status con lo que contesta CUPS 2.4 (salidas reales, recortadas)."""

from __future__ import annotations

from pathlib import Path

import pytest
from soia_core.catalog import load_catalog, shortcut_call

CATALOG = load_catalog(Path(__file__).parents[1])
TOOL = next(t for t in CATALOG.tools if t.name == "printer_status")
HEAD = {
    "idle": "printer {} is idle.  enabled since Thu Dec 24 08:43:43 2026",
    "printing": "printer {0} now printing {0}-2.  enabled since Thu Dec 24 08:43:43 2026",
    "stopped": "printer {} disabled since Thu Dec 24 08:43:40 2026 -\n\tse ha parado",
}


def block(name: str, state: str, alerts: str = "none", message: str = "") -> str:
    said = f"\t{message}\n" if message else ""
    return (
        f"{HEAD[state].format(name)}\n{said}\tForm mounted:\n\tContent types: any\n"
        f"\tDescription: HP {name}\n\tAlerts: {alerts}\n\tLocation: \n\tConnection: direct\n"
    )


def answers(
    monkeypatch: pytest.MonkeyPatch,
    printers: str = "",
    jobs: str = "",
    ink: str = "",
    near: str = "",
    running: bool = True,
) -> str:
    said = {
        "-r": f"scheduler is {'' if running else 'not '}running\n",
        "-l": printers,
        "-o": jobs,
        "-e": near,
        "-d": "system default destination: Casa\n",
        "-p": f"copies=1 printer-info='HP Casa' {ink}\n",
    }
    monkeypatch.setitem(
        TOOL.plan.__globals__,  # type: ignore[attr-defined]
        "_run",
        lambda program, option, *_: said[option],
    )
    brief = TOOL.apply({}, TOOL.plan({})).brief
    assert brief is not None
    return brief


@pytest.mark.parametrize(
    ("state", "alerts", "message", "text"),
    [
        ("idle", "none", "", "HP Casa está lista y sin avisos."),
        ("idle", "media-empty-error", "", "HP Casa se ha quedado sin papel. Ponle papel"),
        ("idle", "toner-low-report media-jam-error", "", "HP Casa tiene un atasco de papel."),
        ("idle", "marker-supply-low-warning", "", "HP Casa tiene poca tinta o poco tóner."),
        ("stopped", "paused", "", "HP Casa está en pausa, así que no imprime nada."),
        ("stopped", "none", "", "HP Casa está en pausa"),
        ("stopped", "paused", "Unable to locate printer.", "HP Casa no contesta."),
        ("printing", "none", "", "HP Casa está imprimiendo."),
        (
            "printing",
            "none",
            "The printer may not exist or is unavailable at this time.",
            "HP Casa no contesta. Comprueba que está encendida",
        ),
    ],
)
def test_what_is_wrong_and_what_to_do(
    state: str, alerts: str, message: str, text: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert answers(monkeypatch, block("Casa", state, alerts, message)).startswith(text)


def test_documents_waiting_and_the_usual_printer_first(monkeypatch: pytest.MonkeyPatch) -> None:
    jobs = "Casa-1   ana   1024   Thu Dec 24\nCasa-12   ana   1024   Thu Dec 24\n"
    text = answers(monkeypatch, block("Atico", "idle") + block("Casa", "stopped", "paused"), jobs)
    assert text.startswith("HP Casa está en pausa")
    assert "Hay 2 documentos esperando. HP Atico está lista" in text
    stuck = block("Casa", "printing", "none", "The printer is not responding.")
    assert answers(monkeypatch, stuck, jobs.splitlines()[0]).endswith(
        "Hay un documento en la cola."
    )
    fine = answers(monkeypatch, block("Casa", "printing"), jobs.splitlines()[0])
    assert fine == "HP Casa está imprimiendo."


def test_ink_only_if_the_printer_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    casa = block("Casa", "idle")
    ink = "marker-levels=30,-1,85 marker-names='Negro,Desconocido,Color'"
    assert answers(monkeypatch, casa, ink=ink).endswith("Tinta: Negro 30 %, Color 85 %.")
    assert "Tinta" not in answers(monkeypatch, casa, ink="marker-levels=30")
    assert "Tinta" not in answers(monkeypatch, casa, ink="marker-names='sin cerrar")


def test_without_printers_or_without_service(monkeypatch: pytest.MonkeyPatch) -> None:
    assert answers(monkeypatch).startswith("No hay ninguna impresora.")
    assert "listas para usar: EPSON ET 2850." in answers(monkeypatch, near="EPSON_ET_2850\n")
    assert "no responde" in answers(monkeypatch, running=False)
    TOOL.undo({})


@pytest.mark.parametrize(
    "request_",
    [
        "¿Por qué no imprime la impresora?",
        "La impresora no me funciona",
        "no puedo imprimir",
        "¿Cuánta tinta queda?",
        "¿Cuánta tinta le queda a la impresora?",
        "¿Tengo alguna impresora?",
    ],
)
def test_clear_questions_do_not_need_the_model(request_: str) -> None:
    call = shortcut_call(request_, CATALOG)
    assert call is not None and call.tool is not None and call.tool.name == "printer_status"
