"""Voz de salida (`f6-voz-salida`, decisión 46): el asistente lee sus respuestas en voz alta.

Por niveles, como el modelo del chat (`/usr/share/soia/voz.toml`):

- **basico**: Pocket TTS en español, voz «lola». Va en CPU en cualquier equipo.
- **alto**: Qwen3-TTS 0.6B imitando la voz «Serena» (grabación de referencia de la imagen).
  Solo con GPU dedicada y VRAM de sobra después del modelo del chat.

La síntesis la hace `llama-server` en su propio servicio sin red (`soia-ia-voz.service`), al
que se llega por el socket Unix `/run/soia-ia/voz.sock` (nunca TCP; principio 2). Aquí solo:

1. se pasa el texto a palabras (`speech_text`: cifras, unidades, siglas, Markdown);
2. se pide el audio frase a frase (`/tts`, PCM de 16 bits a 24 kHz, en *stream*);
3. se reproduce con PipeWire (`pw-play`, argumentos fijos, sin shell) mientras llega.

No ejecuta nada de lo que diga el modelo (principio 3): el texto solo viaja como datos.
"""

from __future__ import annotations

import argparse
import base64
import http.client
import json
import os
import re
import socket
import subprocess
import sys
import tomllib
import wave
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, TypeVar

from .hardware import Hardware, detect
from .speech_text import split_sentences, to_speech

DEFAULT_CATALOG = Path("/usr/share/soia/voz.toml")
DEFAULT_SOCKET = Path("/run/soia-ia/voz.sock")
VOICE_DIR = Path("/var/lib/soia/voz")  # <id>/modelo.gguf, <id>/mmproj.gguf y el enlace «actual»
SAMPLE_RATE = 24000  # lo que devuelve llama-server en pcm16 (Pocket y Qwen3-TTS)
SEED = 1  # misma semilla: la voz suena igual cada vez
CPU_SHARE = 4  # en CPU, la voz puede usar como mucho la cuarta parte de la RAM
DISK_MARGIN_MIB = 1024
MIB = 1024 * 1024
PLAYER = ("pw-play", "--raw", "--rate", str(SAMPLE_RATE), "--channels", "1", "--format", "s16")


class VoiceError(Exception):
    """La voz no está instalada, el servicio no responde o no se puede reproducir."""


class AudioSink(Protocol):
    """Adónde va el audio: la entrada de pw-play o un WAV."""

    def write(self, data: bytes, /) -> object: ...


@dataclass(frozen=True)
class VoiceFile:
    size: int  # bytes
    sha256: str


@dataclass(frozen=True)
class VoiceTier:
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
    voice: str | None = None  # voz integrada (Pocket)
    reference: Path | None = None  # grabación que imita (Qwen3-TTS Base)
    reference_sha256: str | None = None
    reference_text: str | None = None

    @property
    def size_mib(self) -> int:
        return (self.model.size + self.mmproj.size) // MIB


class Downloadable(Protocol):
    """Un nivel de voz o de escucha: dos archivos que se descargan (soia-modelos)."""

    @property
    def model(self) -> VoiceFile: ...
    @property
    def mmproj(self) -> VoiceFile: ...
    @property
    def size_mib(self) -> int: ...
    @property
    def license(self) -> str: ...
    @property
    def attribution(self) -> str: ...


@dataclass(frozen=True)
class VoiceSelection:
    tier: VoiceTier | None
    on_gpu: bool
    reason: str

    def to_dict(self) -> dict[str, object]:
        return {
            "nivel": self.tier.id if self.tier else None,
            "voz": self.tier.name if self.tier else None,
            "en_gpu": self.on_gpu,
            "motivo": self.reason,
            **tier_files(self.tier),
        }


def tier_files(tier: Downloadable | None) -> dict[str, object]:
    """Lo que necesita el descargador (soia-modelos) y lo que la app enseña antes de bajarlo:
    los dos archivos (SHA256 y tamaño), el total y la atribución que pide la licencia."""
    if tier is None:
        return {"archivos": None, "tamano_mib": None, "licencia": None, "atribucion": None}
    return {
        "archivos": {
            "modelo": {"sha256": tier.model.sha256, "tamano": tier.model.size},
            "mmproj": {"sha256": tier.mmproj.sha256, "tamano": tier.mmproj.size},
        },
        "tamano_mib": tier.size_mib,
        "licencia": tier.license,
        "atribucion": tier.attribution,
    }


def catalog_sha256(value: object, where: str) -> str:
    text = str(value).lower()
    if len(text) != 64 or any(c not in "0123456789abcdef" for c in text):
        raise VoiceError(f"SHA256 no válido en {where}.")
    return text


def catalog_file(raw: object, where: str) -> VoiceFile:
    if not isinstance(raw, dict):
        raise VoiceError(f"{where}: falta el archivo.")
    return VoiceFile(int(raw["tamano"]), catalog_sha256(raw["sha256"], where))


def load_voice_tiers(path: Path = DEFAULT_CATALOG) -> list[VoiceTier]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise VoiceError(f"{path}: no se puede leer ({exc}).") from exc
    tiers = []
    for raw in data.get("nivel", []):
        try:
            tier_id = str(raw["id"])
            reference = raw.get("referencia")
            tier = VoiceTier(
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
                voice=str(raw["voz"]) if "voz" in raw else None,
                reference=Path(reference) if reference else None,
                reference_sha256=(
                    catalog_sha256(raw["referencia_sha256"], f"{tier_id}.referencia")
                    if reference
                    else None
                ),
                reference_text=str(raw["texto_referencia"]) if reference else None,
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise VoiceError(f"{path}: nivel de voz mal formado ({exc}).") from exc
        if (tier.voice is None) == (tier.reference is None):
            raise VoiceError(f"{path}: «{tier.id}» necesita `voz` o `referencia` (solo una).")
        if not tier.id.isidentifier():
            raise VoiceError(f"{path}: id no válido «{tier.id}».")
        tiers.append(tier)
    if not tiers:
        raise VoiceError(f"{path}: no define ningún nivel de voz.")
    if len({t.id for t in tiers}) != len(tiers):
        raise VoiceError(f"{path}: hay niveles de voz repetidos.")
    return sorted(tiers, key=lambda t: t.memory_mib)


class CatalogTier(Protocol):
    """Lo que el selector necesita de un nivel (de voz o de escucha)."""

    @property
    def id(self) -> str: ...
    @property
    def memory_mib(self) -> int: ...
    @property
    def gpu_only(self) -> bool: ...
    @property
    def size_mib(self) -> int: ...


T = TypeVar("T", bound=CatalogTier)


def pick_tier(
    hw: Hardware,
    tiers: list[T],
    reserved_vram_mib: int,
    downloaded: frozenset[str],
    what: str,
    reserved_by: str,
) -> tuple[T | None, str]:
    """El nivel más grande que cabe: en la GPU, en la VRAM que dejan libre los demás modelos
    (`reserved_vram_mib`, por `reserved_by`); en CPU, en la cuarta parte de la RAM. Y en el
    disco, salvo que ya esté descargado."""
    vram = hw.best_vram_mib
    free_vram = vram - reserved_vram_mib
    cpu_budget = hw.ram_mib // CPU_SHARE

    def fits(tier: T) -> bool:
        if tier.gpu_only:
            return vram > 0 and tier.memory_mib <= free_vram
        return tier.memory_mib <= cpu_budget

    def on_disk(tier: T) -> bool:
        free = hw.disk_free_mib
        return tier.id in downloaded or free is None or free >= tier.size_mib + DISK_MARGIN_MIB

    fitting = [t for t in tiers if fits(t)]
    for tier in sorted(fitting, key=lambda t: t.memory_mib, reverse=True):
        if on_disk(tier):
            where = (
                f"{free_vram} MiB de VRAM libres tras {reserved_by}"
                if tier.gpu_only
                else f"la cuarta parte de {hw.ram_mib} MiB de RAM"
            )
            return tier, f"La mejor {what} que cabe en {where}."
    if fitting:
        return None, "Cabe en memoria, pero no hay espacio en el disco."
    return None, f"No cabe ninguna {what} en {hw.ram_mib} MiB de RAM."


def select_voice(
    hw: Hardware,
    tiers: list[VoiceTier],
    chat_vram_mib: int = 0,
    downloaded: frozenset[str] = frozenset(),
) -> VoiceSelection:
    """La mejor voz que cabe. `chat_vram_mib`: VRAM que ya ocupa el modelo del chat."""
    tier, reason = pick_tier(hw, tiers, chat_vram_mib, downloaded, "voz", "el modelo del chat")
    return VoiceSelection(tier, tier is not None and tier.gpu_only, reason)


def choose(
    hw: Hardware,
    voice_catalog: Path = DEFAULT_CATALOG,
    chat_catalog: Path | None = None,
    voice_dir: Path = VOICE_DIR,
) -> VoiceSelection:
    """La voz para este equipo, teniendo en cuenta la VRAM que reserva el modelo del chat."""
    from .models import DEFAULT_CATALOG as CHAT_CATALOG
    from .models import ModelCatalogError, load_tiers, select

    tiers = load_voice_tiers(voice_catalog)
    chat_vram = 0
    try:
        chat = select(hw, load_tiers(chat_catalog or CHAT_CATALOG))
        if chat.on_gpu and chat.tier is not None:
            chat_vram = chat.tier.needed_mib
    except ModelCatalogError:
        pass  # sin catálogo del chat, la voz puede usar toda la VRAM
    downloaded = frozenset(t.id for t in tiers if (voice_dir / t.id / "modelo.gguf").is_file())
    return select_voice(hw, tiers, chat_vram, downloaded)


def active_tier(tiers: list[VoiceTier], voice_dir: Path = VOICE_DIR) -> VoiceTier:
    """El nivel instalado: /var/lib/soia/voz/actual apunta a su carpeta."""
    try:
        target = os.readlink(voice_dir / "actual")
    except OSError as exc:
        raise VoiceError("La voz todavía no está instalada en este equipo.") from exc
    name = Path(target).name
    for tier in tiers:
        if tier.id == name:
            return tier
    raise VoiceError(f"La voz instalada («{name}») no está en el catálogo.")


# Pocket TTS no conoce «¿» ni «¡» y, con «?» al final, se inventa una sílaba: comprobado con la
# escucha (f6-voz-entrada), «¿Cuánto espacio…?» se oía «Inconto espacio… Inca». Sin esos signos
# suena limpio y la frase sigue sonando a pregunta. «!» al final no le afecta.
_POCKET_MARKS = str.maketrans({"\u00bf": None, "\u00a1": None, "?": "."})


def pocket_text(text: str) -> str:
    """La frase sin los signos que Pocket TTS lee mal."""
    return re.sub(r"\.{2,}", ".", " ".join(text.translate(_POCKET_MARKS).split()))


def tts_request(tier: VoiceTier, text: str) -> dict[str, object]:
    """Cuerpo de la petición a `/tts` de llama-server para una frase."""
    body: dict[str, object] = {
        "input": pocket_text(text) if tier.voice is not None else text,
        "lang": "es",
        "seed": SEED,
        "stream": True,
        "response_format": "pcm16",
    }
    if tier.voice is not None:
        body["voice"] = tier.voice
    if tier.reference is not None:
        try:
            audio = tier.reference.read_bytes()
        except OSError as exc:
            raise VoiceError(f"No se puede leer la voz de referencia ({exc}).") from exc
        body["speaker_ref_b64"] = base64.b64encode(audio).decode("ascii")
        body["speaker_ref_text"] = tier.reference_text or ""
    return body


class UnixHTTPConnection(http.client.HTTPConnection):
    """HTTP sobre un socket Unix (nunca TCP)."""

    def __init__(self, path: Path, timeout: float) -> None:
        super().__init__("localhost", timeout=timeout)
        self._path = path

    def connect(self) -> None:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        try:
            sock.connect(str(self._path))
        except OSError:
            sock.close()
            raise
        self.sock = sock


class VoiceClient:
    """Pide audio al servicio de voz por su socket Unix."""

    def __init__(self, socket_path: Path = DEFAULT_SOCKET, timeout: float = 300.0) -> None:
        # Tiempo generoso: la primera petición arranca el servicio y carga el modelo.
        self.socket_path = socket_path
        self.timeout = timeout

    def synthesize(self, body: dict[str, object]) -> Iterator[bytes]:
        """PCM de 16 bits, mono, a 24 kHz, a trozos según llega."""
        conn = UnixHTTPConnection(self.socket_path, self.timeout)
        try:
            conn.request(
                "POST",
                "/tts",
                json.dumps(body, ensure_ascii=False).encode("utf-8"),
                {"Content-Type": "application/json"},
            )
            resp = conn.getresponse()
            if resp.status != 200:
                detail = resp.read(300).decode("utf-8", "replace")
                raise VoiceError(f"El servicio de voz respondió {resp.status}: {detail}")
            while chunk := resp.read(8192):
                yield chunk
        except FileNotFoundError as exc:
            raise VoiceError(
                "El servicio de voz no está disponible (sin voz instalada o la IA apagada)."
            ) from exc
        except (OSError, http.client.HTTPException) as exc:
            raise VoiceError(f"No se puede hablar con el servicio de voz ({exc}).") from exc
        finally:
            conn.close()


def speak(
    text: str,
    tier: VoiceTier,
    client: VoiceClient,
    sink: AudioSink,
    on_sentence: Callable[[str], None] | None = None,
) -> int:
    """Convierte el texto en audio, frase a frase, y lo escribe en `sink`. Devuelve los bytes."""
    total = 0
    for sentence in split_sentences(to_speech(text)):
        if on_sentence is not None:
            on_sentence(sentence)
        for chunk in client.synthesize(tts_request(tier, sentence)):
            sink.write(chunk)
            total += len(chunk)
    return total


def play(text: str, tier: VoiceTier, client: VoiceClient) -> None:
    """Lo dice por los altavoces (PipeWire) mientras se genera."""
    try:
        player = subprocess.Popen([*PLAYER, "-"], stdin=subprocess.PIPE)
    except OSError as exc:
        raise VoiceError(f"No se puede reproducir el audio ({exc}).") from exc
    if player.stdin is None:  # no pasa: stdin=PIPE
        raise VoiceError("No se puede reproducir el audio.")
    try:
        speak(text, tier, client, player.stdin)
        player.stdin.close()
        if player.wait() != 0:
            raise VoiceError(f"pw-play terminó con error ({player.returncode}).")
    except BaseException:
        player.kill()
        player.wait()
        raise


def save_wav(text: str, tier: VoiceTier, client: VoiceClient, path: Path) -> float:
    """Lo guarda en un WAV (pruebas). Devuelve los segundos de audio."""
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        sink = _WaveSink(out)
        speak(text, tier, client, sink)
    return sink.bytes_written / 2 / SAMPLE_RATE


class _WaveSink:
    def __init__(self, out: wave.Wave_write) -> None:
        self.out = out
        self.bytes_written = 0
        self._odd = b""

    def write(self, chunk: bytes, /) -> int:
        data = self._odd + chunk  # muestras de 2 bytes aunque el trozo llegue partido
        cut = len(data) - len(data) % 2
        self.out.writeframes(data[:cut])
        self._odd = data[cut:]
        self.bytes_written += cut
        return len(chunk)


def voice_command(args: argparse.Namespace) -> int:
    """`python -m soia_core voz` y `python -m soia_core decir` (ver __main__)."""
    catalog = args.catalogo or DEFAULT_CATALOG
    try:
        if args.command == "voz":
            selection = choose(detect(), catalog)
            print(json.dumps(selection.to_dict(), ensure_ascii=False, indent=2))
            return 0
        text = " ".join(args.texto)
        if not text or text == "-":
            text = sys.stdin.read()
        if args.texto_solo:
            for sentence in split_sentences(to_speech(text)):
                print(sentence)
            return 0
        tier = active_tier(load_voice_tiers(catalog))
        client = VoiceClient(args.socket or DEFAULT_SOCKET)
        if args.salida is not None:
            seconds = save_wav(text, tier, client, args.salida)
            print(f"{args.salida}: {seconds:.1f} s de audio ({tier.name}).")
        else:
            play(text, tier, client)
        return 0
    except VoiceError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
