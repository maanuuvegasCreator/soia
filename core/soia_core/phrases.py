"""Frases que se entienden con reglas fijas, sin preguntar al modelo (decisión 72).

Un atajo del manifiesto (`[[atajos]]`, ver tools/README.md) lleva frases con esta escritura:

    sube el volumen              esas palabras, en ese orden
    (sube|aumenta) el volumen    una de las dos
    [el] modo oscuro             la palabra puede no estar
    el volumen al {porcentaje}   el valor de un argumento: un entero, una de sus opciones o un
                                 texto (las palabras que haga falta)

Solo vale si la frase es **toda** la petición: «no subas el volumen» o «sube el volumen cuando
empiece la película» le tocan al modelo. Dan igual las mayúsculas, las tildes, los signos y las
fórmulas de cortesía de alrededor («oye, ¿puedes subir el volumen, por favor?»).

La petición se compara como texto con expresiones regulares hechas del manifiesto: nunca se
ejecuta nada de ella.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass

MAX_REQUEST = 300  # caracteres: algo más largo no es una orden corta, y le toca al modelo

# Lo que se dice alrededor sin cambiar lo que se pide. Con la misma escritura que las frases.
BEFORE = (
    "(oye|hola|buenas|buenos dias|buenas tardes|buenas noches|eh|venga|anda|a ver|por favor|porfa"
    "|porfavor|asistente|soia|s o i a|ahora|y|vale|ok|bueno|bien|perfecto|genial|gracias|pues"
    "|muchas gracias|luego|despues|ademas|tambien)"
)
ASKING = "[me] (puedes|podrias|quiero|quisiera|gustaria|necesito)"
AFTER = "(por favor|porfa|porfavor|gracias|muchas gracias|anda|venga|ya|ahora|ahora mismo)"

# «-10» se queda entero y no casa con {porcentaje}: sin el signo, sería otro número.
WORD = re.compile(r"(?<!\w)[-\u2212]\d+|\w+")
TOKEN = re.compile(r"\s*(?:([()\[\]|])|\{([a-z][a-z0-9_]*)\}|([^\s()\[\]{}|]+))")


class PhraseError(ValueError):
    """La frase no está bien escrita."""


def _plain(text: str) -> str:
    """Sin mayúsculas ni tildes, letra a letra: los sitios siguen siendo los mismos."""
    out = []
    for char in text:
        base = unicodedata.normalize("NFD", char)[0].lower()
        out.append(base if len(base) == 1 else char)
    return "".join(out)


@dataclass(frozen=True)
class Words:
    """Una petición, palabra a palabra: cómo se compara y dónde está cada una."""

    original: str
    text: str  # las palabras simplificadas, cada una con un espacio detrás
    spans: tuple[tuple[int, int], ...]  # de cada palabra, en `original`
    starts: tuple[int, ...]  # dónde empieza cada una en `text`

    def slice(self, start: int, end: int) -> str:
        """Lo que escribió la persona entre dos sitios de `text`, con sus tildes y signos."""
        places = zip(self.spans, self.starts, strict=True)
        inside = [span for span, at in places if start <= at < end]
        return self.original[inside[0][0] : inside[-1][1]]


def split(request: str) -> Words | None:
    """La petición lista para comparar; None si es demasiado larga para ser una orden corta."""
    request = unicodedata.normalize("NFC", request)
    if len(request) > MAX_REQUEST:
        return None
    text, spans, starts = "", [], []
    for found in WORD.finditer(_plain(request)):
        spans.append(found.span())
        starts.append(len(text))
        text += found[0] + " "
    return Words(request, text, tuple(spans), tuple(starts))


@dataclass(frozen=True)
class Slot:
    """Cómo se toma un argumento de la petición: qué puede haber ahí y qué valor es."""

    pattern: str
    read: Callable[[Words, int, int], object]


INTEGER = Slot(r"\d{1,9} ", lambda words, start, end: int(words.text[start:end]))
TEXT = Slot(r"(?:\S+ )+?", Words.slice)  # las palabras justas para que encaje lo demás


def one_of(options: Sequence[str]) -> Slot:
    """Una de las opciones del argumento, se escriba con tildes o sin ellas."""
    values: dict[str, str] = {}
    for option in options:
        words = split(option)
        assert words is not None
        values[words.text] = option
    longest_first = sorted(values, key=len, reverse=True)  # «gris oscuro» antes que «gris»
    return Slot(
        "|".join(map(re.escape, longest_first)),
        lambda words, start, end: values[words.text[start:end]],
    )


def _translate(phrase: str, capture: Callable[[str], str]) -> str:
    """La expresión regular de una frase. Cada palabra lleva su espacio detrás, así que lo que
    es opcional se quita sin dejar huecos."""
    out: list[str] = []
    closing: list[str] = []  # lo que cierra cada paréntesis abierto
    at = 0
    phrase = phrase.strip()
    while at < len(phrase):
        found = TOKEN.match(phrase, at)
        if found is None:
            raise PhraseError(f"no se entiende «{phrase[at:]}».")
        at = found.end()
        sign, name, word = found.groups()
        if name is not None:
            out.append(capture(name))
        elif word is not None:
            words = WORD.findall(_plain(unicodedata.normalize("NFC", word)))
            if not words:
                raise PhraseError(f"«{word}» no es una palabra.")
            out += [re.escape(w) + " " for w in words]
        elif sign in ("(", "["):
            out.append("(?:")
            closing.append(")" if sign == "(" else "]")
        elif sign == "|":
            if not closing:
                raise PhraseError("«|» solo va entre paréntesis o corchetes.")
            out.append("|")
        elif not closing or closing.pop() != sign:
            raise PhraseError(f"sobra «{sign}».")
        else:
            out.append(")" if sign == ")" else ")?")
    if closing:
        raise PhraseError(f"falta «{closing[-1]}».")
    return "".join(out)


# Lo que separa dos peticiones: «pon el modo oscuro y baja el volumen», «sube el volumen, luego…».
_AND = "(?:y|e|luego|despu[eé]s|adem[aá]s|tambi[eé]n),?"
JOINED = re.compile(rf"(?:\s*[,;.]\s+|\s+(?={_AND}\s))(?:{_AND}\s+)*", re.IGNORECASE)
MAX_ORDERS = 4  # más cosas en una frase ya no son una lista de órdenes
# «Baja la música, que es muy tarde»: tras una coma, esto aclara lo anterior; no pide otra cosa.
_ASIDE = re.compile(
    r"(?:que|porque|pues|pero|si|cuando|como|aunque|para|as[ií]|sin|hasta|menos|salvo)\b",
    re.IGNORECASE,
)


def _no_capture(name: str) -> str:
    raise PhraseError(f"{{{name}}} no va aquí.")


_BEFORE = f"(?:{_translate(BEFORE, _no_capture)})*(?:{_translate(ASKING, _no_capture)})?"
_AFTER = f"(?:{_translate(AFTER, _no_capture)})*"
_COURTESY = re.compile(_BEFORE + _AFTER)


@dataclass(frozen=True)
class Phrase:
    source: str
    pattern: re.Pattern[str]
    captures: tuple[tuple[str, Slot], ...]  # los argumentos que lleva

    @property
    def free(self) -> bool:
        """Si lleva un texto cualquiera: puede encajar con algo que otra frase dice exacto."""
        return any(slot is TEXT for _, slot in self.captures)

    def match(self, words: Words) -> dict[str, object] | None:
        """Los argumentos que lleva la petición, si es exactamente esta frase."""
        found = self.pattern.fullmatch(words.text)
        if found is None:
            return None
        # Sin los de una parte opcional que no está en la petición.
        return {
            name: slot.read(words, *found.span(name))
            for name, slot in self.captures
            if found[name] is not None
        }


def compile_phrase(phrase: str, slot: Callable[[str], Slot]) -> Phrase:
    """Prepara una frase. `slot` dice cómo se toma un argumento, o lanza PhraseError si no se puede
    tomar de la petición."""
    captures: list[tuple[str, Slot]] = []

    def capture(name: str) -> str:
        if any(name == other for other, _ in captures):
            raise PhraseError(f"{{{name}}} está dos veces.")
        captures.append((name, slot(name)))
        return f"(?P<{name}>{captures[-1][1].pattern})"

    pattern = re.compile(_BEFORE + _translate(phrase, capture) + _AFTER)
    if pattern.fullmatch("") or pattern.fullmatch("cualquiera "):
        raise PhraseError("vale para cualquier petición: necesita alguna palabra fija.")
    return Phrase(phrase, pattern, tuple(captures))


def orders(request: str) -> list[tuple[int, int]]:
    """Dónde empieza y acaba cada petición, si la frase lleva varias; [] si lleva una."""
    places, start, joint = [], 0, ""
    for found in [*JOINED.finditer(request), None]:
        end = found.start() if found else len(request)
        if joint.strip() in {",", ";"} and _ASIDE.match(request, start):
            return []
        words = split(request[start:end])
        if words is None:
            return []
        if not _COURTESY.fullmatch(words.text):  # «oye, …» no es una petición
            places.append((start, end))
        start, joint = (found.end(), found[0]) if found else (end, "")
    return places if 1 < len(places) <= MAX_ORDERS else []


def verb(request: str) -> str:
    """La primera palabra de una petición, sin la cortesía: «abre», en «oye, abre Firefox»."""
    words = split(request)
    courtesy = re.match(_BEFORE, words.text) if words else None
    left = words.text[courtesy.end() :].split() if words and courtesy else []
    return left[0] if left else ""
