"""Pruebas del texto para la voz (f6-voz-salida): cifras, unidades, siglas y Markdown."""

from __future__ import annotations

import pytest

from soia_core.speech_text import number_words, split_sentences, to_speech


@pytest.mark.parametrize(
    ("n", "plain", "masculine", "feminine"),
    [
        (0, "cero", "cero", "cero"),
        (1, "uno", "un", "una"),
        (16, "dieciséis", "dieciséis", "dieciséis"),
        (21, "veintiuno", "veintiún", "veintiuna"),
        (31, "treinta y uno", "treinta y un", "treinta y una"),
        (100, "cien", "cien", "cien"),
        (101, "ciento uno", "ciento un", "ciento una"),
        (215, "doscientos quince", "doscientos quince", "doscientas quince"),
        (1000, "mil", "mil", "mil"),
        (1001, "mil uno", "mil un", "mil una"),
        (21000, "veintiún mil", "veintiún mil", "veintiún mil"),
        (200000, "doscientos mil", "doscientos mil", "doscientas mil"),
        (1000000, "un millón", "un millón", "un millón"),
        (2500000, "dos millones quinientos mil", "dos millones quinientos mil",
         "dos millones quinientas mil"),
        (10**9, "mil millones", "mil millones", "mil millones"),
    ],
)  # fmt: skip
def test_number_words(n: int, plain: str, masculine: str, feminine: str) -> None:
    assert number_words(n) == plain
    assert number_words(n, apocope=True) == masculine
    assert number_words(n, feminine=True) == feminine


def test_negative_and_huge_numbers() -> None:
    assert number_words(-3) == "menos tres"
    assert (
        number_words(10**16)
        == "uno cero cero cero cero cero cero cero cero cero cero cero cero cero cero cero cero"
    )


@pytest.mark.parametrize(
    ("text", "spoken"),
    [
        # La frase que Pocket TTS no entendía (prueba en VM del 17/12/2026).
        ("Tienes 3,5 GB libres en el disco y la CPU está al 87 %. Firefox usa 1.200 MB de RAM.",
         "Tienes tres coma cinco gigas libres en el disco y la ce pe u está al ochenta y siete "
         "por ciento. Firefox usa mil doscientos megas de ram."),
        ("1 GB, 21 GB y 1,5 GB", "un giga, veintiún gigas y uno coma cinco gigas."),
        ("Quedan 1 h y 201 h.", "Quedan una hora y doscientas una horas."),
        ("He cerrado 1 pestaña y 21 ventanas.", "He cerrado una pestaña y veintiuna ventanas."),
        ("Abrí 1 programa.", "Abrí un programa."),
        ("Paso 1 de 3.", "Paso uno de tres."),
        ("1.000.000 personas", "un millón de personas."),
        ("un 0,05 % y -3 °C", "un cero coma cero cinco por ciento y menos tres grados."),
        ("3.5 GHz", "tres coma cinco gigahercios."),
        ("Cuesta €5 o 7 €.", "Cuesta cinco euros o siete euros."),
        ("850 MB/s, 100 Mbps y 60 fps",
         "ochocientos cincuenta megas por segundo, cien megabits por segundo y sesenta "
         "fotogramas por segundo."),
        ("El 17/12/2026 a las 14:30.", "El diecisiete de diciembre de dos mil veintiséis a las "
         "catorce y treinta."),
        ("Desde 2026-12-01 a la 1:00", "Desde uno de diciembre de dos mil veintiséis a la una en "
         "punto."),
        ("versión 1.2.0", "versión uno punto dos punto cero."),
        ("Entre 2-3 minutos; páginas 10\u201312.",
         "Entre dos y tres minutos; páginas diez a doce."),
    ],
)  # fmt: skip
def test_numbers_and_units(text: str, spoken: str) -> None:
    assert to_speech(text) == spoken


@pytest.mark.parametrize(
    ("text", "spoken"),
    [
        ("La GPU y el USB", "La ge pe u y el u ese be."),
        ("Conéctate al Wi-Fi, ok?", "Conéctate al uifi, vale?"),
        ("NO lo borres", "NO lo borres."),  # mayúsculas para resaltar: no es una sigla
        ("XYZ", "equis i griega zeta."),
        ("Mira /home/ana/Documentos/informe.pdf", "Mira informe punto pe de efe."),
        ("Usa la app, etc.", "Usa la app, etcétera."),
    ],
)  # fmt: skip
def test_acronyms_paths_and_abbreviations(text: str, spoken: str) -> None:
    assert to_speech(text) == spoken


def test_markdown_links_and_emojis() -> None:
    text = (
        "## Estado del equipo\n"
        "- **CPU:** 45 °C\n"
        "- *RAM*: 7,8 GiB de 16 GiB\n\n"
        "```bash\nrm -rf /\n```\n"
        "Mira [la guía](https://ejemplo.org/guia) o https://soia.example/x — es fácil \U0001f60a"
    )
    assert to_speech(text) == (
        "Estado del equipo. ce pe u: cuarenta y cinco grados. ram: siete coma ocho gigas de "
        "dieciséis gigas. Mira la guía o un enlace, es fácil."
    )


def test_tables_are_read_as_lists() -> None:
    text = "| Programa | Memoria |\n|---|---|\n| Firefox | 1,2 GB |"
    assert to_speech(text) == "Programa, Memoria. Firefox, uno coma dos gigas."


def test_code_is_never_read() -> None:
    assert "rm" not in to_speech("Haz esto:\n```\nrm -rf ~\n```")


def test_split_sentences_keeps_pieces_short() -> None:
    long = "Primera frase. " + "palabra, " * 40 + "fin."
    pieces = split_sentences(long, max_chars=100)
    assert pieces[0] == "Primera frase."
    assert all(len(p) <= 100 for p in pieces)
    assert " ".join(pieces).replace("  ", " ") == long.strip()
