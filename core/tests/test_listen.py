"""Voz de entrada (f6-voz-entrada): catálogo, selector, grabación y peticiones de transcripción."""

from __future__ import annotations

import email.parser
import email.policy
import http.server
import io
import json
import math
import os
import socket
import socketserver
import struct
import subprocess
import sys
import threading
import wave
from collections.abc import Iterator
from pathlib import Path

import pytest

from soia_core import listen
from soia_core.__main__ import main
from soia_core.hardware import Cpu, Gpu, Hardware
from soia_core.listen import (
    FRAME_BYTES,
    SAMPLE_RATE,
    Heard,
    ListenClient,
    ListenError,
    ListenTier,
    SpeechDetector,
    active_tier,
    capture,
    choose,
    frame_level,
    load_listen_tiers,
    multipart,
    record,
    select_listen,
    wav_bytes,
)

ROOT = Path(__file__).resolve().parents[2]
SHARE = ROOT / "image/system_files/usr/share/soia"
CATALOG = SHARE / "escucha.toml"
CHAT_CATALOG = SHARE / "modelos.toml"
VOICE_CATALOG = SHARE / "voz.toml"
CPU = Cpu("x", "x86_64", 8, 4, ("avx2",))
unix_only = pytest.mark.skipif(not hasattr(socket, "AF_UNIX") or os.name == "nt", reason="AF_UNIX")


def hw(ram_gib: float, vram_gib: float = 0, disk_gib: float | None = 100) -> Hardware:
    gpu = Gpu("AMD", "amdgpu", False, int(vram_gib * 1024), "0x0300", ai_acceleration=True)
    gpus = (gpu,) if vram_gib else ()
    disk = None if disk_gib is None else int(disk_gib * 1024)
    return Hardware(CPU, int(ram_gib * 1024), int(ram_gib * 1024), gpus, disk, False)


def tiers() -> dict[str, ListenTier]:
    return {t.id: t for t in load_listen_tiers(CATALOG)}


# --- Catálogo y selector ---------------------------------------------------------------------


def test_catalog_is_valid() -> None:
    t = tiers()
    assert list(t) == ["basico", "alto"]
    assert not t["basico"].gpu_only and t["alto"].gpu_only
    assert all(len(x.revision) == 40 for x in t.values())  # revisión de Hugging Face fijada
    assert all(x.license == "Apache-2.0" for x in t.values())
    assert t["basico"].size_mib < 512  # el nivel de cualquier equipo pesa poco


def test_bad_catalog(tmp_path: Path) -> None:
    bad = tmp_path / "escucha.toml"
    text = CATALOG.read_text(encoding="utf-8")
    bad.write_text(text.replace('id = "alto"', 'id = "basico"'), encoding="utf-8")
    with pytest.raises(ListenError, match="repetidos"):
        load_listen_tiers(bad)
    bad.write_text(text.replace('sha256 = "9bdc', 'sha256 = "zzzz'), encoding="utf-8")
    with pytest.raises(ListenError, match="mal formado"):
        load_listen_tiers(bad)
    with pytest.raises(ListenError):
        load_listen_tiers(tmp_path / "no-existe.toml")


@pytest.mark.parametrize(
    ("ram", "vram", "expected"),
    [
        (2, 0, None),  # 512 MiB para la escucha: no llega
        (4, 0, "basico"),
        (64, 0, "basico"),  # sin GPU dedicada, nunca el modelo de 2B
        (8, 8, "basico"),  # el chat (Qwen3 8B) deja ~1,9 GiB de VRAM: no llega
        (16, 16, "basico"),  # el chat (Qwen3 14B) y la voz (Qwen3-TTS) ya ocupan casi todo
        (32, 24, "alto"),
    ],
)
def test_choose_listen(ram: float, vram: float, expected: str | None, tmp_path: Path) -> None:
    selection = choose(hw(ram, vram), CATALOG, CHAT_CATALOG, VOICE_CATALOG, tmp_path)
    assert (selection.tier.id if selection.tier else None) == expected, selection.reason
    assert selection.on_gpu is (expected == "alto")


def test_selection_has_what_the_downloader_and_the_app_need(tmp_path: Path) -> None:
    data = choose(hw(4), CATALOG, CHAT_CATALOG, VOICE_CATALOG, tmp_path).to_dict()
    basico = tiers()["basico"]
    assert data["archivos"] == {
        "modelo": {"sha256": basico.model.sha256, "tamano": basico.model.size},
        "mmproj": {"sha256": basico.mmproj.sha256, "tamano": basico.mmproj.size},
    }
    assert data["tamano_mib"] == basico.size_mib > 0
    assert data["licencia"] == "Apache-2.0" and "Cohere" in str(data["atribucion"])
    nothing = choose(hw(2), CATALOG, CHAT_CATALOG, VOICE_CATALOG, tmp_path).to_dict()
    assert nothing["archivos"] is None


def test_voice_and_chat_reserve_vram() -> None:
    alto = tiers()["alto"]
    all_tiers = list(tiers().values())
    gpu = hw(32, 8)
    assert select_listen(gpu, all_tiers).tier == alto
    left = 8 * 1024 - alto.memory_mib + 1  # deja 1 MiB de menos para el de 2B
    tight = select_listen(gpu, all_tiers, reserved_vram_mib=left)
    assert tight.tier is not None and tight.tier.id == "basico" and not tight.on_gpu


def test_disk_space_and_already_downloaded() -> None:
    all_tiers = list(tiers().values())
    full = select_listen(hw(16, 0, disk_gib=0.5), all_tiers)
    assert full.tier is None and "disco" in full.reason
    already = select_listen(hw(16, 0, disk_gib=0.5), all_tiers, downloaded=frozenset({"basico"}))
    assert already.tier is not None and already.tier.id == "basico"


def test_active_tier(tmp_path: Path) -> None:
    with pytest.raises(ListenError, match="no está instalada"):
        active_tier(list(tiers().values()), tmp_path)
    (tmp_path / "basico").mkdir()
    try:
        (tmp_path / "actual").symlink_to("basico")
    except OSError:
        pytest.skip("este sistema no deja crear enlaces simbólicos")
    assert active_tier(list(tiers().values()), tmp_path).id == "basico"


# --- Cuándo habla y cuándo se calla ----------------------------------------------------------


def pcm(seconds: float, amplitude: int = 0, freq: float = 220.0) -> bytes:
    """Un tono (o silencio) de PCM de 16 bits, mono, a 16 kHz, little-endian."""
    n = int(seconds * SAMPLE_RATE)
    values = [int(amplitude * math.sin(2 * math.pi * freq * i / SAMPLE_RATE)) for i in range(n)]
    return struct.pack(f"<{n}h", *values)


def chunked(data: bytes, size: int = 1234) -> Iterator[bytes]:
    """A trozos que no cuadran con los 20 ms, como llega de pw-record."""
    for i in range(0, len(data), size):
        yield data[i : i + size]


def test_frame_level() -> None:
    assert frame_level(pcm(0.02)) == 0
    assert frame_level(pcm(0.02, 1000)) == pytest.approx(1000 / math.sqrt(2), rel=0.02)
    assert frame_level(b"") == 0


def test_capture_stops_when_the_person_stops_talking() -> None:
    noise = pcm(1.0, 60)  # ruido de fondo flojo
    speech = pcm(1.5, 4000)
    audio = noise + speech + pcm(2.0, 60) + pcm(3.0, 4000)  # lo de después ya no se graba
    events: list[Heard] = []
    got = capture(chunked(audio), on_event=events.append)
    assert events == [Heard.SPEAKING, Heard.DONE]
    seconds = len(got) / 2 / SAMPLE_RATE
    # 300 ms de antes + 1,5 s hablando + 0,9 s de silencio hasta decidir que ha terminado
    assert 2.6 <= seconds <= 2.8, seconds
    assert got.startswith(noise[-int(0.3 * SAMPLE_RATE) * 2 :][:FRAME_BYTES])


def test_capture_nothing_said() -> None:
    events: list[Heard] = []
    assert capture(chunked(pcm(10.0, 60)), on_event=events.append) == b""
    assert events == [Heard.NOTHING]


def test_capture_loud_background_is_not_speech() -> None:
    """Con ruido fuerte (un ventilador), hablar es superar 3 veces ese ruido."""
    loud = pcm(10.0, 1500, freq=100)
    assert capture(chunked(loud)) == b""


def test_capture_limit_while_talking() -> None:
    got = capture(chunked(pcm(0.5) + pcm(10.0, 4000)), max_seconds=3)
    assert 2.5 <= len(got) / 2 / SAMPLE_RATE <= 3.0


def test_capture_stream_ends() -> None:
    """Si pw-record termina (Ctrl-C, se desconecta el micrófono), vale lo que haya."""
    assert capture(chunked(pcm(0.5) + pcm(1.0, 4000))) != b""
    assert capture(chunked(pcm(0.5))) == b""


def test_detector_is_fresh_each_time() -> None:
    detector = SpeechDetector()
    for _ in range(10):
        assert detector.feed(pcm(0.02, 60)) is Heard.WAITING
    assert detector.start is None


def test_wav_bytes() -> None:
    data = pcm(0.5, 1000)
    with wave.open(io.BytesIO(wav_bytes(data))) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 16000)
        assert w.readframes(w.getnframes()) == data


def test_record_runs_the_recorder_with_fixed_arguments(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sin shell, con el micrófono elegido en un solo argumento, y lo para al terminar."""
    script = (
        "import sys, math, struct\n"
        "sys.stderr.write(repr(sys.argv[1:]))\n"
        "out = sys.stdout.buffer\n"
        "out.write(b'\\x00\\x00' * 8000)\n"
        "tone = [int(4000 * math.sin(i / 10)) for i in range(16000)]\n"
        "out.write(struct.pack('<16000h', *tone))\n"
        "out.write(b'\\x00\\x00' * 32000)\n"
        "out.flush()\n"
        "import time; time.sleep(30)\n"
    )
    seen: list[list[str]] = []
    real_popen = subprocess.Popen

    def popen(argv: list[str], **kwargs: object) -> subprocess.Popen[bytes]:
        seen.append(list(argv))
        return real_popen([sys.executable, "-c", script, *argv[1:]], **kwargs)  # type: ignore[call-overload,no-any-return]

    monkeypatch.setattr(subprocess, "Popen", popen)
    got = record("alsa_input.usb-Mic; rm -rf ~", max_seconds=10)
    assert 1.5 <= len(got) / 2 / SAMPLE_RATE <= 2.5
    argv = seen[0]
    assert argv[0] == "pw-record" and argv[-1] == "-"
    assert "--target=alsa_input.usb-Mic; rm -rf ~" in argv  # un argumento, nunca una shell


def test_record_without_pipewire(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(listen, "RECORDER", ("soia-no-existe-esta-grabadora",))
    with pytest.raises(ListenError, match="grabar"):
        record()


# --- Petición al servicio --------------------------------------------------------------------


def parse_multipart(body: bytes, content_type: str) -> dict[str, bytes]:
    message = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
        f"Content-Type: {content_type}\r\n\r\n".encode() + body
    )
    parts = {}
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        payload = part.get_payload(decode=True)
        assert isinstance(payload, bytes)
        parts[str(name)] = payload
    return parts


def test_multipart() -> None:
    audio = wav_bytes(pcm(0.1, 100)) + b"\r\n--trampa\r\n"  # el audio puede traer cualquier byte
    body = multipart({"language": "es", "temperature": "0"}, audio, "limite123")
    parts = parse_multipart(body, "multipart/form-data; boundary=limite123")
    assert parts == {"language": b"es", "temperature": b"0", "file": audio}


def test_cli_without_listen_installed(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    if Path("/var/lib/soia/escucha/actual").exists():
        pytest.skip("en este equipo hay escucha instalada")

    def no_recording(*args: object, **kwargs: object) -> bytes:
        raise AssertionError("no debe grabar si no hay con qué escuchar")

    monkeypatch.setattr(listen, "record", no_recording)
    assert main(["escuchar", "--catalogo", str(CATALOG)]) == 1
    assert "no está instalada" in capsys.readouterr().err


def test_cli_seconds_are_limited() -> None:
    with pytest.raises(SystemExit):
        main(["escuchar", "--segundos", "600"])


def test_cli_transcribes_a_recording(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[bytes] = []
    monkeypatch.setattr(listen, "active_tier", lambda tiers: tiers[0])
    monkeypatch.setattr(listen, "record", lambda source, seconds, say: pcm(1.0, 3000))

    def transcribe(self: ListenClient, audio: bytes, language: str = "es") -> str:
        sent.append(audio)
        return "Pon el modo oscuro."

    monkeypatch.setattr(ListenClient, "transcribe", transcribe)
    assert main(["escuchar", "--catalogo", str(CATALOG)]) == 0
    out = capsys.readouterr()
    assert out.out == "Pon el modo oscuro.\n" and "Habla" in out.err
    with wave.open(io.BytesIO(sent[0])) as w:
        assert w.getframerate() == 16000 and w.getnframes() == 16000


def test_cli_nothing_heard(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(listen, "active_tier", lambda tiers: tiers[0])
    monkeypatch.setattr(listen, "record", lambda source, seconds, say: b"")
    assert main(["escuchar", "--catalogo", str(CATALOG)]) == 2
    assert "No he oído nada" in capsys.readouterr().err


def test_cli_audio_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    audio = tmp_path / "nota.wav"
    audio.write_bytes(wav_bytes(pcm(0.5, 3000)))
    monkeypatch.setattr(listen, "active_tier", lambda tiers: tiers[0])
    monkeypatch.setattr(listen, "record", lambda *a: pytest.fail("no debe grabar"))
    monkeypatch.setattr(ListenClient, "transcribe", lambda self, data, language="es": "Hola.")
    assert main(["escuchar", "--archivo", str(audio), "--catalogo", str(CATALOG)]) == 0
    assert capsys.readouterr().out == "Hola.\n"


# --- Por socket Unix (Linux: el CI y la VM) ------------------------------------------------

if sys.platform != "win32":

    class _FakeListen(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True
        requests: list[tuple[str, dict[str, bytes]]]

    class _FakeListenHandler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def address_string(self) -> str:
            return "unix"

        def log_message(self, format: str, *args: object) -> None:
            return None

        def do_POST(self) -> None:
            assert isinstance(self.server, _FakeListen)
            body = self.rfile.read(int(self.headers["Content-Length"]))
            parts = parse_multipart(body, self.headers["Content-Type"])
            self.server.requests.append((self.path, parts))
            if not parts.get("file"):
                self.send_error(400, "sin audio")
                return
            reply = json.dumps(
                {"type": "transcript.text.done", "text": "  ¿Cuánto espacio\nme queda? "}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)


@pytest.fixture
def fake_listen(tmp_path: Path) -> Iterator[tuple[Path, list[tuple[str, dict[str, bytes]]]]]:
    path = tmp_path / "escucha.sock"
    server = _FakeListen(str(path), _FakeListenHandler)
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield path, server.requests
    server.shutdown()
    server.server_close()


@unix_only
def test_client_over_unix_socket(
    fake_listen: tuple[Path, list[tuple[str, dict[str, bytes]]]],
) -> None:
    path, requests = fake_listen
    audio = wav_bytes(pcm(0.5, 3000))
    assert ListenClient(path, timeout=5).transcribe(audio) == "¿Cuánto espacio me queda?"
    route, parts = requests[0]
    assert route == "/v1/audio/transcriptions"
    assert parts["file"] == audio and parts["language"] == b"es"
    assert parts["temperature"] == b"0" and parts["response_format"] == b"json"


@unix_only
def test_client_errors(
    fake_listen: tuple[Path, list[tuple[str, dict[str, bytes]]]], tmp_path: Path
) -> None:
    path, _ = fake_listen
    with pytest.raises(ListenError, match="400"):
        ListenClient(path, timeout=5).transcribe(b"")
    with pytest.raises(ListenError, match="no está disponible"):
        ListenClient(tmp_path / "no-existe.sock", timeout=1).transcribe(b"x")
