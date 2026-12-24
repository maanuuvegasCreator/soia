"""Memoria de preferencias de la persona (f4-memoria-preferencias, decisión 33).

Lo que el asistente recuerda («prefiero el modo oscuro», «uso el equipo para editar vídeo»)
para adaptarse a cada persona, siempre:
- **local**: `$XDG_STATE_HOME/soia/memoria.json` (0600, carpeta 0700); nunca sale del equipo;
- **con permiso**: solo se guarda algo si la persona confirma la propuesta del asistente
  (herramienta `remember_preference`, nivel `usuario`, que se puede deshacer);
- **visible y borrable**: la app enseña la lista entera y deja olvidar cada cosa o todo.

Se lee en cada petición, así que el modelo no se reentrena: olvidar algo es inmediato y
completo. Va al final del prompt de sistema, salvo las expresiones propias de la persona
(`remember_expression`, decisión 53), que el agente traduce en la petición (`apply_memory`).
"""

from __future__ import annotations

import json
import os
import re
import secrets
import threading
import unicodedata
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

MAX_ITEMS = 50
MAX_TEXT = 200
# Caracteres de lo recordado que ve el modelo. Una memoria llena (50 líneas de 200) no cabría en
# su contexto y fallarían todas las preguntas. Lo normal ocupa mucho menos.
MAX_PROMPT = 2000


def default_path() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "soia" / "memoria.json"


@dataclass
class Item:
    id: str
    texto: str
    fecha: str


class MemoryStoreError(Exception):
    """La memoria no se puede leer o escribir."""


class Memory:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_path()
        self._lock = threading.Lock()

    def _read(self) -> list[Item]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError) as exc:
            raise MemoryStoreError(f"no se puede leer la memoria ({exc}).") from exc
        try:
            return [Item(**item) for item in raw]
        except TypeError as exc:
            raise MemoryStoreError("la memoria no tiene el formato esperado.") from exc

    def _write(self, items: list[Item]) -> None:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = self.path.with_name(f".{self.path.name}.{os.getpid()}.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps([asdict(i) for i in items], ensure_ascii=False))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.path)

    def add(self, text: str) -> Item:
        text = " ".join(text.split())[:MAX_TEXT]
        if not text:
            raise ValueError("no hay nada que recordar")
        item = Item(secrets.token_hex(6), text, datetime.now(UTC).isoformat(timespec="seconds"))
        with self._lock:
            items = [i for i in self._read() if i.texto != text]
            items.append(item)
            if len(items) > MAX_ITEMS:
                raise ValueError(
                    f"ya recuerdo {MAX_ITEMS} cosas; olvida alguna desde la app antes de añadir más"
                )
            self._write(items)
        return item

    def remove(self, item_id: str) -> bool:
        with self._lock:
            items = self._read()
            kept = [i for i in items if i.id != item_id]
            if len(kept) == len(items):
                return False
            self._write(kept)
            return True

    def items(self) -> list[Item]:
        with self._lock:
            return self._read()

    def clear(self) -> None:
        with self._lock:
            self.path.unlink(missing_ok=True)

    def texts(self) -> list[str]:
        """Lo recordado, solo el texto. Vacío si la memoria no se puede leer."""
        try:
            return [i.texto for i in self.items()]
        except MemoryStoreError:
            return []

    def prompt_text(self) -> str:
        """Para el prompt de sistema. Vacío si no hay nada (o si la memoria no se puede leer)."""
        return prompt_section(self.texts())


def prompt_section(texts: list[str]) -> str:
    """El trozo del prompt con lo recordado (también lo usa `evaluar` con memoria inventada).
    Si es demasiado, lo último que se ha pedido recordar."""
    lines, room = "", MAX_PROMPT
    for text in reversed(texts):
        line = f"- {text}\n"
        room -= len(line)
        if room < 0:
            break
        lines = line + lines
    if not lines:
        return ""
    lines = lines.rstrip("\n")
    return f"\n\nLo que la persona te ha pedido que recuerdes (tenlo en cuenta):\n{lines}"


# --- Expresiones propias de la persona (f6-expresiones-memoria, decisión 53) ---
#
# Un modelo pequeño no relaciona bien «ponme el modo cueva» con una línea de la memoria que está
# al final de un prompt largo (medido con `evaluar`). Por eso, antes de preguntar al modelo:
# - las definiciones que guarda `remember_expression` («modo cueva» significa el modo oscuro,
#   siempre con esa forma) se traducen en la petición: al modelo le llega «Ponme el modo oscuro»,
#   y esa línea ya no se repite en el prompt de sistema;
# - otras frases recordadas con una expresión entre comillas que aparece en la petición se
#   repiten justo detrás de la petición.
# Es solo texto, sin modelo: no entrena nada y deja de aplicarse en cuanto se olvida la línea.
# No se traduce nada si la petición habla de las propias expresiones («¿qué significa…?»,
# «apunta que…»), ni lo que la persona escribe entre comillas.

QUOTED = re.compile(
    r"«([^«»]{2,60})»|“([^“”]{2,60})”|\"([^\"]{2,60})\""
    # Comillas simples solo si no van pegadas a una letra (no son apóstrofos: «l'ordenador»).
    r"|(?<!\w)'([^']{2,60})'(?!\w)|(?<!\w)\u2018([^\u2018\u2019]{2,60})\u2019(?!\w)"
)
MAX_EXPRESSION = 60
MAX_MEANING = 100
DEFINITION = re.compile(rf"^«([^«»]{{1,{MAX_EXPRESSION}}})» significa ([^«»]{{1,{MAX_MEANING}}})$")
# La petición habla de una expresión (la define, pregunta qué significa o pide recordar u
# olvidar algo). Solo construcciones concretas: «recuérdame poner…» o «te digo que pongas…»
# son peticiones normales y sí se traducen. Se busca en el texto sin tildes.
ABOUT_EXPRESSIONS = re.compile(
    r"(?<!\w)(?:significa(?:n|do)?|quiere(?:s|n)? decir|me refiero|se refiere|"
    r"cuando (?:digo|diga|dices|dice)|(?:lo|la|le|los|las) (?:llamo|llamas|llama)|"
    r"apuntate(?:lo)?|apunta(?:te)? que|recuerda que|olvida(?:te)? (?:que|lo del?|la expresion))"
    r"(?!\w)"
)
ARTICLES = ("el ", "la ", "los ", "las ", "un ", "una ", "mi ", "mis ")
AFTER_ARTICLE = frozenset(a.strip() for a in ARTICLES) | {"al", "del"}
MAX_SUBSTITUTIONS = 20  # una petición normal tiene una o dos; así no crece sin límite


def _clean(text: str) -> str:
    return " ".join(text.replace("«", "").replace("»", "").split()).strip(" .")


def definition_text(expression: str, meaning: str) -> str:
    """Cómo guarda `remember_expression` una expresión: la única forma que se traduce."""
    return f"«{_clean(expression)}» significa {_clean(meaning)}"


def same_expression(line: str, other: str) -> bool:
    """Si dos líneas recordadas definen la misma expresión (sin mayúsculas ni tildes)."""
    a, b = DEFINITION.match(line), DEFINITION.match(other)
    return a is not None and b is not None and _plain(a.group(1)) == _plain(b.group(1))


def _plain_with_map(text: str) -> tuple[str, list[int]]:
    """Sin mayúsculas, sin tildes y con los espacios normalizados (también para la voz), y de
    qué carácter del original sale cada carácter del resultado."""
    out: list[str] = []
    origin: list[int] = []
    for index, char in enumerate(text):
        decomposed = unicodedata.normalize("NFKD", char.casefold())
        for piece in decomposed:
            if unicodedata.combining(piece):
                continue
            if piece.isspace():
                if not out or out[-1] == " ":
                    continue
                piece = " "
            out.append(piece)
            origin.append(index)
    if out and out[-1] == " ":
        out.pop()
        origin.pop()
    return "".join(out), origin


def _plain(text: str) -> str:
    return _plain_with_map(text)[0]


def _variants(phrase: str) -> list[tuple[str, bool]]:
    """La expresión, y sin su artículo («el trasto» también vale para «al trasto»). Nada si no
    tiene ni una letra o cifra (no se puede buscar)."""
    plain = _plain(phrase)
    if not any(c.isalnum() for c in plain):
        return []
    found = [(plain, False)]
    for article in ARTICLES:
        if plain.startswith(article) and any(c.isalnum() for c in plain[len(article) :]):
            found.append((plain[len(article) :], True))
    return found


def _find(expression: str, plain: str) -> list[tuple[int, int]]:
    pattern = rf"(?<!\w){re.escape(expression)}(?!\w)"
    return [(m.start(), m.end()) for m in re.finditer(pattern, plain)]


def _strip_article(text: str) -> str:
    lowered = text.casefold()
    for article in ARTICLES:
        if lowered.startswith(article) and len(text) > len(article):
            return text[len(article) :]
    return text


def _quoted_phrases(text: str) -> list[str]:
    return [next(g for g in m.groups() if g is not None) for m in QUOTED.finditer(text)]


def relevant(request: str, texts: list[str]) -> list[str]:
    """Las líneas recordadas con alguna expresión entre comillas que aparece en la petición."""
    plain = _plain(unicodedata.normalize("NFC", request))
    return [
        text
        for text in texts
        if any(_find(v, plain) for p in _quoted_phrases(text) for v, _ in _variants(p))
    ]


def request_with_memory(request: str, texts: list[str]) -> str:
    """La petición tal como le llega al modelo (ver `apply_memory`)."""
    return apply_memory(request, texts)[0]


def translate(request: str, texts: list[str]) -> tuple[str, list[str]]:
    """La petición con las expresiones de la persona cambiadas por lo que quieren decir («pon el
    modo cueva» → «pon el modo oscuro»), y lo recordado que se ha usado para eso."""
    request = unicodedata.normalize("NFC", request)  # «café» con la tilde aparte, también
    plain, origin = _plain_with_map(request)
    about = ABOUT_EXPRESSIONS.search(plain) is not None
    quoted = [(m.start(), m.end()) for m in QUOTED.finditer(request)]
    candidates: list[tuple[int, int, int, str, str]] = []  # largo, inicio, fin, sustituto, línea
    for text in [] if about else texts:
        definition = DEFINITION.match(text)
        if definition is None:
            continue
        expression, meaning = definition.groups()
        meaning = meaning.rstrip(" .")  # líneas antiguas con punto final
        for variant, stripped in _variants(expression):
            for start, end in _find(variant, plain):
                begin, finish = origin[start], origin[end - 1] + 1
                while finish < len(request) and unicodedata.combining(request[finish]):
                    finish += 1  # tildes sueltas que NFC no compone («q́»)
                if any(q_start <= begin and finish <= q_end for q_start, q_end in quoted):
                    continue  # lo que la persona escribe entre comillas no se toca
                # «pon el modo cueva» + «el modo oscuro»: sin repetir el artículo
                before = plain[:start].split()
                after_article = bool(before) and before[-1] in AFTER_ARTICLE
                replacement = _strip_article(meaning) if stripped or after_article else meaning
                candidates.append((end - start, begin, finish, replacement, text))
    spans: list[tuple[int, int, str]] = []
    used: list[str] = []
    # La expresión más larga gana («modo cueva» antes que «modo»).
    for _, begin, finish, replacement, text in sorted(candidates, key=lambda c: (-c[0], c[1])):
        if len(spans) >= MAX_SUBSTITUTIONS:
            break
        if any(begin < b_end and b_start < finish for b_start, b_end, _ in spans):
            continue
        spans.append((begin, finish, replacement))
        if text not in used:
            used.append(text)
    for begin, finish, replacement in sorted(spans, reverse=True):
        request = request[:begin] + replacement + request[finish:]
    return request, used


def apply_memory(request: str, texts: list[str]) -> tuple[str, list[str]]:
    """La petición para el modelo y lo recordado que va en el prompt de sistema: todo menos las
    definiciones ya traducidas, que repetidas allí confunden a los modelos pequeños."""
    # Las definiciones nunca van como nota: o se traducen o se quedan en el sistema.
    notes = [t for t in relevant(request, texts) if DEFINITION.match(t) is None]
    request, used = translate(request, texts)
    rest = [t for t in texts if t not in used]
    if not notes:
        return request, rest
    note = f"(Lo que recuerdas de esta persona y viene al caso: {' '.join(notes)})"
    return f"{request}\n\n{note}", rest
