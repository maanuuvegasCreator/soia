"""«Mañana a las 6 y media» → una fecha y una hora (f10-recordatorios, decisión 70).

El modelo no sabe qué día es ni calcula bien con horas: pasa las palabras de la persona y aquí se
interpretan con reglas fijas. Si algo no se entiende, `WhenError` lo dice en español y el modelo
lo pregunta. La persona siempre ve el resultado («el viernes 25/12 a las 18:00») antes de aceptar.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timedelta
from typing import NamedTuple

from .routines import WEEKDAYS, next_time

MONTHS = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"
_MONTHS = {name: number for number, name in enumerate(MONTHS.split(), start=1)} | {"setiembre": 9}
_UNITS = "cero un dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince"
_UNITS += " dieciseis diecisiete dieciocho diecinueve veinte veintiuno veintidos veintitres"
_UNITS += " veinticuatro veinticinco veintiseis veintisiete veintiocho veintinueve treinta"
_NUMBERS = {word: n for n, word in enumerate(_UNITS.split())} | {"una": 1, "uno": 1}
_NUMBERS |= {"cuarenta": 40, "cincuenta": 50}

# Si la persona solo dice el momento del día («mañana por la tarde»).
DEFAULT_HOURS = {"madrugada": 6, "manana": 9, "mediodia": 12, "tarde": 17, "noche": 21}
DEFAULT_HOUR = 9  # «el viernes», sin más
MAX_AHEAD = timedelta(days=2 * 366)

_DAY = "|".join(["lunes", "martes", "miercoles", "jueves", "viernes", "sabados?", "domingos?"])
_MONTH = "|".join(_MONTHS)
_CLOCK = re.compile(
    r"\b(?:a|para|sobre|hacia) las? (?P<h>\d{1,2})(?:[:.h](?P<m>\d{2}))?(?: ?h(?:oras?)?\b)?"
    r"(?: (?P<sign>y|menos) (?P<extra>media|cuarto|\d{1,2})\b)?(?: ?(?P<half>[ap]\.?m\b\.?))?"
)
_BARE_CLOCK = re.compile(
    r"\b(?P<h>\d{1,2})(?:[:.](?P<m>\d{2})(?: ?h\b)?| ?h\b|(?= ?[ap]\.?m\b))"
    r"(?: ?(?P<half>[ap]\.?m\b\.?))?"
)
_PART = re.compile(
    r"\b(?:(?:de|por|en|a) la|esta|todas las|cada) (?P<part>madrugada|manana|tarde|noche)s?\b"
    r"|\b(?:al?|del?) (?P<noon>mediodia|medio dia|medianoche|media noche)\b"
)


class WhenError(ValueError):
    """No se entiende cuándo, o ya ha pasado (mensaje en español)."""


class NoWhenError(WhenError):
    """No se dice cuándo."""


class When(NamedTuple):
    moment: datetime  # la primera vez que toca
    frequency: str | None = None  # diaria | semanal | mensual; None: una sola vez
    day: int | None = None  # como en las rutinas: 1 (lunes) a 7, o 1 a 28 del mes
    hour: str = ""  # HH:MM


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    plain = re.sub(r"[¿?¡!,;«»\"()]", " ", plain)

    def tens(match: re.Match[str]) -> str:
        return str(_NUMBERS[match.group(1)] + _NUMBERS[match.group(2)])

    ones = "un|una|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve"
    plain = re.sub(rf"\b(treinta|cuarenta|cincuenta) y ({ones})\b", tens, plain)
    plain = re.sub(r"(\d)t(\d)", r"\1 \2", plain)  # 2026-12-25T18:00
    words = [str(_NUMBERS.get(word, word)) for word in plain.split()]
    return " ".join(words)


def _delay(text: str) -> timedelta | None:
    """«en 20 minutos», «dentro de hora y media». Días y semanas no: llevan su propia hora."""
    match = re.search(r"\b(?:en|dentro de|de aqui a) (.+)", text)
    if not match:
        return None
    rest = match.group(1)
    for pattern, minutes in (
        (r"^media hora\b", 30),
        (r"^(?:1 )?hora y media\b", 90),
        (r"^1 cuarto de hora\b", 15),
        (r"^(?:3|tres) cuartos de hora\b", 45),
    ):
        if re.match(pattern, rest):
            return timedelta(minutes=minutes)
    if found := re.match(r"^(\d{1,3}) horas?(?: y (?:(media)|(\d{1,2})(?: min\w*)?))?\b", rest):
        extra = 30 if found.group(2) else int(found.group(3) or 0)
        return timedelta(hours=int(found.group(1)), minutes=extra)
    if found := re.match(r"^(\d{1,4}) min(?:uto)?s?\b", rest):
        return timedelta(minutes=int(found.group(1)))
    return None


def _repeats(text: str) -> tuple[str, int | None] | None:
    """Cada cuánto, si se repite: (frecuencia, día)."""
    if re.search(
        r"\bcada \d+ |\bde lunes a viernes\b|\bentre semana\b|\bfin(?:es)? de semana\b", text
    ):
        raise WhenError("solo se puede repetir cada día, un día de la semana o un día del mes")
    if found := re.search(rf"\b(?:cada|todos los|los) ({_DAY})\b", text):
        return "semanal", _weekday(found.group(1)) + 1
    if re.search(r"\b(?:cada mes|todos los meses|al mes|mensual\w*)\b", text):
        found = re.search(r"\b(?:dia|el) (\d{1,2})\b", text)
        if not found or not 1 <= int(found.group(1)) <= 28:
            raise WhenError("para repetirlo cada mes hace falta un día del 1 al 28")
        return "mensual", int(found.group(1))
    daily = r"\b(?:cada dia|todos los dias|a diario|diariamente|(?:cada|todas las) "
    if re.search(daily + r"(?:mananas?|tardes?|noches?))\b", text):
        return "diaria", None
    return None


def _weekday(word: str) -> int:
    names = [_plain(name) for name in WEEKDAYS]
    return names.index(word if word in names else word.rstrip("s"))


def _date(text: str, now: datetime) -> datetime | None:
    """El día que se nombra, a las 0:00; None si no se nombra ninguno."""
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    next_week = re.search(
        r"\b(?:semana que viene|(?:proxima|siguiente) semana|semana proxima)\b", text
    )
    if found := re.search(rf"\b({_DAY})\b", text):
        ahead = (_weekday(found.group(1)) - today.weekday()) % 7 or 7
        if next_week:  # el de la semana que empieza el lunes que viene
            ahead = 7 - today.weekday() + _weekday(found.group(1))
        return today + timedelta(days=ahead)
    if next_week:
        raise WhenError("falta el día de la semana que viene")
    if found := re.search(r"\b(?:en|dentro de|de aqui a) (\d{1,3}) (dia|semana)s?\b", text):
        return today + timedelta(
            days=int(found.group(1)) * (7 if found.group(2) == "semana" else 1)
        )
    if re.search(r"\bpasado manana\b", text):
        return today + timedelta(days=2)
    if re.search(r"\bmanana\b", text):
        return today + timedelta(days=1)
    if re.search(r"\bhoy\b", text):
        return today
    year: str | None = None
    if found := re.search(r"\b(\d{4})-(\d{2})-(\d{2})", text):
        year, month, day = found.group(1), int(found.group(2)), int(found.group(3))
    elif found := re.search(rf"\b(\d{{1,2}}) de ({_MONTH})(?: del? (\d{{4}}))?\b", text):
        day, month, year = int(found.group(1)), _MONTHS[found.group(2)], found.group(3)
    elif found := re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b", text):
        day, month, year = int(found.group(1)), int(found.group(2)), found.group(3)
    elif found := re.search(r"\b(?:el(?: dia)?|dia) (\d{1,2})\b(?![:.]\d)", text):
        return _next_month_day(today, int(found.group(1)))
    else:
        return None
    try:
        if year:
            return today.replace(
                year=int(year) + (2000 if len(year) == 2 else 0), month=month, day=day
            )
        date = today.replace(month=month, day=day)
        return date if date >= today else date.replace(year=today.year + 1)
    except ValueError as exc:
        raise WhenError("esa fecha no existe") from exc


def _next_month_day(today: datetime, day: int) -> datetime:
    """El próximo día 25, contando hoy."""
    year, month = today.year, today.month
    for _ in range(12):
        try:
            date = today.replace(year=year, month=month, day=day)
        except ValueError:
            date = None  # este mes no tiene día 31
        if date is not None and date >= today:
            return date
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    raise WhenError("esa fecha no existe")


def _clock(text: str, part: str | None) -> tuple[int, int, bool] | None:
    """La hora que se nombra: (hora, minuto, ¿puede ser también 12 horas después?)."""
    written_date = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)  # con esa forma, no hay duda
    found = _CLOCK.search(text) or _BARE_CLOCK.search(text)
    if not found:
        return None
    groups = found.groupdict()
    hour, minute = int(groups["h"]), int(groups["m"] or 0)
    if hour > 23 or minute > 59:
        raise WhenError("esa hora no existe")
    exact = hour > 12 or hour == 0 or groups["h"].startswith("0") or bool(written_date)
    if extra := groups.get("extra"):
        shift = {"media": 30, "cuarto": 15}.get(extra) or int(extra)
        total = hour * 60 + minute + (shift if groups["sign"] == "y" else -shift)
        hour, minute = divmod(total % (24 * 60), 60)
    half = (groups.get("half") or "")[:1]
    if exact:
        return hour, minute, False
    if half:
        return hour % 12 + (12 if half == "p" else 0), minute, False
    if part in ("tarde", "mediodia"):
        return hour % 12 + 12, minute, False
    if part == "noche":  # «las 2 de la noche» es de madrugada; «las 12», medianoche
        return (hour % 12 if hour == 12 or hour < 5 else hour + 12), minute, False
    if part in ("manana", "madrugada"):  # «las 12 de la mañana» son las 12:00
        return (0 if hour == 12 and part == "madrugada" else hour), minute, False
    return hour, minute, True


def parse(text: str, now: datetime) -> When:
    """Cuándo es `text`, contando desde `now` (hora local)."""
    now = now.replace(second=0, microsecond=0)
    plain = _plain(text)
    if delay := _delay(plain):
        moment = now + delay
        return When(_reasonable(moment, now), hour=moment.strftime("%H:%M"))
    repeats = _repeats(plain)
    part = None
    this_part = False
    if found := _PART.search(plain):
        part = found.group("part") or found.group("noon").replace(" ", "")
        this_part = found.group(0).startswith("esta ")
        plain = _PART.sub(" ", plain)  # para no confundir «por la mañana» con «mañana»
    clock = _clock(plain, part)
    if clock is None and part == "medianoche":
        clock = (0, 0, False)
    date = None if repeats else _date(plain, now)
    if clock is None:
        if part is None and (date is None or date.date() == now.date()) and not repeats:
            if date is None:
                raise NoWhenError("no se entiende cuándo es")
            raise WhenError("falta la hora")
        clock = (DEFAULT_HOURS.get(part or "", DEFAULT_HOUR), 0, False)
    hour, minute, either = clock
    small_hours = part in ("noche", "medianoche") and hour < 5  # ya es el día siguiente
    if date is None and not repeats:
        return _soonest(now, hour, minute, either, only_today=this_part and not small_hours)
    if date is not None and date.date() == now.date():
        return _soonest(now, hour, minute, either, only_today=not small_hours)
    if either and hour < 7:
        hour += 12  # «mañana a las 6»: por la tarde, que es lo más corriente
    hhmm = f"{hour:02d}:{minute:02d}"
    if repeats:
        frequency, day = repeats
        return When(next_time(frequency, day, hhmm, now), frequency, day, hhmm)
    assert date is not None
    moment = date.replace(hour=hour, minute=minute)
    if small_hours:
        moment += timedelta(days=1)  # la medianoche del viernes es cuando acaba el viernes
    return When(_reasonable(moment, now), hour=hhmm)


# --- «mañana llamar al médico a las 6»: qué parte es el cuándo ---------------------------------

_WORD = re.compile(r"\w+(?:[:./-]\w+)*")
_TIME = "a al la las el los de del en por y menos media cuarto cuartos hora horas h minuto minutos"
_TIME += " min hoy manana mananas pasado tarde tardes noche noches madrugada mediodia medianoche"
_TIME += " esta este cada todos todas dia dias semana semanas mes meses viene proximo proxima"
_TIME += " siguiente dentro aqui punto para sobre hacia am pm diario un una uno lunes martes"
_TIME += " miercoles jueves viernes sabado sabados domingo domingos"
_TIME_WORDS = frozenset([*_TIME.split(), *_MONTHS, *_NUMBERS])
# Con lo que no acaba un cuándo: son ya de lo que hay que recordar.
_ENDINGS = "a al la las el los de del en por y para sobre hacia cada todos todas un"
_LINKS = frozenset(_ENDINGS.split())
_JOINS = frozenset(("que", "de", "para", "y"))  # «avísame a las 6 [de que] tengo médico»


def split(text: str) -> tuple[str, str] | None:
    """Separa cuándo es y qué hay que recordar: («mañana a las 6», «llamar al médico»). El cuándo
    puede ir delante, detrás o repartido, y cualquiera de los dos puede faltar (""). None si no
    está claro: con reglas no se adivina."""
    tokens = list(_WORD.finditer(text))
    words = [_plain(token[0]) for token in tokens]

    def is_time(i: int) -> bool:
        if words[i] == "que":  # solo en «la semana que viene»
            return words[i + 1 : i + 2] == ["viene"]
        return words[i] in _TIME_WORDS or words[i][:1].isdigit()

    def said(start: int, end: int) -> str:
        return text[tokens[start].start() : tokens[end - 1].end()] if start < end else ""

    start, end = 0, len(tokens)
    while start < end and words[start] in _JOINS - {"para"}:
        start += 1
    first = start
    while first < end and is_time(first):
        first += 1
    while first > start and words[first - 1] in _LINKS:
        first -= 1
    if words[first - 1 : first] == ["1"] and first > start and tokens[first - 1][0][:1].isalpha():
        # «mañana una cita»: ese «una» no es la hora, salvo en «a la una».
        first -= words[max(first - 2, start) : first - 1] != ["la"]
    before = said(start, first)
    if not _says_when(before):
        before, first = "", start
    last = end
    while last > first and is_time(last - 1):
        last -= 1
    after = said(last, end)
    if not _says_when(after):
        after, last = "", end
    while first < last and words[first] in _JOINS:
        first += 1
    what = said(first, last)
    when = f"{before} {after}".strip()
    if re.search(r"(?<![\w:./-])\d+ \d+(?![\w:./-])", _plain(when)):
        return None  # «a las 6 2 cafés»: ¿es la hora o es lo que hay que recordar?
    if before and after and _names_hour(before) and _names_hour(after):
        return None
    if what and words[last - 1] in _LINKS:
        return None  # se ha quedado a medias: «dar las [gracias]»
    return when, what


def _says_when(text: str) -> bool:
    try:
        return bool(text) and parse(text, datetime.now()) is not None
    except NoWhenError:
        return False
    except WhenError:  # lo dice, pero no vale («a las 25»): que se explique
        return True


def _names_hour(text: str) -> bool:
    plain = _plain(text)
    return bool(_CLOCK.search(plain) or _BARE_CLOCK.search(plain) or _delay(plain))


def _soonest(now: datetime, hour: int, minute: int, either: bool, only_today: bool) -> When:
    """La próxima vez que sea esa hora: «a las 6», dicho a las 10, son las 18:00. De día, una hora
    sin más nunca es de madrugada: dicho a las 19, son las 18:00 de mañana."""
    first = now.replace(hour=hour, minute=minute)
    options = [first]
    if either:
        options.append(first.replace(hour=(hour + 12) % 24) + timedelta(days=int(hour == 12)))
    if not only_today:
        options += [option + timedelta(days=1) for option in options]
    if either and 7 <= now.hour < 22:
        options = [option for option in options if option.hour >= 7]
    moment = min((option for option in options if option > now), default=None)
    if moment is None:
        raise WhenError("esa hora ya ha pasado")
    return When(moment, hour=moment.strftime("%H:%M"))


def _reasonable(moment: datetime, now: datetime) -> datetime:
    if moment <= now:
        raise WhenError("eso ya ha pasado")
    if moment - now > MAX_AHEAD:
        raise WhenError("está demasiado lejos: como mucho, dos años")
    return moment


def day_text(moment: datetime, now: datetime) -> str:
    """«hoy a las 18:00», «el viernes 25/12 a las 09:00»."""
    days = (moment.date() - now.date()).days
    date = f"{WEEKDAYS[moment.weekday()]} {moment:%d/%m}" + (
        f"/{moment.year}" if moment.year != now.year else ""
    )
    day = {0: "hoy", 1: f"mañana, {date},"}.get(days, f"el {date}")
    return f"{day} a las {moment:%H:%M}"
