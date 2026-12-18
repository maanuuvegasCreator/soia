"""Voz de salida (f6-voz-salida): catálogo, selector, peticiones a /tts y reproducción."""

from __future__ import annotations

import base64
import dataclasses
import hashlib
import http.server
import json
import os
import socket
import socketserver
import sys
import threading
import wave
from collections.abc import Iterator
from pathlib import Path

import pytest

from soia_core.__main__ import main
from soia_core.hardware import Cpu, Gpu, Hardware
from soia_core.voice import (
    VoiceClient,
    VoiceError,
    VoiceTier,
    active_tier,
    choose,
    load_voice_tiers,
    save_wav,
    select_voice,
    speak,
    tts_request,
)

ROOT = Path(__file__).resolve().parents[2]
SHARE = ROOT / "image/system_files/usr/share/soia"
CATALOG = SHARE / "voz.toml"
CHAT_CATALOG = SHARE / "modelos.toml"
REFERENCE = SHARE / "voz/serena.wav"
CPU = Cpu("x", "x86_64", 8, 4, ("avx2",))
unix_only = pytest.mark.skipif(not hasattr(socket, "AF_UNIX") or os.name == "nt", reason="AF_UNIX")


def hw(ram_gib: float, vram_gib: float = 0, disk_gib: float | None = 100) -> Hardware:
    gpu = Gpu("AMD", "amdgpu", False, int(vram_gib * 1024), "0x0300", ai_acceleration=True)
    gpus = (gpu,) if vram_gib else ()
    disk = None if disk_gib is None else int(disk_gib * 1024)
    return Hardware(CPU, int(ram_gib * 1024), int(ram_gib * 1024), gpus, disk, False)


def tiers() -> dict[str, VoiceTier]:
    return {t.id: t for t in load_voice_tiers(CATALOG)}


def test_catalog_is_valid() -> None:
    t = tiers()
    assert list(t) == ["basico", "alto"]
    assert t["basico"].voice == "lola" and t["basico"].reference is None
    assert not t["basico"].gpu_only and t["alto"].gpu_only
    assert t["alto"].voice is None and t["alto"].reference_text
    assert all(len(x.revision) == 40 for x in t.values())  # revisión de Hugging Face fijada


def test_reference_recording_matches_catalog() -> None:
    alto = tiers()["alto"]
    assert alto.reference == Path("/usr/share/soia/voz/serena.wav")
    assert hashlib.sha256(REFERENCE.read_bytes()).hexdigest() == alto.reference_sha256
    with wave.open(str(REFERENCE)) as w:  # lo que espera Qwen3-TTS: mono, 16 bits, 24 kHz
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 24000)


def test_bad_catalog(tmp_path: Path) -> None:
    bad = tmp_path / "voz.toml"
    bad.write_text(
        CATALOG.read_text(encoding="utf-8").replace('voz = "lola"\n', ""), encoding="utf-8"
    )
    with pytest.raises(VoiceError, match="voz"):
        load_voice_tiers(bad)
    with pytest.raises(VoiceError):
        load_voice_tiers(tmp_path / "no-existe.toml")


@pytest.mark.parametrize(
    ("ram", "vram", "expected"),
    [
        (2, 0, None),  # 512 MiB para la voz: no llega ni a Pocket
        (4, 0, "basico"),
        (64, 0, "basico"),  # sin GPU dedicada, nunca Qwen3-TTS
        (8, 8, "basico"),  # el chat (Qwen3 8B) deja ~1,9 GiB de VRAM: no llega
        (16, 16, "alto"),  # el chat (Qwen3 14B) deja ~5,1 GiB
        (32, 24, "alto"),
    ],
)
def test_choose_voice(ram: float, vram: float, expected: str | None, tmp_path: Path) -> None:
    selection = choose(hw(ram, vram), CATALOG, CHAT_CATALOG, tmp_path)
    assert (selection.tier.id if selection.tier else None) == expected, selection.reason
    assert selection.on_gpu is (expected == "alto")


def test_selection_has_what_the_downloader_and_the_app_need(tmp_path: Path) -> None:
    """soia-modelos baja y comprueba los dos archivos; la app enseña el tamaño y los créditos
    antes de que la persona pulse «Activar la voz» (decisión 51)."""
    data = choose(hw(4), CATALOG, CHAT_CATALOG, tmp_path).to_dict()
    basico = tiers()["basico"]
    assert data["archivos"] == {
        "modelo": {"sha256": basico.model.sha256, "tamano": basico.model.size},
        "mmproj": {"sha256": basico.mmproj.sha256, "tamano": basico.mmproj.size},
    }
    assert data["tamano_mib"] == basico.size_mib > 0
    assert data["licencia"] == "CC-BY-4.0" and "Kyutai" in str(data["atribucion"])
    nothing = choose(hw(2), CATALOG, CHAT_CATALOG, tmp_path).to_dict()
    assert nothing["archivos"] is None and nothing["tamano_mib"] is None


def test_disk_space_and_already_downloaded() -> None:
    all_tiers = list(tiers().values())
    full = select_voice(hw(16, 16, disk_gib=0.5), all_tiers)
    assert full.tier is None and "disco" in full.reason
    already = select_voice(hw(16, 16, disk_gib=0.5), all_tiers, downloaded=frozenset({"basico"}))
    assert already.tier is not None and already.tier.id == "basico"


def test_active_tier(tmp_path: Path) -> None:
    with pytest.raises(VoiceError, match="no está instalada"):
        active_tier(list(tiers().values()), tmp_path)
    (tmp_path / "basico").mkdir()
    try:
        (tmp_path / "actual").symlink_to("basico")
    except OSError:
        pytest.skip("este sistema no deja crear enlaces simbólicos")
    assert active_tier(list(tiers().values()), tmp_path).id == "basico"


def test_tts_request() -> None:
    basico = tts_request(tiers()["basico"], "Hola.")
    assert basico["voice"] == "lola" and "speaker_ref_b64" not in basico
    assert basico["stream"] is True and basico["response_format"] == "pcm16"
    alto = dataclasses.replace(tiers()["alto"], reference=REFERENCE)
    body = tts_request(alto, "Hola.")
    assert "voice" not in body and body["speaker_ref_text"] == alto.reference_text
    assert base64.b64decode(str(body["speaker_ref_b64"])) == REFERENCE.read_bytes()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("¿Quieres que lo instale?", "Quieres que lo instale."),
        ("¡Hecho!", "Hecho!"),
        ("¿¿De verdad??", "De verdad."),
        ("Listo.", "Listo."),
        ("¿Y ahora...?", "Y ahora."),
    ],
)
def test_pocket_reads_questions_without_marks(text: str, expected: str) -> None:
    """Pocket se inventa sílabas con «¿», «¡» y «?» (lo oyó la escucha); Qwen3-TTS no los pierde."""
    assert tts_request(tiers()["basico"], text)["input"] == expected
    alto = dataclasses.replace(tiers()["alto"], reference=REFERENCE)
    assert tts_request(alto, text)["input"] == text


class _FakeClient:
    """Devuelve 0,1 s de audio por frase, en trozos impares (como llega por la red)."""

    def __init__(self) -> None:
        self.inputs: list[str] = []

    def synthesize(self, body: dict[str, object]) -> Iterator[bytes]:
        self.inputs.append(str(body["input"]))
        audio = b"\x01\x00" * 2400
        yield audio[:1001]
        yield audio[1001:]


def test_speak_normalizes_and_splits() -> None:
    client = _FakeClient()
    chunks: list[bytes] = []
    total = speak(
        "Tienes 3,5 GB libres. La CPU está al 87 %.",
        tiers()["basico"],
        client,  # type: ignore[arg-type]
        _ListSink(chunks),
    )
    assert client.inputs == [
        "Tienes tres coma cinco gigas libres.",
        "La ce pe u está al ochenta y siete por ciento.",
    ]
    assert total == 2 * 4800 == len(b"".join(chunks))


class _ListSink:
    def __init__(self, chunks: list[bytes]) -> None:
        self.chunks = chunks

    def write(self, data: bytes, /) -> int:
        self.chunks.append(data)
        return len(data)


def test_save_wav(tmp_path: Path) -> None:
    out = tmp_path / "voz.wav"
    seconds = save_wav("Una. Dos.", tiers()["basico"], _FakeClient(), out)  # type: ignore[arg-type]
    assert seconds == pytest.approx(0.2)
    with wave.open(str(out)) as w:
        assert (w.getnchannels(), w.getframerate(), w.getnframes()) == (1, 24000, 4800)


def test_cli_text_only(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["decir", "--texto", "Firefox usa 1.200 MB. ¡Listo!"]) == 0
    assert capsys.readouterr().out.splitlines() == ["Firefox usa mil doscientos megas.", "¡Listo!"]


def test_cli_without_voice_installed(capsys: pytest.CaptureFixture[str]) -> None:
    if Path("/var/lib/soia/voz/actual").exists():
        pytest.skip("en este equipo hay voz instalada")
    assert main(["decir", "--catalogo", str(CATALOG), "hola"]) == 1
    assert "no está instalada" in capsys.readouterr().err


# --- Por socket Unix (Linux: el CI y la VM) ------------------------------------------------

PCM = b"\x10\x00\xf0\xff" * 1200  # 0,1 s

if sys.platform != "win32":

    class _FakeVoice(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True
        bodies: list[dict[str, object]]

    class _FakeVoiceHandler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def address_string(self) -> str:
            return "unix"

        def log_message(self, format: str, *args: object) -> None:
            return None

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert isinstance(self.server, _FakeVoice) and self.path == "/tts"
            self.server.bodies.append(body)
            if not body.get("input"):
                self.send_error(400, "input vacío")
                return
            self.send_response(200)
            self.send_header("Content-Type", "audio/pcm;rate=24000;encoding=signed-int;bits=16")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for part in (PCM[:777], PCM[777:]):  # como llama-server: a trozos (chunked)
                self.wfile.write(f"{len(part):x}\r\n".encode() + part + b"\r\n")
            self.wfile.write(b"0\r\n\r\n")


@pytest.fixture
def fake_voice(tmp_path: Path) -> Iterator[tuple[Path, list[dict[str, object]]]]:
    path = tmp_path / "voz.sock"
    server = _FakeVoice(str(path), _FakeVoiceHandler)
    server.bodies = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield path, server.bodies
    server.shutdown()
    server.server_close()


@unix_only
def test_client_over_unix_socket(fake_voice: tuple[Path, list[dict[str, object]]]) -> None:
    path, bodies = fake_voice
    audio = b"".join(
        VoiceClient(path, timeout=5).synthesize(tts_request(tiers()["basico"], "Hola."))
    )
    assert audio == PCM
    assert bodies[0]["input"] == "Hola." and bodies[0]["voice"] == "lola"


@unix_only
def test_client_errors(fake_voice: tuple[Path, list[dict[str, object]]], tmp_path: Path) -> None:
    path, _ = fake_voice
    with pytest.raises(VoiceError, match="400"):
        list(VoiceClient(path, timeout=5).synthesize({"input": ""}))
    with pytest.raises(VoiceError, match="no está disponible"):
        list(VoiceClient(tmp_path / "no-existe.sock", timeout=1).synthesize({"input": "x"}))


@unix_only
def test_cli_writes_wav(fake_voice: tuple[Path, list[dict[str, object]]], tmp_path: Path) -> None:
    path, bodies = fake_voice
    voice_dir = tmp_path / "voz"
    (voice_dir / "basico").mkdir(parents=True)
    (voice_dir / "actual").symlink_to("basico")
    out = tmp_path / "salida.wav"
    tier = active_tier(load_voice_tiers(CATALOG), voice_dir)
    seconds = save_wav("Son las 14:30. Hasta luego.", tier, VoiceClient(path, timeout=5), out)
    assert seconds == pytest.approx(0.2)
    assert [b["input"] for b in bodies] == ["Son las catorce y treinta.", "Hasta luego."]
