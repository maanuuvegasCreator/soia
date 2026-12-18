"""Detector de hardware con un /proc y /sys falsos."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from soia_core.__main__ import main
from soia_core.hardware import ai_acceleration, detect

# Los nombres de dispositivo PCI llevan «:», que Windows no admite en nombres de archivo.
pytestmark = pytest.mark.skipif(os.name == "nt", reason="árbol /sys falso solo en Linux")

CPUINFO = """\
processor\t: 0
model name\t: AMD Ryzen 7 5800X 8-Core Processor
physical id\t: 0
core id\t\t: 0
flags\t\t: fpu sse sse2 avx avx2 fma f16c
serial\t\t: NO-DEBE-SALIR

processor\t: 1
model name\t: AMD Ryzen 7 5800X 8-Core Processor
physical id\t: 0
core id\t\t: 0
flags\t\t: fpu sse sse2 avx avx2 fma f16c

processor\t: 2
model name\t: AMD Ryzen 7 5800X 8-Core Processor
physical id\t: 0
core id\t\t: 1
flags\t\t: fpu sse sse2 avx avx2 fma f16c
"""

MEMINFO = "MemTotal:       16318412 kB\nMemFree:         1000000 kB\nMemAvailable:   12000000 kB\n"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def gpu(root: Path, slot: str, vendor: str, pci_class: str, vram_bytes: int | None = None) -> None:
    device = root / "sys/bus/pci/devices" / slot
    write(device / "vendor", vendor + "\n")
    write(device / "class", pci_class + "\n")
    write(device / "serial_number", "NO-DEBE-SALIR\n")
    if vram_bytes is not None:
        write(device / "mem_info_vram_total", f"{vram_bytes}\n")


@pytest.fixture
def fake_root(tmp_path: Path) -> Path:
    write(tmp_path / "proc/cpuinfo", CPUINFO)
    write(tmp_path / "proc/meminfo", MEMINFO)
    gpu(tmp_path, "0000:00:02.0", "0x8086", "0x030000")  # Intel integrada
    gpu(tmp_path, "0000:03:00.0", "0x1002", "0x030000", 8 * 1024**3)  # AMD 8 GiB
    gpu(tmp_path, "0000:05:00.0", "0x10de", "0x030200")  # NVIDIA sin VRAM publicada
    write(tmp_path / "sys/bus/pci/devices/0000:00:1f.3/class", "0x040300\n")  # audio: no es GPU
    write(tmp_path / "sys/class/power_supply/BAT0/type", "Battery\n")
    write(tmp_path / "sys/class/power_supply/AC/type", "Mains\n")
    (tmp_path / "var").mkdir()
    return tmp_path


def test_detects_cpu_memory_gpus_and_laptop(fake_root: Path) -> None:
    hw = detect(fake_root)
    assert hw.cpu.model == "AMD Ryzen 7 5800X 8-Core Processor"
    assert (hw.cpu.logical_cores, hw.cpu.physical_cores) == (3, 2)
    assert hw.cpu.flags == ("avx", "avx2", "fma", "f16c")
    assert (hw.ram_mib, hw.ram_available_mib) == (15935, 11718)
    vendors = [(g.vendor, g.integrated, g.vram_mib) for g in hw.gpus]
    assert vendors == [("Intel", True, None), ("AMD", False, 8192), ("NVIDIA", False, None)]
    assert hw.best_vram_mib == 8192
    assert hw.laptop is True
    assert any("NVIDIA" in w for w in hw.warnings)


def test_amd_apu_counts_as_integrated(tmp_path: Path) -> None:
    write(tmp_path / "proc/cpuinfo", CPUINFO)
    write(tmp_path / "proc/meminfo", MEMINFO)
    gpu(tmp_path, "0000:04:00.0", "0x1002", "0x030000", 512 * 1024**2)
    hw = detect(tmp_path)
    assert hw.gpus[0].integrated is True and hw.best_vram_mib == 0
    assert hw.laptop is False


def test_missing_files_do_not_crash(tmp_path: Path) -> None:
    hw = detect(tmp_path)
    assert hw.ram_mib == 0 and hw.gpus == () and hw.warnings
    assert hw.cpu.logical_cores >= 1


def test_json_has_no_identifiers(fake_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["hardware", "--raiz", str(fake_root)]) == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["version"] == 1 and data["cpu"]["physical_cores"] == 2
    assert "NO-DEBE-SALIR" not in out
    for word in ("serial", "mac", "uuid", "hostname", os.environ.get("USERNAME", "zzz")):
        assert word.lower() not in out.lower() or word == "zzz"


@pytest.mark.parametrize(
    ("vendor", "driver", "device_id", "accelerates", "words"),
    [
        ("AMD", "amdgpu", 0x73BF, True, "RADV"),
        ("AMD", "radeon", 0x6798, False, "radeon"),
        ("Intel", "i915", 0x3E92, True, "ANV"),
        ("Intel", "xe", 0x7D55, True, "ANV"),
        ("Intel", "i915", 0x0046, False, "2012"),  # Ironlake
        ("Intel", "i915", 0x2A42, False, "2012"),  # GMA 4500
        ("NVIDIA", "nouveau", 0x2504, True, "NVK"),  # RTX 3060
        ("NVIDIA", "nouveau", 0x1C82, False, "GTX 16"),  # GTX 1050 Ti
        ("NVIDIA", "nvidia", 0x2504, True, "aparte"),
        ("VMware (virtual)", "vmwgfx", 0x0405, False, "virtual"),
        ("AMD", None, None, False, "controlador"),
    ],
)
def test_ai_acceleration_says_why(
    vendor: str, driver: str | None, device_id: int | None, accelerates: bool, words: str
) -> None:
    result, reason = ai_acceleration(vendor, driver, device_id)
    assert result is accelerates
    assert words in reason


def test_gpu_without_vulkan_does_not_count_for_the_model(tmp_path: Path) -> None:
    write(tmp_path / "proc/cpuinfo", CPUINFO)
    write(tmp_path / "proc/meminfo", MEMINFO)
    gpu(tmp_path, "0000:01:00.0", "0x1002", "0x030000", 8 * 1024**3)  # amdgpu: publica VRAM
    write(tmp_path / "sys/bus/pci/devices/0000:01:00.0/device", "0x73bf\n")
    gpu(tmp_path, "0000:02:00.0", "0x15ad", "0x030000")  # virtual
    hw = detect(tmp_path)
    assert [(g.driver, g.ai_acceleration) for g in hw.gpus] == [("amdgpu", True), (None, False)]
    assert hw.best_vram_mib == 8192
    virtual = detect(tmp_path).gpus[1]
    assert "virtual" in virtual.ai_reason
