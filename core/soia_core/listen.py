"""Voz de entrada (`f6-voz-entrada`, decisión 47): la persona le habla al asistente.

Por niveles, como el modelo del chat y la voz (`/usr/share/soia/escucha.toml`):

- **basico**: Cohere Transcribe 2 Nano (450M). Va en CPU en cualquier equipo.
- **alto**: Cohere Transcribe 2 (2B). Solo con GPU dedicada y VRAM de sobra después del
  modelo del chat y de la voz.

El reconocimiento lo hace `llama-server` en su propio servicio sin red
(`soia-ia-escucha.service`), al que se llega por el socket Unix `/run/soia-ia/escucha.sock`
(nunca TCP; principio 2). Ese servicio no tiene micrófono. Aquí, en el programa de la persona:

1. se graba el micrófono con PipeWire (`pw-record`, argumentos fijos, sin shell) **solo cuando
   la persona lo pide**, y la grabación se para sola cuando deja de hablar (o a los 30 s);
2. la grabación, en memoria (WAV de 16 kHz, mono), va a `/v1/audio/transcriptions`;
3. se devuelve el texto. Ni el audio ni el texto se guardan en disco.

El texto reconocido es un dato más para el agente, nunca una orden que se ejecute (principio 3).
"""

from __future__ import annotations

import argparse
import array
import io
import json
import math
import os
import secrets
import subprocess
import sys
import tomllib
import wave
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .hardware import Hardware, detect
from .voice import (
    MIB,
    UnixHTTPConnection,
    VoiceError,
    VoiceFile,
    catalog_file,
    pick_tier,
    tier_files,
)

DEFAULT_CATALOG = Path("/usr/share/soia/escucha.toml")
DEFAULT_SOCKET = Path("/run/soia-ia/escucha.sock")
LISTEN_DIR = Path("/var/lib/soia/escucha")  # <id>/modelo.gguf, <id>/mmproj.gguf y «actual»
LANGUAGE = "es"
SAMPLE_RATE = 16000  # lo que usa el modelo; llama-server remuestrea cualquier otro WAV
MAX_SECONDS = 30  # una petición; más largo es un dictado, no una orden
MAX_FILE_BYTES = 25 * MIB  # --archivo: unos 13 minutos de WAV de 16 kHz
FRAME_MS = 20
FRAME_BYTES = SAMPLE_RATE * FRAME_MS // 1000 * 2  # s16 mono
RECORDER = ("pw-record", "--raw", "--rate", str(SAMPLE_RATE), "--channels", "1", "--format", "s16")


class ListenError(VoiceError):
    """La escucha no está instalada, el servicio no responde o no se puede grabar."""


@dataclass(frozen=True)
class ListenTier:
    id: str
    name: str
    memory_mib: int
    source: str
    revision: str
    license: str
    attribution: str
    model: VoiceFile
    mmproj: VoiceFile
    gpu_only: bool = False

    @property
    def size_mib(self) -> int:
        return (self.model.size + self.mmproj.size) // MIB


@dataclass(frozen=True)
class ListenSelection:
    tier: ListenTier | None
    on_gpu: bool
    reason: str

    def to_dict(self) -> dict[str, object]:
        return {
            "nivel": self.tier.id if self.tier else None,
            "modelo": self.tier.name if self.tier else None,
            "en_gpu": self.on_gpu,
            "motivo": self.reason,
            **tier_files(self.tier),
        }


def load_listen_tiers(path: Path = DEFAULT_CATALOG) -> list[ListenTier]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ListenError(f"{path}: no se puede leer ({exc}).") from exc
    tiers = []
    for raw in data.get("nivel", []):
        try:
            tier_id = str(raw["id"])
            tier = ListenTier(
                id=tier_id,
                name=str(raw["nombre"]),
                memory_mib=int(raw["memoria_mib"]),
                source=str(raw["origen"]),
                revision=str(raw["revision"]),
                license=str(raw["licencia"]),
                attribution=str(raw["atribucion"]),
                model=catalog_file(raw.get("modelo"), f"{tier_id}.modelo"),
                mmproj=catalog_file(raw.get("mmproj"), f"{tier_id}.mmproj"),
                gpu_only=raw.get("solo_gpu", False) is True,
            )
        except (KeyError, TypeError, ValueError, VoiceError) as exc:
            raise ListenError(f"{path}: nivel de escucha mal formado ({exc}).") from exc
        if not tier.id.isidentifier():
            raise ListenError(f"{path}: id no válido «{tier.id}».")
        tiers.append(tier)
    if not tiers:
        raise ListenError(f"{path}: no define ningún nivel de escucha.")
    if len({t.id for t in tiers}) != len(tiers):
        raise ListenError(f"{path}: hay niveles de escucha repetidos.")
    return sorted(tiers, key=lambda t: t.memory_mib)


def select_listen(
    hw: Hardware,
    tiers: list[ListenTier],
    reserved_vram_mib: int = 0,
    downloaded: frozenset[str] = frozenset(),
) -> ListenSelection:
    """El mejor modelo que cabe. `reserved_vram_mib`: VRAM del chat y de la voz en la GPU."""
    tier, reason = pick_tier(
        hw, tiers, reserved_vram_mib, downloaded, "escucha", "el modelo del chat y la voz"
    )
    return ListenSelection(tier, tier is not None and tier.gpu_only, reason)


def choose(
    hw: Hardware,
    catalog: Path = DEFAULT_CATALOG,
    chat_catalog: Path | None = None,
    voice_catalog: Path | None = None,
    listen_dir: Path = LISTEN_DIR,
) -> ListenSelection:
    """El modelo de escucha para este equipo. En la VRAM tienen prioridad el chat y la voz."""
    from .models import DEFAULT_CATALOG as CHAT_CATALOG
    from .models import ModelCatalogError, load_tiers, select
    from .voice import DEFAULT_CATALOG as VOICE_CATALOG
    from .voice import choose as choose_voice

    tiers = load_listen_tiers(catalog)
    reserved = 0
    try:
        chat = select(hw, load_tiers(chat_catalog or CHAT_CATALOG))
        if chat.on_gpu and chat.tier is not None:
            reserved += chat.tier.needed_mib
    except ModelCatalogError:
        pass  # sin catálogo del chat, no reserva nada
    try:
        voice = choose_voice(hw, voice_catalog or VOICE_CATALOG, chat_catalog)
        if voice.on_gpu and voice.tier is not None:
            reserved += voice.tier.memory_mib
    except VoiceError:
        pass  # sin catálogo de la voz, tampoco
    downloaded = frozenset(t.id for t in tiers if (listen_dir / t.id / "modelo.gguf").is_file())
    return select_listen(hw, tiers, reserved, downloaded)


def active_tier(tiers: list[ListenTier], listen_dir: Path = LISTEN_DIR) -> ListenTier:
    """El nivel instalado: /var/lib/soia/escucha/actual apunta a su carpeta."""
    try:
        target = os.readlink(listen_dir / "actual")
    except OSError as exc:
        raise ListenError("La escucha todavía no está instalada en este equipo.") from exc
    name = Path(target).name
    for tier in tiers:
        if tier.id == name:
            return tier
    raise ListenError(f"El modelo de escucha instalado («{name}») no está en el catálogo.")


# --- Grabar: cuándo empieza y cuándo termina de hablar la persona ---


class Heard(Enum):
    WAITING = "esperando"  # aún no habla
    SPEAKING = "hablando"
    DONE = "fin"  # habló y se calló
    NOTHING = "nada"  # no dijo nada a tiempo


def frame_level(frame: bytes) -> float:
    """Volumen (RMS) de un trozo de PCM de 16 bits."""
    samples = array.array("h")
    samples.frombytes(frame[: len(frame) - len(frame) % 2])
    if sys.byteorder == "big":
        samples.byteswap()  # el PCM de PipeWire y de los WAV es little-endian
    if not samples:
        return 0.0
    return math.sqrt(sum(s * s for s in samples) / len(samples))


class SpeechDetector:
    """Detecta el final de lo que dice la persona por el volumen, trozo a trozo (20 ms).

    Los primeros 300 ms dan el ruido de fondo; hablar es superar 3 veces ese ruido (y un mínimo)
    durante 60 ms seguidos. Termina tras 0,9 s de silencio después de hablar, o si en 8 s no
    ha dicho nada. Sencillo a propósito: la persona ha pulsado para hablar, no se escucha nunca
    sin que lo pida.
    """

    CALIBRATION_FRAMES = 15  # 300 ms
    START_FRAMES = 3  # 60 ms seguidos de voz
    END_FRAMES = 45  # 0,9 s de silencio
    NOTHING_FRAMES = 400  # 8 s sin hablar
    MIN_LEVEL = 200.0  # RMS mínimo para contar como voz (de 32767)
    NOISE_FACTOR = 3.0
    PRE_ROLL_FRAMES = 15  # se guardan 300 ms de antes de empezar a hablar

    def __init__(self) -> None:
        self.frames = 0
        self._noise: list[float] = []
        self.threshold = self.MIN_LEVEL
        self._loud = 0
        self._quiet = 0
        self.start: int | None = None  # trozo en que empezó a hablar

    def feed(self, frame: bytes) -> Heard:
        level = frame_level(frame)
        self.frames += 1
        if len(self._noise) < self.CALIBRATION_FRAMES and self.start is None:
            self._noise.append(level)
            noise = sorted(self._noise)[len(self._noise) // 2]
            self.threshold = max(self.MIN_LEVEL, noise * self.NOISE_FACTOR)
        loud = level >= self.threshold
        if self.start is None:
            self._loud = self._loud + 1 if loud else 0
            if self._loud >= self.START_FRAMES:
                self.start = self.frames - self.START_FRAMES
                return Heard.SPEAKING
            return Heard.NOTHING if self.frames >= self.NOTHING_FRAMES else Heard.WAITING
        self._quiet = 0 if loud else self._quiet + 1
        return Heard.DONE if self._quiet >= self.END_FRAMES else Heard.SPEAKING

    def trim(self, frames: list[bytes]) -> bytes:
        """Lo que hay que transcribir: desde un poco antes de empezar a hablar."""
        first = max(0, (self.start or 0) - self.PRE_ROLL_FRAMES)
        return b"".join(frames[first:])


def capture(
    chunks: Iterable[bytes],
    max_seconds: float = MAX_SECONDS,
    on_event: Callable[[Heard], None] | None = None,
) -> bytes:
    """Lee PCM (16 kHz, s16, mono) hasta que la persona termina de hablar. Vacío si no habló."""
    detector = SpeechDetector()
    frames: list[bytes] = []
    pending = b""
    max_frames = int(max_seconds * 1000 / FRAME_MS)
    state = Heard.WAITING
    for chunk in chunks:
        pending += chunk
        while len(pending) >= FRAME_BYTES:
            frame, pending = pending[:FRAME_BYTES], pending[FRAME_BYTES:]
            frames.append(frame)
            new = detector.feed(frame)
            if new is not state and on_event is not None:
                on_event(new)
            state = new
            if state is Heard.NOTHING:
                return b""
            if state is Heard.DONE or len(frames) >= max_frames:
                return detector.trim(frames) if detector.start is not None else b""
    return detector.trim(frames) if detector.start is not None else b""


def _read_chunks(stream: io.BufferedIOBase | object) -> Iterable[bytes]:
    read = getattr(stream, "read1", None) or getattr(stream, "read")  # noqa: B009
    while chunk := read(FRAME_BYTES * 5):
        yield chunk


def record(
    source: str | None = None,
    max_seconds: float = MAX_SECONDS,
    on_event: Callable[[Heard], None] | None = None,
) -> bytes:
    """Graba del micrófono (o de `source`, un nodo de PipeWire) hasta que la persona se calla.

    Solo se llama cuando la persona lo pide. El audio se queda en memoria.
    """
    argv = list(RECORDER)
    if source:
        argv.append(f"--target={source}")  # un solo argumento: no se puede colar otra opción
    argv.append("-")
    try:
        recorder = subprocess.Popen(argv, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    except OSError as exc:
        raise ListenError(f"No se puede grabar el micrófono ({exc}).") from exc
    if recorder.stdout is None:  # no pasa: stdout=PIPE
        raise ListenError("No se puede grabar el micrófono.")
    try:
        return capture(_read_chunks(recorder.stdout), max_seconds, on_event)
    finally:
        recorder.terminate()
        try:
            recorder.wait(timeout=2)
        except subprocess.TimeoutExpired:
            recorder.kill()
            recorder.wait()


def wav_bytes(pcm: bytes, rate: int = SAMPLE_RATE) -> bytes:
    """El PCM grabado como WAV, en memoria."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(pcm)
    return buffer.getvalue()


# --- Transcribir ---


def multipart(fields: dict[str, str], audio: bytes, boundary: str) -> bytes:
    """Cuerpo multipart/form-data de `/v1/audio/transcriptions` (como la API de OpenAI)."""
    parts = []
    for name, value in fields.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
        )
    head = "".join(parts) + (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; filename="voz.wav"\r\n'
        "Content-Type: audio/wav\r\n\r\n"
    )
    return head.encode("utf-8") + audio + f"\r\n--{boundary}--\r\n".encode("ascii")


class ListenClient:
    """Pide el texto de una grabación al servicio de escucha por su socket Unix."""

    def __init__(self, socket_path: Path = DEFAULT_SOCKET, timeout: float = 300.0) -> None:
        # Tiempo generoso: la primera petición arranca el servicio y carga el modelo.
        self.socket_path = socket_path
        self.timeout = timeout

    def transcribe(self, audio: bytes, language: str = LANGUAGE) -> str:
        """Texto de un audio (WAV, u otro formato que entienda llama-server)."""
        boundary = "soia-" + secrets.token_hex(12)
        fields = {"language": language, "response_format": "json", "temperature": "0"}
        body = multipart(fields, audio, boundary)
        conn = UnixHTTPConnection(self.socket_path, self.timeout)
        try:
            conn.request(
                "POST",
                "/v1/audio/transcriptions",
                body,
                {"Content-Type": f"multipart/form-data; boundary={boundary}"},
            )
            resp = conn.getresponse()
            raw = resp.read()
        except FileNotFoundError as exc:
            raise ListenError(
                "El servicio de escucha no está disponible (sin modelo instalado o la IA apagada)."
            ) from exc
        except OSError as exc:
            raise ListenError(f"No se puede hablar con el servicio de escucha ({exc}).") from exc
        except Exception as exc:  # http.client.HTTPException y parecidos
            raise ListenError(f"Respuesta no válida del servicio de escucha ({exc}).") from exc
        finally:
            conn.close()
        if resp.status != 200:
            detail = raw[:300].decode("utf-8", "replace")
            raise ListenError(f"El servicio de escucha respondió {resp.status}: {detail}")
        try:
            text = json.loads(raw)["text"]
        except (ValueError, KeyError, TypeError) as exc:
            raise ListenError("Respuesta no válida del servicio de escucha.") from exc
        if not isinstance(text, str):
            raise ListenError("Respuesta no válida del servicio de escucha.")
        return " ".join(text.split())


def read_audio_file(path: Path) -> bytes:
    """Un archivo de audio para transcribir (pruebas, notas de voz)."""
    try:
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            raise ListenError(f"{path}: demasiado grande ({size // MIB} MiB).")
        return path.read_bytes()
    except OSError as exc:
        raise ListenError(f"No se puede leer {path} ({exc}).") from exc


def listen_command(args: argparse.Namespace) -> int:
    """`python -m soia_core escucha` y `python -m soia_core escuchar` (ver __main__)."""
    catalog = args.catalogo or DEFAULT_CATALOG
    try:
        if args.command == "escucha":
            selection = choose(detect(), catalog)
            print(json.dumps(selection.to_dict(), ensure_ascii=False, indent=2))
            return 0
        active_tier(load_listen_tiers(catalog))  # antes de grabar: ¿hay con qué escuchar?
        client = ListenClient(args.socket or DEFAULT_SOCKET)
        if args.archivo is not None:
            audio = read_audio_file(args.archivo)
        else:

            def say(event: Heard) -> None:
                if event is Heard.SPEAKING:
                    print("Te escucho…", file=sys.stderr, flush=True)

            print("Habla cuando quieras (me paro al callarte).", file=sys.stderr, flush=True)
            pcm = record(args.fuente, args.segundos, say)
            if not pcm:
                print("No he oído nada.", file=sys.stderr)
                return 2
            audio = wav_bytes(pcm)
        text = client.transcribe(audio)
        if not text:
            print("No he entendido nada.", file=sys.stderr)
            return 2
        print(text)
        return 0
    except ListenError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
