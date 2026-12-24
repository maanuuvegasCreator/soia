"""Los archivos de la persona: cuáles son y cómo cambiarlos de sitio (f10-archivos).

«La foto de la playa», «los PDF de Descargas» o «lo último que he descargado» se entienden con
reglas fijas, como los recordatorios (decisión 70): el modelo copia las palabras de la persona y
aquí se convierten en archivos (decisión 75).

- `find(texto)`: los archivos que son, con los que mejor encajan primero.
- `pick(texto)`: los que hay que cambiar. Si no está claro cuáles, `ArgumentError` y se pregunta.
- `folder(texto)`: la carpeta de la que se habla.
- `move(...)` y `undo(...)`: los mueven y los devuelven a su sitio.

Tres cosas no pasan nunca, se pida lo que se pida: salir de la carpeta personal, tocar algo oculto
(`.ssh`, `.config`, la papelera) y pisar o borrar un archivo. Los enlaces no se siguen.
"""

from __future__ import annotations

import errno
import os
import re
import stat
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from .phrases import split
from .tool import ArgumentError, size_text
from .when import MONTHS

MAX_SEEN = 200_000  # archivos que se miran, como mucho
MAX_SECONDS = 8.0  # y cuánto se tarda, como mucho
MAX_MOVE = 200  # archivos que se cambian de sitio de una vez
MAX_NAME = 255  # bytes: lo que admite el sistema de archivos
MAX_LISTED = 8  # nombres que se enseñan antes de «y 12 más»
PARTIAL = (".part", ".crdownload", ".download", ".tmp")  # descargas a medias

# --- Tipos de archivo -------------------------------------------------------------------------

IMAGES = "jpg jpeg png gif webp heic heif avif bmp tif tiff svg raw cr2 nef arw dng"
VIDEOS = "mp4 mkv avi mov webm m4v mpg mpeg wmv flv 3gp"
AUDIO = "mp3 flac ogg opus wav m4a aac wma"
TEXTS = "pdf odt doc docx rtf txt md epub"
SHEETS = "ods xls xlsx csv"
SLIDES = "odp ppt pptx"
ARCHIVES = "zip rar 7z tar gz tgz bz2 xz zst"
PROGRAMS = "appimage flatpakref rpm deb exe msi iso"


def _suffixes(*lists: str) -> frozenset[str]:
    return frozenset(f".{name}" for names in lists for name in names.split())


DOCUMENTS = _suffixes(TEXTS, SHEETS, SLIDES)
FOLDERS = frozenset({"/"})  # en vez de extensiones: solo carpetas
ANY = frozenset[str]()
# Cómo lo dice la persona (en singular) y qué archivos son.
KINDS: dict[str, frozenset[str]] = {
    "archivo": ANY,
    "fichero": ANY,
    "foto": _suffixes(IMAGES),
    "fotografia": _suffixes(IMAGES),
    "imagen": _suffixes(IMAGES),
    "video": _suffixes(VIDEOS),
    "pelicula": _suffixes(VIDEOS),
    "musica": _suffixes(AUDIO),
    "cancion": _suffixes(AUDIO),
    "audio": _suffixes(AUDIO),
    "documento": DOCUMENTS,
    "excel": _suffixes(SHEETS),
    "word": _suffixes("doc docx odt"),
    "powerpoint": _suffixes(SLIDES),
    "presentacion": _suffixes(SLIDES),
    "comprimido": _suffixes(ARCHIVES),
    "carpeta": FOLDERS,
} | {
    name: _suffixes(name)
    for name in f"{IMAGES} {VIDEOS} {AUDIO} {TEXTS} {SHEETS} {SLIDES} {ARCHIVES} {PROGRAMS}".split()
    if name not in {"raw", "md"}
}
# Las subcarpetas con las que se ordena otra. Lo que no es de ninguna se queda donde está.
GROUPS = (
    ("Imágenes", _suffixes(IMAGES)),
    ("Vídeos", _suffixes(VIDEOS)),
    ("Música", _suffixes(AUDIO)),
    ("Documentos", DOCUMENTS),
    ("Comprimidos", _suffixes(ARCHIVES)),
    ("Programas", _suffixes(PROGRAMS)),
)

# Las carpetas de la persona: cómo las llama xdg-user-dirs y cómo las llama la gente.
USER_FOLDERS = {
    "DOWNLOAD": ("Descargas", "Downloads"),
    "DESKTOP": ("Escritorio", "Desktop"),
    "DOCUMENTS": ("Documentos", "Documents", "Mis documentos"),
    "PICTURES": ("Imágenes", "Pictures", "Fotos"),
    "MUSIC": ("Música", "Music"),
    "VIDEOS": ("Vídeos", "Videos"),
}

MANY = {"los", "las", "mis", "unos", "unas", "todo", "todos", "todas"}
ONE = {"el", "la", "un", "una", "mi"}
LATEST = {"ultimo", "ultima", "reciente"}
LATEST_ONES = {"ultimos", "ultimas", "recientes"}
_DOWNLOADED = (
    "descargado descargada descargados descargadas descargue bajado bajada bajados bajadas"
)
DOWNLOADED = {*_DOWNLOADED.split(), "baje"}
# Lo que se dice sin que ayude a saber cuál es.
_FILLER = (
    "lo de del en que a al y con por para se me he ha hay tengo tenia esta estan este ese esa "
    "cosa cosas nombre llama llaman llamado llamada guardado guardada guarde puse mas nuevo nueva "
    "nuevos nuevas"
)
FILLER = MANY | ONE | LATEST | LATEST_ONES | DOWNLOADED | set(_FILLER.split())
_MONTH_NUMBER = {name: number for number, name in enumerate(MONTHS.split(), start=1)}

# «hoy», «la semana pasada»… (sin tildes): de cuándo es.
_PERIOD = re.compile(
    r"\b(?:de |del |en )?(?:(hoy)|(ayer)|(esta semana)|(?:la )?(semana pasada)|(este mes)"
    r"|(?:el )?(mes pasado)|(este ano)|(?:el )?(ano pasado)) "
)
# «… de Descargas», «… que hay en el escritorio»: en qué carpeta.
_INSIDE = re.compile(
    r"\b(?:que (?:hay|estan|esta|tengo) )?(?:guardad[oa]s? )?(?:dentro de|de|del|en) "
    r"((?:mis?|la|las|el|los) )?(carpeta )?((?:\S+ )+)$"
)


def _raw_home() -> Path:
    return Path(os.environ.get("HOME") or Path.home())


def home() -> Path:
    """La carpeta personal, sin enlaces: en Fedora Atomic, /home lleva a /var/home."""
    return _raw_home().resolve()


def _below_home(text: str) -> str:
    """Una ruta como «~/Documentos/a.pdf», desde la carpeta personal; lo que no lo es, igual."""
    for start in ("~", home().as_posix(), _raw_home().as_posix()):
        if text.startswith(f"{start}/"):
            return text[len(start) + 1 :]
    return text


def plain(text: str) -> str:
    """Sin mayúsculas, tildes ni signos: «IMG_01-Playa.jpg» → «img 01 playa jpg»."""
    words = split(text[:300])
    return " ".join(words.text.replace("_", " ").split()) if words else ""


def label(path: Path) -> str:
    """La ruta como la ve la persona. Un nombre puede llevar cualquier carácter: los que no se ven
    (un salto de línea) no llegan ni a la pantalla ni al modelo."""
    try:
        text = "~/" + path.relative_to(home()).as_posix()
    except ValueError:
        text = path.as_posix()
    text = "Carpeta personal" if text == "~/." else text
    return "".join(c if c.isprintable() else "\N{REPLACEMENT CHARACTER}" for c in text)


def listed(paths: Sequence[Path]) -> str:
    """«a.jpg, b.jpg y 12 más»."""
    names = [label(p).rsplit("/", 1)[-1] for p in paths[:MAX_LISTED]]
    more = len(paths) - len(names)
    return ", ".join(names) + (f" y {more} más" if more else "")


def counted(paths: Sequence[Path]) -> str:
    """«la carpeta «Viaje»», «el archivo «a.pdf»» o «12 archivos»."""
    if len(paths) > 1:
        return f"{len(paths)} archivos"
    kind = "la carpeta" if paths[0].is_dir() else "el archivo"
    return f"{kind} «{listed(paths)}»"


# --- Carpetas ---------------------------------------------------------------------------------


def user_folders() -> dict[str, Path]:
    """Descargas, Escritorio…: por sus nombres (con `plain`), dónde están de verdad."""
    base = home()
    try:
        text = (base / ".config" / "user-dirs.dirs").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        text = ""
    found: dict[str, Path] = {}
    for key, names in USER_FOLDERS.items():
        match = re.search(rf'^XDG_{key}_DIR="\$HOME/([^"]+)"', text, re.MULTILINE)
        places = [base / match[1].rstrip("/")] if match else []
        places += [base / name for name in names]
        place = next((p for p in places if p.is_dir() and _allowed(p)), None)
        if place is not None:
            found |= {plain(name): place for name in (*names, place.name)}
    return found


def _allowed(path: Path) -> bool:
    """Dentro de la carpeta personal, sin nada oculto por el camino y sin salir por un enlace."""
    base = home()
    try:
        parts = path.relative_to(base).parts
        real = path.resolve().relative_to(base).parts
    except (ValueError, OSError):
        return False
    return not any(part.startswith(".") for part in (*parts, *real))


def _folders_in(base: Path) -> list[Path]:
    return [entry.path for entry in _inside(base) if entry.is_dir]


def _child(base: Path, name: str) -> Path | None:
    """La subcarpeta con ese nombre, sin mirar mayúsculas ni tildes si no hay otra igual."""
    inside = _folders_in(base)
    same = [p for p in inside if p.name == name]
    same = same or [p for p in inside if plain(p.name) == plain(name) != ""]
    return same[0] if len(same) == 1 else None


def folder(text: str, create: bool = False) -> Path:
    """La carpeta de la que se habla: «Descargas», «la carpeta Facturas», «Documentos/Facturas».

    Con `create`, la última parte de una ruta puede no existir todavía: se devuelve igual y quien
    llama la crea. Nunca se crea una sin decir dónde.
    """
    base, text = home(), text.strip().strip("«»\"'").strip()
    if text == "~" or Path(text) in (base, _raw_home()):
        return base
    text = _below_home(text).strip("/")
    if "/" not in text:
        while text:
            if plain(text) in ("carpeta personal", "personal", "inicio"):
                return base
            if (place := _child(base, text) or user_folders().get(plain(text))) is not None:
                return place
            if (
                word := re.match(r"(?i)(?:a|al|en|de|del|el|la|los|las|mis?|carpeta)\s+", text)
            ) is None:
                break
            text = text[word.end() :].strip("«»\"' ")
    first, *rest = [part.strip() for part in text.split("/") if part.strip()] or [""]
    if any(part in ("..", ".") or part.startswith(".") for part in (first, *rest)):
        raise ArgumentError("las carpetas ocultas no se tocan")
    place = _child(base, first) or user_folders().get(plain(first))
    if place is None and not rest:
        same = [p for p in _all_folders() if plain(p.name) == plain(first)]
        if len(same) > 1:
            names = ", ".join(label(p) for p in same[:5])
            raise ArgumentError(f"hay varias carpetas «{first}»: {names}", "Pregúntale cuál")
        place = same[0] if same else None
    if place is None:
        raise ArgumentError(
            f"no hay ninguna carpeta «{first}»",
            "Si quiere una nueva, pregúntale dentro de cuál y da la ruta: «Documentos/Facturas»",
        )
    for index, part in enumerate(rest):
        below = _child(place, part)
        if below is None and create and index == len(rest) - 1:
            return place / checked_name(part)
        if below is None:
            raise ArgumentError(f"en {label(place)} no hay ninguna carpeta «{part}»")
        place = below
    return place


def _all_folders() -> list[Path]:
    return [entry.path for entry in _walk(home()) if entry.is_dir]


# --- Buscar -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Entry:
    path: Path
    is_dir: bool
    size: int
    changed: float  # cuándo se cambió (o se descargó) por última vez


def _inside(top: Path) -> Iterator[Entry]:
    """Lo que hay suelto en una carpeta, sin lo oculto, los enlaces ni las descargas a medias."""
    try:
        with os.scandir(top) as entries:
            found = sorted(entries, key=lambda e: e.name)
    except OSError:
        return
    for item in found:
        if item.name.startswith(".") or item.name.endswith(PARTIAL):
            continue
        try:
            info = item.stat(follow_symlinks=False)
        except OSError:
            continue
        if stat.S_ISDIR(info.st_mode):
            yield Entry(Path(item.path), True, 0, info.st_mtime)
        elif stat.S_ISREG(info.st_mode):
            yield Entry(Path(item.path), False, info.st_size, info.st_mtime)


def _walk(top: Path) -> Iterator[Entry]:
    """Todo lo que hay dentro de una carpeta y de las suyas."""
    seen, limit = 0, time.monotonic() + MAX_SECONDS
    pending = [top]
    while pending:
        for entry in _inside(pending.pop()):
            seen += 1
            if seen > MAX_SEEN or time.monotonic() > limit:
                return
            if entry.is_dir:
                pending.append(entry.path)
            yield entry


@dataclass(frozen=True)
class Wanted:
    """Lo que se ha entendido de «las fotos de la playa de esta semana»."""

    folder: Path | None = None
    kind: frozenset[str] = ANY
    words: tuple[str, ...] = ()  # lo que tiene que estar en el nombre (o en el de su carpeta)
    since: float = 0.0
    until: float = float("inf")
    latest: bool = False  # solo el último
    many: bool = False  # los que haya, y no uno
    named: bool = False  # dice qué es («la foto…», «lo último…»): no puede ser otra cosa

    @property
    def empty(self) -> bool:
        return not (self.folder or self.kind or self.words or self.since or self.latest)


def _singular(word: str) -> str:
    for ending, instead in (("genes", "gen"), ("ones", "on"), ("es", ""), ("s", "")):
        single = word.removesuffix(ending) + instead
        if word.endswith(ending) and single in KINDS:
            return single
    return word


def _period(found: re.Match[str], now: datetime) -> tuple[float, float]:
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week = day - timedelta(days=day.weekday())
    month = day.replace(day=1)
    year = month.replace(month=1)
    before = (month - timedelta(days=1)).replace(day=1)
    # En el orden de los grupos de _PERIOD; sin final, hasta ahora mismo.
    since, until = (
        (day, None),
        (day - timedelta(days=1), day),
        (week, None),
        (week - timedelta(days=7), week),
        (month, None),
        (before, month),
        (year, None),
        (year.replace(year=year.year - 1), year),
    )[(found.lastindex or 1) - 1]
    return since.timestamp(), until.timestamp() if until else float("inf")


def understand(text: str, now: datetime | None = None) -> Wanted:
    """Qué archivos pide la persona. No mira el disco, salvo para saber qué carpetas hay."""
    words = split(text)
    if words is None:
        raise ArgumentError("es demasiado largo para saber qué archivos son")
    left, place = words.text, None
    since, until = 0.0, float("inf")
    if found := _PERIOD.search(left):
        since, until = _period(found, now or datetime.now())
        left = left[: found.start()] + left[found.end() :]
    at = 0
    while place is None and (found := _INSIDE.search(left, at)):
        place = _named_folder(found[3].strip(), bool(found[2]))
        if place is not None:
            left = left[: found.start()]
        at = found.start() + 1
    said = left.split()
    if place is None and DOWNLOADED & set(said):
        place = user_folders().get("descargas")
    kind, named, plural = ANY, bool(LATEST & set(said)), False
    names: list[str] = []
    for word in said:
        single = _singular(word)
        # «Los documentos PDF»: lo segundo dice mejor de qué tipo. Pero en «la foto del documento»,
        # «documento» es parte del nombre.
        better = single in KINDS and not names and (not kind or KINDS[single] < kind)
        if better:
            kind, named, plural = KINDS[single], True, plural or single != word
        elif word not in FILLER:
            names.append(word)
            plural = plural or (word == said[0] and len(word) > 3 and word.endswith("s"))
    first, latest = said[0] if said else "", bool(LATEST & set(said))
    many = (
        bool(MANY & {first, *said[1:2]} or LATEST_ONES & set(said))
        or (plural and first not in ONE)
        or not (kind or names or latest)  # «todo», «lo de Descargas»
    )
    return Wanted(
        folder=place,
        kind=kind,
        words=tuple(names),
        since=since,
        until=until,
        latest=latest,
        many=many,
        named=named,
    )


def _named_folder(called: str, sure: bool) -> Path | None:
    """La carpeta con ese nombre, si la hay a mano. Con `sure` («la carpeta Facturas») se busca en
    todas partes, y si no está se dice."""
    if sure:
        return folder(called)
    return _child(home(), called) or user_folders().get(called)


def _has(word: str, text: str) -> bool:
    """Si la palabra está en el nombre: «facturas» encuentra «factura-luz.pdf»."""
    if len(word) < 3 or word.isdigit():
        return word in text.split() or (len(word) >= 3 and word in text)
    root = re.sub(r"(?:(?<=[^aeiou])es|s)$", "", word) if len(word) > 4 else word
    return root in text


def _dated(word: str, entry: Entry) -> bool:
    """«De marzo», «de 2024»: vale la fecha del archivo, aunque el nombre no lo diga."""
    day = datetime.fromtimestamp(entry.changed)
    return _MONTH_NUMBER.get(word) == day.month or word == str(day.year)


def _level(wanted: Wanted, entry: Entry, top: Path) -> int | None:
    """Cuánto encaja: 0 por su nombre, 1 por el de su carpeta; None si no es."""
    if not wanted.since <= entry.changed < wanted.until:
        return None
    if wanted.kind:
        kind = "/" if entry.is_dir else entry.path.suffix.lower()
        if kind not in wanted.kind:
            return None
    elif entry.is_dir and not wanted.words:
        return None
    name = plain(entry.path.name)
    if all(_has(word, name) or _dated(word, entry) for word in wanted.words):
        return 0
    where = plain(entry.path.relative_to(top).as_posix())
    if not entry.is_dir and all(_has(w, where) or _dated(w, entry) for w in wanted.words):
        return 1
    return None


def exact_path(text: str) -> list[Path] | None:
    """Los archivos de unas rutas («~/Descargas/a.pdf», una por línea), si es que son rutas."""
    lines = text.strip().split("\n")
    if _below_home(lines[0]) == lines[0]:
        return None
    paths = []
    for line in lines:
        path = home() / _below_home(line)
        if not _allowed(path.parent) or path.name.startswith(".") or path.is_symlink():
            raise ArgumentError("ese archivo no se puede tocar")
        if not path.exists():
            raise ArgumentError(f"ya no está el archivo {label(path)}")
        paths.append(path)
    return paths


def pinned(paths: Sequence[Path]) -> str:
    """Esos archivos y ningún otro, para `exact_path`: lo que se enseña es lo que se hace."""
    return "\n".join(f"~/{path.relative_to(home()).as_posix()}" for path in paths)


def matches(wanted: Wanted) -> list[Entry]:
    """Los archivos que encajan: primero los que lo llevan en el nombre y, de esos, los últimos."""
    top = wanted.folder or home()
    found = [
        (level, -entry.changed, entry.path.as_posix(), entry)
        for entry in _walk(top)
        if (level := _level(wanted, entry, top)) is not None
    ]
    found.sort(key=lambda item: item[:3])
    if wanted.latest:
        files = [item for item in found if item[0] == found[0][0]]
        found = sorted(files, key=lambda item: item[1])[:1]
    return [entry for *_, entry in found]


def find(text: str) -> list[Entry]:
    if (paths := exact_path(text)) is not None:
        return [next(e for e in _inside(p.parent) if e.path == p) for p in paths]
    return matches(understand(text))


def pick(text: str, one: bool = False) -> list[Path]:
    """Los archivos que hay que cambiar. Con dudas no se elige por la persona: se le pregunta."""
    protected = {*user_folders().values(), home()}  # Descargas, Documentos… se quedan donde están

    def fixed(path: Path) -> bool:
        return any(p.is_relative_to(path) for p in protected)

    if (paths := exact_path(text)) is not None:
        if any(map(fixed, paths)):
            raise ArgumentError("esa carpeta es de las que usa el sistema y no se cambia")
        return paths
    wanted = understand(text)
    if wanted.empty:
        raise ArgumentError("no se sabe qué archivos son", "Pregúntale cuáles")
    top = wanted.folder or home()
    found = [entry for entry in matches(wanted) if not fixed(entry.path)]
    # Lo que hay suelto en la carpeta que ha dicho; si no hay nada, lo de dentro de sus carpetas.
    if wanted.folder and (loose := [entry for entry in found if entry.path.parent == top]):
        found = loose
    if wanted.words:  # los que lo llevan en el nombre, si los hay
        best = [entry for entry in found if _level(wanted, entry, top) == 0]
        found = best or found
        called = " ".join(wanted.words)
        if not wanted.many and (
            same := [
                e for e in found if plain(e.path.stem) == called or plain(e.path.name) == called
            ]
        ):
            found = same
    if not found:
        raise ArgumentError(f"no hay ningún archivo así: «{text}»", "Dile que no lo encuentras")
    if len(found) > 1 and (one or not wanted.many):
        some = ", ".join(label(entry.path) for entry in found[:5])
        more = f" y {len(found) - 5} más" if len(found) > 5 else ""
        raise ArgumentError(f"hay {len(found)} archivos así: {some}{more}", "Pregúntale cuál")
    if len(found) > MAX_MOVE:
        raise ArgumentError(
            f"son {len(found)} archivos, y de una vez no se mueven más de {MAX_MOVE}"
        )
    inside = {entry.path for entry in found if entry.is_dir}  # una carpeta se mueve con lo suyo
    return [e.path for e in found if not any(parent in inside for parent in e.path.parents)]


def by_type(top: Path) -> dict[Path, str]:
    """Los archivos sueltos de una carpeta y la subcarpeta que le toca a cada uno."""
    found = {}
    for entry in _inside(top):
        suffix = entry.path.suffix.lower()
        group = next((name for name, suffixes in GROUPS if suffix in suffixes), None)
        if group and not entry.is_dir:
            found[entry.path] = group
    return found


def described(entry: Entry) -> str:
    """«Factura luz.pdf, en ~/Documentos/Casa (230 KB, 12/03/2026)»."""
    day = datetime.fromtimestamp(entry.changed).strftime("%d/%m/%Y")
    size = "" if entry.is_dir else f"{_size(entry.size)}, "
    kind = "carpeta " if entry.is_dir else ""
    name, where = label(entry.path).rsplit("/", 1)[-1], label(entry.path.parent)
    return f"{kind}{name}, en {where} ({size}{day})"


def _size(size: int) -> str:
    return f"{max(1, round(size / 1024))} KB" if size < 1024**2 else size_text(size / 1024**2)


# --- Cambiar de sitio -------------------------------------------------------------------------


def checked_name(name: str) -> str:
    """Un nombre que se le puede poner a un archivo o una carpeta."""
    name = name.strip().strip('«»"').strip()
    if not name or name.startswith(".") or "/" in name or not name.isprintable():
        raise ArgumentError(f"«{name}» no vale como nombre", "Pregúntale qué nombre quiere")
    if len(name.encode()) > MAX_NAME:
        raise ArgumentError("ese nombre es demasiado largo")
    return name


def free_name(target: Path, taken: set[Path]) -> Path:
    """Ese sitio, o «foto (2).jpg» si ya hay otro archivo ahí."""
    candidate, number = target, 1
    while candidate in taken or os.path.lexists(candidate):
        number += 1
        candidate = target.with_name(f"{target.stem} ({number}){target.suffix}")
    return candidate


def moves(paths: Sequence[Path], where: Mapping[Path, Path] | Path) -> list[tuple[Path, Path]]:
    """De dónde a dónde va cada uno. `where` es la carpeta de todos, o la de cada uno."""
    planned: list[tuple[Path, Path]] = []
    taken: set[Path] = set()
    for path in paths:
        into = where if isinstance(where, Path) else where[path]
        if path.parent == into:
            continue
        if into.is_relative_to(path):
            raise ArgumentError("una carpeta no se puede mover dentro de sí misma")
        target = free_name(into / path.name, taken)
        taken.add(target)
        planned.append((path, target))
    return planned


def undo_data(planned: Sequence[tuple[Path, Path]]) -> dict[str, object]:
    """Lo que hace falta para deshacerlo, sabido antes de tocar nada."""
    created: list[str] = []
    for _, target in planned:
        parent = target.parent
        while not parent.exists() and str(parent) not in created:
            created.append(str(parent))
            parent = parent.parent
    pairs = [{"antes": str(source), "ahora": str(target)} for source, target in planned]
    return {"movidos": pairs, "carpetas_nuevas": created}


def _rename(source: Path, target: Path) -> None:
    """Cambia de sitio o de nombre sin pisar nunca lo que haya.

    `os.rename` cambiaría un archivo por otro sin avisar. Un enlace duro falla si el sitio está
    ocupado, aunque lo ocupen en ese instante, y si algo se corta a la mitad el archivo queda en los
    dos sitios, no en ninguno.
    """
    if source.is_symlink() or source.is_dir() or not _linked(source, target):
        if os.path.lexists(target):
            raise FileExistsError(errno.EEXIST, "ya hay otro con ese nombre", str(target))
        os.rename(source, target)  # una carpeta, o un disco sin enlaces duros (un USB)
        return
    os.unlink(source)


def _linked(source: Path, target: Path) -> bool:
    try:
        os.link(source, target)
    except FileExistsError:
        raise
    except OSError as exc:
        if exc.errno == errno.EXDEV:
            raise ValueError(f"{label(source)} está en otro disco: no se puede mover así") from exc
        return False
    return True


def move(data: Mapping[str, object]) -> list[Path]:
    """Hace lo que dice `undo_data`. Devuelve dónde ha quedado cada uno."""
    done = []
    for source, target in _pairs(data):
        target.parent.mkdir(parents=True, exist_ok=True)
        _rename(source, target)
        done.append(target)
    return done


def _pairs(data: Mapping[str, object]) -> list[tuple[Path, Path]]:
    """Los cambios anotados. Vienen del historial: se comprueban otra vez antes de tocar nada."""
    raw = data.get("movidos")
    if not isinstance(raw, list):
        raise ValueError("no se entiende qué archivos eran")
    pairs = [(Path(str(item["antes"])), Path(str(item["ahora"]))) for item in raw]
    for path in (path for pair in pairs for path in pair):
        if path.name.startswith(".") or not _allowed(path.parent):
            raise ValueError("uno de los archivos no se puede tocar")
    return pairs


def undo(data: Mapping[str, object]) -> None:
    """Devuelve cada archivo a su sitio y quita las carpetas que se crearon, si están vacías."""
    pairs, lost = _pairs(data), []
    for source, target in reversed(pairs):
        if not os.path.lexists(target) and os.path.lexists(source):
            continue  # no se llegó a mover
        try:
            source.parent.mkdir(parents=True, exist_ok=True)
            _rename(target, source)
        except OSError:
            lost.append(target)
    created = data.get("carpetas_nuevas")
    for name in created if isinstance(created, list) else []:
        path = Path(str(name))
        if _allowed(path) and path != home():
            try:
                path.rmdir()  # solo si está vacía
            except OSError:
                continue
    if lost:
        raise ValueError(
            f"han vuelto a su sitio {len(pairs) - len(lost)} de {len(pairs)}. Estos ya no están "
            f"donde se dejaron, o hay otro con su nombre: {listed(lost)}"
        )
