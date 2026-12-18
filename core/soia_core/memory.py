"""Memoria de preferencias de la persona (f4-memoria-preferencias, decisión 33).

Lo que el asistente recuerda («prefiero el modo oscuro», «uso el equipo para editar vídeo»)
para adaptarse a cada persona, siempre:
- **local**: `$XDG_STATE_HOME/soia/memoria.json` (0600, carpeta 0700); nunca sale del equipo;
- **con permiso**: solo se guarda algo si la persona confirma la propuesta del asistente
  (herramienta `remember_preference`, nivel `usuario`, que se puede deshacer);
- **visible y borrable**: la app enseña la lista entera y deja olvidar cada cosa o todo.

Se añade al prompt de sistema en cada petición, así que el modelo no se reentrena: olvidar
algo es inmediato y completo.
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
    """El trozo del prompt con lo recordado (también lo usa `evaluar` con memoria inventada)."""
    if not texts:
        return ""
    lines = "\n".join(f"- {t}" for t in texts)
    return f"\n\nLo que la persona te ha pedido que recuerdes (tenlo en cuenta):\n{lines}"


# --- Expresiones propias de la persona (f6-lora-local, decisión 53) ---
#
# Un modelo pequeño no relaciona bien «ponme el modo cueva» con una línea de la memoria que está
# al final de un prompt largo (medido con `evaluar`). Por eso, antes de preguntar al modelo:
# - si lo recordado es una definición («modo cueva» significa el modo oscuro), la expresión se
#   cambia por su significado en la petición: al modelo le llega «Ponme el modo oscuro»;
# - si es otra frase con una expresión entre comillas que aparece en la petición, esa frase se
#   repite justo detrás de la petición.
# Es solo texto, sin modelo: no entrena nada y deja de aplicarse en cuanto se olvida la línea.

QUOTED = re.compile(r"«([^«»]{2,60})»|“([^“”]{2,60})”|\"([^\"]{2,60})\"")
DEFINITION = re.compile(
    r"^\s*[«“\"]([^«»“”\"]{2,60})[»”\"]\s+(?:significa|quiere decir|es)\s*:?\s+(.{1,150}?)[\s.]*$",
    re.IGNORECASE | re.DOTALL,
)
ARTICLES = ("el ", "la ", "los ", "las ", "un ", "una ", "mi ", "mis ")
AFTER_ARTICLE = frozenset(a.strip() for a in ARTICLES) | {"al", "del"}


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
    """La expresión, y sin su artículo («el trasto» también vale para «al trasto»)."""
    plain = _plain(phrase)
    found = [(plain, False)]
    for article in ARTICLES:
        if plain.startswith(article) and len(plain) > len(article) + 2:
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


def relevant(request: str, texts: list[str]) -> list[str]:
    """Las líneas recordadas con alguna expresión entre comillas que aparece en la petición."""
    plain = _plain(request)
    hits = []
    for text in texts:
        phrases = [next(g for g in m.groups() if g is not None) for m in QUOTED.finditer(text)]
        if any(_find(v, plain) for p in phrases for v, _ in _variants(p)):
            hits.append(text)
    return hits


def request_with_memory(request: str, texts: list[str]) -> str:
    """La petición con las expresiones definidas ya traducidas y, detrás, las demás líneas
    recordadas que vienen al caso (si hay alguna)."""
    return apply_memory(request, texts)[0]


def apply_memory(request: str, texts: list[str]) -> tuple[str, list[str]]:
    """La petición para el modelo y lo recordado que va en el prompt de sistema: todo menos las
    definiciones ya traducidas, que repetidas allí confunden a los modelos pequeños."""
    plain, origin = _plain_with_map(request)
    spans: list[tuple[int, int, str]] = []  # inicio y fin en el original, y el sustituto
    used: list[str] = []
    for text in texts:
        definition = DEFINITION.match(text)
        if definition is None:
            continue
        expression, meaning = definition.groups()
        found = False
        for variant, stripped in _variants(expression):
            for start, end in _find(variant, plain):
                begin, finish = origin[start], origin[end - 1] + 1
                if any(begin < b_end and b_start < finish for b_start, b_end, _ in spans):
                    continue  # ya traducido por otra expresión (o por la variante larga)
                # «pon el modo cueva» + «el modo oscuro»: sin repetir el artículo
                before = plain[:start].split()
                after_article = bool(before) and before[-1] in AFTER_ARTICLE
                replacement = _strip_article(meaning) if stripped or after_article else meaning
                spans.append((begin, finish, replacement))
                found = True
        if found:
            used.append(text)
    notes = [t for t in relevant(request, texts) if t not in used]
    for begin, finish, replacement in sorted(spans, reverse=True):
        request = request[:begin] + replacement + request[finish:]
    rest = [t for t in texts if t not in used]
    if not notes:
        return request, rest
    note = f"(Lo que recuerdas de esta persona y viene al caso: {' '.join(notes)})"
    return f"{request}\n\n{note}", rest
