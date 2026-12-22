"""Búsqueda semántica local de documentos (f6-busqueda-semantica).

Busca documentos por lo que dicen, no por su nombre: «¿cuándo toca vacunar al perro?».

- **Nada se indexa por defecto.** Solo las carpetas que la persona añade (con su permiso,
  herramienta `add_search_folder`) y se quitan igual (`remove_search_folder`), borrando sus
  trozos y vectores.
- **El índice es de la persona** y está en su carpeta: `~/.local/share/soia/busqueda/`
  (SQLite, carpeta 0700 y archivo 0600). Se ve qué carpetas y archivos tiene y se borra
  entero (`python3 -m soia_core busqueda borrar`).
- **Los archivos los lee el agente**, que es de la persona. El motor de búsqueda
  (`soia-ia-busqueda`, `llama-server --embeddings` sin red y con `ProtectHome=yes`) solo
  recibe texto por un socket Unix y devuelve vectores.
- Se leen `.txt`, `.md`, `.odt` y `.docx` con la biblioteca estándar, y `.pdf` si el sistema
  tiene `pdftotext`. Nunca se siguen enlaces fuera de la carpeta ni se entra en lo oculto.
- Modelo: nomic-embed-text-v2-moe, que pide los prefijos `search_query: ` y
  `search_document: ` (medido en la issue #35).
"""

from __future__ import annotations

import array
import math
import os
import re
import sqlite3
import stat
import subprocess
import threading
import time
import unicodedata
import zipfile
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from xml.etree import ElementTree

from .llm import LlmError
from .search_model import installed

QUERY_PREFIX = "search_query: "
DOCUMENT_PREFIX = "search_document: "
EXTENSIONS = frozenset({".txt", ".md", ".odt", ".docx", ".pdf"})
PDFTOTEXT = "/usr/bin/pdftotext"

MAX_FOLDERS = 20
MAX_FILES = 20_000  # por recorrido de todas las carpetas
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_XML_BYTES = 50 * 1024 * 1024  # lo que puede ocupar descomprimido el texto de un .odt/.docx
MAX_CHARS = 300_000  # de cada documento (unas 50 000 palabras)
CHUNK_WORDS = 200  # nomic lee 512 tokens (--ubatch-size 512): 200 palabras caben con holgura
MAX_CHUNKS = 50_000
BATCH = 16
SNIPPET_CHARS = 300
READ_TIMEOUT = 30


class SearchError(Exception):
    """El índice no se puede leer o la carpeta no es válida (mensaje en español)."""


class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


@dataclass(frozen=True)
class Hit:
    path: str
    snippet: str
    score: float


def default_dir() -> Path:
    data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(data) / "soia" / "busqueda"


def home() -> Path:
    return Path(os.environ.get("HOME") or Path.home())


# --- Carpetas --------------------------------------------------------------------------------


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def resolve_folder(requested: str, base: Path | None = None) -> Path:
    """La carpeta pedida («Documentos», «~/Trabajo/Facturas»…), comprobada.

    Tiene que estar dentro de la carpeta personal, existir y no ser ella entera ni nada
    oculto (`.ssh`, `.config`…). Los nombres de primer nivel se reconocen sin mayúsculas ni
    tildes («imagenes» → «Imágenes»).
    """
    base = (base or home()).resolve()
    text = requested.strip()
    if text.startswith("/"):
        # Una ruta completa de la carpeta personal («/home/ana/Documentos»): la del botón
        # «Añadir carpeta…» o la que escribe el modelo.
        absolute = Path(text).resolve()
        if absolute.is_relative_to(base):
            text = "" if absolute == base else absolute.relative_to(base).as_posix()
    if text.startswith("~"):
        text = text[1:]
    text = text.strip().strip("/")
    if not text:
        raise SearchError(
            "di qué carpeta, por ejemplo «Documentos»: la carpeta personal entera no."
        )
    parts = [p for p in text.split("/") if p]
    first = parts[0]
    if not (base / first).exists():
        matches = [
            child.name
            for child in base.iterdir()
            if child.is_dir() and _plain(child.name) == _plain(first)
        ]
        if len(matches) == 1:
            parts[0] = matches[0]
    candidate = base.joinpath(*parts)
    if any(p.startswith(".") and p not in (".", "..") for p in parts):
        raise SearchError("las carpetas ocultas (las que empiezan por «.») no se indexan.")
    target = candidate.resolve()
    if target == base or base not in target.parents:
        raise SearchError("solo se pueden añadir carpetas dentro de la carpeta personal.")
    if any(p.startswith(".") for p in target.relative_to(base).parts):
        # También si se llega por un enlace («Apuntes» → «.ssh»).
        raise SearchError("las carpetas ocultas (las que empiezan por «.») no se indexan.")
    if not target.is_dir():
        raise SearchError(f"la carpeta «{requested}» no existe.")
    return target


def shown(path: str, base: Path | None = None) -> str:
    """La ruta como la ve la persona: «~/Documentos/factura.pdf»."""
    base = (base or home()).resolve()
    try:
        return "~/" + Path(path).relative_to(base).as_posix()
    except ValueError:
        return path


# --- Leer documentos -------------------------------------------------------------------------


def _xml_text(archive: zipfile.ZipFile, member: str, paragraph: str) -> str:
    info = archive.getinfo(member)
    if info.file_size > MAX_XML_BYTES:
        raise SearchError("el documento es demasiado grande.")
    root = ElementTree.fromstring(archive.read(member))
    paragraphs = [
        "".join(element.itertext()) for element in root.iter() if element.tag == paragraph
    ]
    return "\n".join(p for p in paragraphs if p.strip())


def read_document(path: Path) -> str:
    """El texto de un documento, o "" si no se puede leer (no es un error del índice)."""
    suffix = path.suffix.lower()
    try:
        if suffix in (".txt", ".md"):
            with path.open("rb") as handle:
                return handle.read(MAX_CHARS * 4).decode("utf-8", errors="replace")[:MAX_CHARS]
        if suffix == ".odt":
            with zipfile.ZipFile(path) as archive:
                text = _xml_text(
                    archive, "content.xml", "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}p"
                )
                return text[:MAX_CHARS]
        if suffix == ".docx":
            with zipfile.ZipFile(path) as archive:
                text = _xml_text(
                    archive,
                    "word/document.xml",
                    "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p",
                )
                return text[:MAX_CHARS]
        if suffix == ".pdf" and os.path.exists(PDFTOTEXT):
            done = subprocess.run(
                [PDFTOTEXT, "-q", "-enc", "UTF-8", str(path), "-"],
                check=True,
                capture_output=True,
                timeout=READ_TIMEOUT,
            )
            return done.stdout.decode("utf-8", errors="replace")[:MAX_CHARS]
    except (OSError, zipfile.BadZipFile, KeyError, ElementTree.ParseError, SearchError):
        return ""
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return ""
    return ""


def chunks(text: str, words: int = CHUNK_WORDS) -> list[str]:
    """Trozos de unas `words` palabras, respetando los párrafos cuando se puede."""
    out: list[str] = []
    current: list[str] = []
    for paragraph in re.split(r"\n\s*\n|\n", text):
        tokens = paragraph.split()
        while tokens:
            room = words - len(current)
            current.extend(tokens[:room])
            tokens = tokens[room:]
            if len(current) >= words:
                out.append(" ".join(current))
                current = []
        if len(current) >= words * 0.6:
            out.append(" ".join(current))
            current = []
    if current:
        out.append(" ".join(current))
    return out


def walk(folder: Path, limit: int = MAX_FILES) -> Iterator[tuple[str, float, int]]:
    """Los documentos de la carpeta: (ruta, mtime, tamaño). Sin ocultos ni enlaces."""
    count = 0
    for root, dirs, files in os.walk(folder, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(files):
            if name.startswith(".") or Path(name).suffix.lower() not in EXTENSIONS:
                continue
            path = os.path.join(root, name)
            try:
                info = os.lstat(path)
            except OSError:
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_FILE_BYTES:
                continue
            yield path, info.st_mtime, info.st_size
            count += 1
            if count >= limit:
                return


# --- Vectores --------------------------------------------------------------------------------


def _pack(vector: Sequence[float]) -> bytes:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return array.array("f", (x / norm for x in vector)).tobytes()


def _unpack(blob: bytes) -> array.array[float]:
    values = array.array("f")
    values.frombytes(blob)
    return values


# --- Índice ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Status:
    folders: list[str]
    files: int
    chunks: int
    pending: int


class Index:
    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or default_dir()
        self.path = self.directory / "indice.sqlite3"

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        """Una conexión que guarda al salir sin error y siempre se cierra."""
        db = self._connect()
        try:
            yield db
            db.commit()
        except sqlite3.Error as exc:
            raise SearchError(f"el índice de búsqueda ha fallado ({exc}).") from exc
        finally:
            db.close()

    def _connect(self) -> sqlite3.Connection:
        try:
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.chmod(self.directory, 0o700)
            if not self.path.exists():
                fd = os.open(self.path, os.O_WRONLY | os.O_CREAT, 0o600)
                os.close(fd)
            db = sqlite3.connect(self.path, timeout=30)
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS folders (path TEXT PRIMARY KEY, added REAL);
                CREATE TABLE IF NOT EXISTS files (
                    path TEXT PRIMARY KEY, folder TEXT, mtime REAL, size INTEGER);
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY, path TEXT, ord INTEGER, text TEXT, vector BLOB);
                CREATE INDEX IF NOT EXISTS chunks_path ON chunks (path);
                """
            )
            return db
        except (OSError, sqlite3.Error) as exc:
            raise SearchError(f"no se puede abrir el índice de búsqueda ({exc}).") from exc

    def folders(self) -> list[str]:
        if not self.path.exists():
            return []
        with self._db() as db:
            return [row[0] for row in db.execute("SELECT path FROM folders ORDER BY path")]

    def add_folder(self, folder: Path) -> bool:
        """Añade la carpeta. False si ya estaba (o dentro de una que ya está)."""
        path = str(folder)
        current = self.folders()
        if any(path == f or path.startswith(f + os.sep) for f in current):
            return False
        if len(current) >= MAX_FOLDERS:
            raise SearchError(f"ya hay {MAX_FOLDERS} carpetas en la búsqueda: quita alguna antes.")
        with self._db() as db:
            db.execute("INSERT INTO folders VALUES (?, ?)", (path, time.time()))
        return True

    def remove_folder(self, folder: str) -> bool:
        """Quita la carpeta y borra lo que se había leído de ella. False si no estaba."""
        with self._db() as db:
            found = db.execute("DELETE FROM folders WHERE path = ?", (folder,)).rowcount
            db.execute(
                "DELETE FROM chunks WHERE path IN (SELECT path FROM files WHERE folder = ?)",
                (folder,),
            )
            db.execute("DELETE FROM files WHERE folder = ?", (folder,))
        self._vacuum()
        return bool(found)

    def clear(self) -> None:
        """Borra el índice entero (carpetas, trozos y vectores)."""
        for suffix in ("", "-journal", "-wal", "-shm"):
            try:
                os.remove(f"{self.path}{suffix}")
            except FileNotFoundError:
                pass
            except OSError as exc:
                raise SearchError(f"no se puede borrar el índice ({exc}).") from exc

    def _vacuum(self) -> None:
        # Lo borrado no se queda en las páginas libres del archivo.
        try:
            db = sqlite3.connect(self.path, timeout=30)
            db.execute("VACUUM")
            db.close()
        except sqlite3.Error:
            pass

    def _changes(self) -> tuple[list[tuple[str, str, float, int]], list[str]]:
        """Lo que hay que leer (nuevo o cambiado) y lo que ya no existe."""
        with self._db() as db:
            folders = [row[0] for row in db.execute("SELECT path FROM folders")]
            known = {
                row[0]: (row[1], row[2])
                for row in db.execute("SELECT path, mtime, size FROM files")
            }
        seen: set[str] = set()
        todo: list[tuple[str, str, float, int]] = []
        for folder in folders:
            if len(seen) >= MAX_FILES or not os.path.isdir(folder):
                continue
            for path, mtime, size in walk(Path(folder), MAX_FILES - len(seen)):
                seen.add(path)
                if known.get(path) != (mtime, size):
                    todo.append((path, folder, mtime, size))
        gone = [path for path in known if path not in seen]
        return todo, gone

    def status(self) -> Status:
        if not self.path.exists():
            return Status([], 0, 0, 0)
        todo, _ = self._changes()
        with self._db() as db:
            files = db.execute("SELECT COUNT(*) FROM files").fetchone()[0]
            count = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        return Status(self.folders(), int(files), int(count), len(todo))

    def files(self) -> list[str]:
        if not self.path.exists():
            return []
        with self._db() as db:
            return [row[0] for row in db.execute("SELECT path FROM files ORDER BY path")]

    def refresh(
        self,
        embedder: Embedder,
        deadline: float | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> int:
        """Lee lo nuevo o cambiado y olvida lo borrado. Devuelve cuántos quedan por leer.

        Con `deadline` (de `clock`) para a tiempo: se sigue en la próxima vez.
        """
        todo, gone = self._changes()
        with self._db() as db:
            for path in gone:
                db.execute("DELETE FROM chunks WHERE path = ?", (path,))
                db.execute("DELETE FROM files WHERE path = ?", (path,))
            total = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        for done, (path, folder, mtime, size) in enumerate(todo):
            if deadline is not None and clock() >= deadline:
                return len(todo) - done
            pieces = chunks(read_document(Path(path)))
            pieces = pieces[: max(0, MAX_CHUNKS - int(total))]
            vectors: list[list[float]] = []
            for start in range(0, len(pieces), BATCH):
                batch = pieces[start : start + BATCH]
                vectors.extend(embedder.embed([DOCUMENT_PREFIX + p for p in batch]))
            with self._db() as db:
                # Mientras se leía, la persona puede haber quitado la carpeta: entonces no se
                # guarda nada de ella (BEGIN IMMEDIATE: nadie la quita entre mirar y escribir).
                db.execute("BEGIN IMMEDIATE")
                if not db.execute("SELECT 1 FROM folders WHERE path = ?", (folder,)).fetchone():
                    continue
                db.execute("DELETE FROM chunks WHERE path = ?", (path,))
                db.executemany(
                    "INSERT INTO chunks (path, ord, text, vector) VALUES (?, ?, ?, ?)",
                    [
                        (path, i, p, _pack(v))
                        for i, (p, v) in enumerate(zip(pieces, vectors, strict=True))
                    ],
                )
                db.execute(
                    "INSERT OR REPLACE INTO files VALUES (?, ?, ?, ?)", (path, folder, mtime, size)
                )
            total += len(pieces)
        return 0

    def search(self, embedder: Embedder, query: str, top: int = 5) -> list[Hit]:
        """Los documentos que mejor encajan, con el trozo que más se parece."""
        if not self.path.exists():
            return []
        wanted = array.array("f")
        wanted.frombytes(_pack(embedder.embed([QUERY_PREFIX + query])[0]))
        best: dict[str, tuple[float, str]] = {}
        with self._db() as db:
            for path, text, blob in db.execute("SELECT path, text, vector FROM chunks"):
                vector = _unpack(blob)
                if len(vector) != len(wanted):
                    continue  # de otro modelo: no se puede comparar
                score = math.fsum(a * b for a, b in zip(wanted, vector, strict=True))
                if path not in best or score > best[path][0]:
                    best[path] = (score, text)
        ranked = sorted(best.items(), key=lambda item: -item[1][0])[:top]
        return [Hit(path, text[:SNIPPET_CHARS], round(score, 3)) for path, (score, text) in ranked]


# --- En segundo plano ------------------------------------------------------------------------


class Indexer:
    """Lee en segundo plano lo nuevo o cambiado de las carpetas de la búsqueda.

    Lo arranca el daemon del agente. Sin carpetas no hace nada (ni carga el motor). Cada vez
    trabaja como mucho `budget` segundos y sigue en la próxima. Busca cambios cada `interval`
    segundos, pero cada `poll` mira si hay algo que no debe esperar tanto: una carpeta recién
    añadida, el modelo recién descargado o documentos que no dio tiempo a leer.
    """

    def __init__(
        self,
        index: Index,
        make_embedder: Callable[[], Embedder],
        interval: float = 600,
        budget: float = 300,
        poll: float = 10,
        ready: Callable[[], bool] = installed,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.index = index
        self.make_embedder = make_embedder
        self.interval = interval
        self.budget = budget
        self.poll = poll
        self.ready = ready
        self.clock = clock
        self._stop = threading.Event()
        self._next = clock() + interval
        # Carpetas y si había modelo la última vez. None al arrancar: con la sesión recién
        # abierta no se carga nada, se espera al primer `interval`.
        self._seen: tuple[list[str], bool] | None = None
        self._pending = False

    def run_once(self) -> int | None:
        """Cuántos documentos quedan por leer, o None si no se ha podido."""
        try:
            if not self.index.folders():
                return 0
            return self.index.refresh(self.make_embedder(), deadline=time.monotonic() + self.budget)
        except (SearchError, LlmError):
            return None  # sin motor o sin índice: se intenta la próxima vez

    def tick(self) -> bool:
        """Lee si toca (ver la clase). Devuelve si ha leído."""
        try:
            now = (self.index.folders(), self.ready())
        except SearchError:
            return False
        # Sin carpetas o sin modelo no hay nada que leer.
        if self._seen is None or not now[0] or not now[1]:
            self._seen = now
            return False
        if now == self._seen and not self._pending and self.clock() < self._next:
            return False
        self._seen = now
        self._pending = bool(self.run_once())
        self._next = self.clock() + self.interval
        return True

    def loop(self) -> None:
        while not self._stop.wait(self.poll):
            self.tick()

    def start(self) -> None:
        threading.Thread(target=self.loop, name="busqueda", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()


def command(
    action: str, directory: Path | None = None, folder: str | None = None
) -> dict[str, object]:
    """`python3 -m soia_core busqueda estado|borrar|anadir|quitar`: el índice de la persona.

    `anadir` y `quitar` son los botones de la página «Búsqueda» del Asistente: los pulsa la
    persona, así que no pasan por el modelo ni por el historial (como borrar una rutina).
    """
    index = Index(directory)
    if action in ("anadir", "quitar"):
        if not folder:
            raise SearchError("di qué carpeta.")
        if action == "anadir":
            target = resolve_folder(folder)
            return {"carpeta": shown(str(target)), "ya_estaba": not index.add_folder(target)}
        wanted = [f for f in index.folders() if folder in (f, shown(f))]
        if not wanted:
            raise SearchError(f"«{folder}» no está en la búsqueda.")
        index.remove_folder(wanted[0])
        return {"quitada": shown(wanted[0])}
    if action == "borrar":
        index.clear()
        return {"borrado": True}
    status = index.status()
    return {
        "carpetas": [shown(f) for f in status.folders],
        "documentos": [shown(f) for f in index.files()],
        "trozos": status.chunks,
        "pendientes": status.pending,
        "indice": str(index.path),
    }
