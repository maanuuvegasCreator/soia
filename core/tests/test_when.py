"""«Mañana a las 6 y media» → fecha y hora. Todo contado desde un miércoles a las 10:20."""

from __future__ import annotations

from datetime import datetime

import pytest

from soia_core.when import WhenError, day_text, parse, split

NOW = datetime(2026, 12, 23, 10, 20, 45)  # miércoles


def at(text: str, now: datetime = NOW) -> str:
    return f"{parse(text, now).moment:%Y-%m-%d %H:%M}"


@pytest.mark.parametrize(
    ("text", "moment"),
    [
        # Dentro de un rato
        ("en 20 minutos", "2026-12-23 10:40"),
        ("dentro de media hora", "2026-12-23 10:50"),
        ("en una hora", "2026-12-23 11:20"),
        ("En hora y media", "2026-12-23 11:50"),
        ("dentro de dos horas y media", "2026-12-23 12:50"),
        ("en 1 hora y 15 minutos", "2026-12-23 11:35"),
        ("en un cuarto de hora", "2026-12-23 10:35"),
        ("en cuarenta y cinco minutos", "2026-12-23 11:05"),
        # Solo la hora: la próxima vez que lo sea
        ("a las 6", "2026-12-23 18:00"),
        ("a las 11", "2026-12-23 11:00"),
        ("a las 10", "2026-12-23 22:00"),
        ("a la una", "2026-12-23 13:00"),
        ("a las seis y media", "2026-12-23 18:30"),
        ("a las 7 menos cuarto", "2026-12-23 18:45"),
        ("a la 1 menos cuarto", "2026-12-23 12:45"),
        ("18:00", "2026-12-23 18:00"),
        ("a las 18h", "2026-12-23 18:00"),
        ("6 pm", "2026-12-23 18:00"),
        ("a las 6:30 p.m.", "2026-12-23 18:30"),
        ("06:00", "2026-12-24 06:00"),
        ("a las 09:00", "2026-12-24 09:00"),
        # Partes del día
        ("a las 6 de la tarde", "2026-12-23 18:00"),
        ("a las 6 de la mañana", "2026-12-24 06:00"),
        ("a las 9 de la noche", "2026-12-23 21:00"),
        ("a las 2 de la madrugada", "2026-12-24 02:00"),
        ("a las 12 de la noche", "2026-12-24 00:00"),
        ("a las 12 de la mañana", "2026-12-23 12:00"),
        ("al mediodía", "2026-12-23 12:00"),
        ("a medianoche", "2026-12-24 00:00"),
        ("esta tarde", "2026-12-23 17:00"),
        ("esta noche a las 10", "2026-12-23 22:00"),
        ("esta noche a las 12", "2026-12-24 00:00"),
        # Días
        ("hoy a las 6", "2026-12-23 18:00"),
        ("mañana", "2026-12-24 09:00"),
        ("mañana a las 10", "2026-12-24 10:00"),
        ("mañana a las 5", "2026-12-24 17:00"),
        ("mañana a las 5 de la mañana", "2026-12-24 05:00"),
        ("mañana por la mañana", "2026-12-24 09:00"),
        ("mañana por la tarde", "2026-12-24 17:00"),
        ("pasado mañana a las 8", "2026-12-25 08:00"),
        ("el viernes", "2026-12-25 09:00"),
        ("el viernes por la noche", "2026-12-25 21:00"),
        ("el sábado a las 12 de la noche", "2026-12-27 00:00"),
        ("el miércoles a las 12", "2026-12-30 12:00"),
        ("el lunes que viene a las 9 y cuarto", "2026-12-28 09:15"),
        ("el viernes de la semana que viene", "2027-01-01 09:00"),
        ("dentro de 3 días a las 11", "2026-12-26 11:00"),
        ("en una semana", "2026-12-30 09:00"),
        # Fechas
        ("el 3 de enero", "2027-01-03 09:00"),
        ("el 3 de enero de 2028 a las 18:00", "2028-01-03 18:00"),
        ("el día 30 a las 10", "2026-12-30 10:00"),
        ("el 5", "2027-01-05 09:00"),
        ("el 31", "2026-12-31 09:00"),
        ("7/1 a las 12:30", "2027-01-07 12:30"),
        ("24/12/26 a las 20:00", "2026-12-24 20:00"),
        ("2026-12-25T18:00", "2026-12-25 18:00"),
        ("2026-12-25 18:00", "2026-12-25 18:00"),
        ("2026-12-23 11:00", "2026-12-23 11:00"),
    ],
)
def test_understands(text: str, moment: str) -> None:
    assert at(text) == moment
    assert parse(text, NOW).frequency is None


@pytest.mark.parametrize(
    ("text", "frequency", "day", "hour", "first"),
    [
        ("todos los días a las 9", "diaria", None, "09:00", "2026-12-24 09:00"),
        ("cada día a las 22:00", "diaria", None, "22:00", "2026-12-23 22:00"),
        ("todas las noches", "diaria", None, "21:00", "2026-12-23 21:00"),
        ("cada mañana a las 8", "diaria", None, "08:00", "2026-12-24 08:00"),
        ("todos los lunes a las 6", "semanal", 1, "18:00", "2026-12-28 18:00"),
        ("los sábados por la mañana", "semanal", 6, "09:00", "2026-12-26 09:00"),
        ("cada miércoles a las 11", "semanal", 3, "11:00", "2026-12-23 11:00"),
        ("el día 5 de cada mes", "mensual", 5, "09:00", "2027-01-05 09:00"),
    ],
)
def test_understands_what_repeats(
    text: str, frequency: str, day: int | None, hour: str, first: str
) -> None:
    when = parse(text, NOW)
    assert (when.frequency, when.day, when.hour) == (frequency, day, hour)
    assert f"{when.moment:%Y-%m-%d %H:%M}" == first


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "no se entiende"),
        ("cuando puedas", "no se entiende"),
        ("en 45", "no se entiende"),
        ("hoy", "falta la hora"),
        ("la semana que viene", "falta el día"),
        ("hoy a las 9 de la mañana", "ya ha pasado"),
        ("esta mañana a las 8", "ya ha pasado"),
        ("2026-12-23 10:15", "ya ha pasado"),
        ("a las 25", "no existe"),
        ("el 31 de febrero", "no existe"),
        ("el 3 de enero de 2020", "ya ha pasado"),
        ("el 3 de enero de 2040", "demasiado lejos"),
        ("cada 8 horas", "solo se puede repetir"),
        ("de lunes a viernes a las 7", "solo se puede repetir"),
        ("cada mes", "un día del 1 al 28"),
        ("el 31 de cada mes", "un día del 1 al 28"),
    ],
)
def test_says_what_is_missing(text: str, message: str) -> None:
    with pytest.raises(WhenError, match=message):
        parse(text, NOW)


def test_today_never_becomes_tomorrow() -> None:
    late = datetime(2026, 12, 23, 23, 30)
    assert at("a las 2", late) == "2026-12-24 02:00"
    with pytest.raises(WhenError, match="ya ha pasado"):
        parse("hoy a las 2", late)


def test_says_the_day_as_a_person_would() -> None:
    def said(text: str) -> str:
        return day_text(parse(text, NOW).moment, NOW)

    assert said("a las 6") == "hoy a las 18:00"
    assert said("mañana") == "mañana, jueves 24/12, a las 09:00"
    assert said("el viernes") == "el viernes 25/12 a las 09:00"
    assert said("el 3 de enero") == "el domingo 03/01/2027 a las 09:00"


def test_a_bare_hour_is_not_in_the_small_hours() -> None:
    evening = datetime(2026, 12, 23, 19, 0)
    assert at("a las 6", evening) == "2026-12-24 18:00"
    assert at("a las 7", evening) == "2026-12-24 07:00"
    assert at("a las 6 de la mañana", evening) == "2026-12-24 06:00"
    assert at("a las 6", datetime(2026, 12, 23, 1, 0)) == "2026-12-23 06:00"  # de noche, sí


@pytest.mark.parametrize(
    ("text", "when", "what"),
    [
        ("a las 6 llamar al médico", "a las 6", "llamar al médico"),
        ("llamar al médico a las 6", "a las 6", "llamar al médico"),
        ("que mañana tengo dentista a las 5", "mañana a las 5", "tengo dentista"),
        ("en 20 minutos, que tengo algo en el horno", "en 20 minutos", "tengo algo en el horno"),
        ("a las 5 de la reunión", "a las 5", "la reunión"),
        ("la cita del lunes a las 5", "del lunes a las 5", "la cita"),
        ("mañana una cita", "mañana", "una cita"),
        ("a la una comer", "a la una", "comer"),
        ("comer a la una y media", "a la una y media", "comer"),
        ("a las 6 y comprar pan", "a las 6", "comprar pan"),
        ("comprar 2 barras mañana a las 9:30", "mañana a las 9:30", "comprar 2 barras"),
        ("el lunes que viene la revisión", "el lunes que viene", "la revisión"),
        ("sacar la basura todas las noches", "todas las noches", "sacar la basura"),
        ("para las 7 y media", "para las 7 y media", ""),
        ("el 25/12 felicitar a mi madre", "el 25/12", "felicitar a mi madre"),
        ("a las 25 algo", "a las 25", "algo"),  # no vale, pero es lo que ha dicho
        ("comprar pan", "", "comprar pan"),
        ("", "", ""),
    ],
)
def test_split(text: str, when: str, what: str) -> None:
    assert split(text) == (when, what)


@pytest.mark.parametrize(
    "text",
    [
        "a las 6 2 cafés",  # ¿a las 6:02?
        "a las 5 que llega Marta a las 6",
        "mañana a las 9 dar las",  # falta algo detrás
    ],
)
def test_split_does_not_guess(text: str) -> None:
    assert split(text) is None
