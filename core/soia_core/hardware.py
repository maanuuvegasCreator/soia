"""Detector de hardware (`f2-detector-hardware`): qué tiene el equipo, en JSON.

Lo usan el selector de modelo (qué nivel de IA cabe), los perfiles de la fase 5 y la
herramienta de hardware del agente. Solo lee `/proc` y `/sys` (biblioteca estándar, sin
ejecutar programas ni usar la red) y **no** recoge identificadores del equipo: nada de
números de serie, MAC, UUID ni nombre del equipo o del usuario.

`root` permite leer un árbol falso en las pruebas (por defecto, `/`).
"""

from __future__ import annotations

import os
import platform
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

SCHEMA_VERSION = 1
GPU_VENDORS = {
    "0x1002": "AMD",
    "0x10de": "NVIDIA",
    "0x8086": "Intel",
    "0x15ad": "VMware (virtual)",
    "0x80ee": "VirtualBox (virtual)",
    "0x1af4": "virtio (virtual)",
    "0x1234": "QEMU (virtual)",
}
# Flags de CPU que importan para llama.cpp (qué variante de CPU puede usar).
CPU_FLAGS = ("avx", "avx2", "fma", "f16c", "avx512f", "avx512bw", "avx512vl", "avx_vnni")


@dataclass(frozen=True)
class Cpu:
    model: str
    architecture: str
    logical_cores: int
    physical_cores: int
    flags: tuple[str, ...]


@dataclass(frozen=True)
class Gpu:
    vendor: str  # AMD | NVIDIA | Intel | otro
    driver: str | None
    integrated: bool | None  # None si no se puede saber
    vram_mib: int | None  # memoria dedicada, si el controlador la publica
    pci_class: str  # 0x0300 = VGA, 0x0302 = 3D
    # f5-drivers-gpu: si llama.cpp puede usarla (Vulkan) y por qué, en palabras de persona.
    ai_acceleration: bool = False
    ai_reason: str = ""


# Último id PCI de las Intel sin Vulkan (anteriores a Ivy Bridge, 2012) y primero de las
# NVIDIA con Vulkan en el controlador libre (NVK: Turing, GTX 16 / RTX 20, y posteriores).
INTEL_LAST_WITHOUT_VULKAN = 0x014F
NVIDIA_FIRST_WITH_NVK = 0x1E00
VIRTUAL_VENDORS = {"VMware (virtual)", "VirtualBox (virtual)", "virtio (virtual)", "QEMU (virtual)"}


def ai_acceleration(vendor: str, driver: str | None, device_id: int | None) -> tuple[bool, str]:
    """Si la IA (llama.cpp con Vulkan de Mesa) puede usar esta GPU y, si no, por qué.

    S.O.I.A. no trae controladores privativos (decisión 44): AMD va con RADV, Intel con ANV
    o hasvk y NVIDIA con NVK, todos de Mesa. Si no acelera, la IA va con el procesador.
    """
    if vendor in VIRTUAL_VENDORS:
        return False, "Gráfica virtual (máquina virtual): la IA usa el procesador."
    if driver is None:
        return False, "No hay ningún controlador cargado para esta gráfica."
    if driver == "amdgpu":
        return True, "AMD con Vulkan (RADV, de Mesa)."
    if driver == "radeon":
        return False, ("AMD antigua (controlador radeon, sin Vulkan): la IA usa el procesador.")
    if driver in ("i915", "xe"):
        old = device_id is not None and (
            device_id <= INTEL_LAST_WITHOUT_VULKAN or 0x2000 <= device_id < 0x3000
        )
        if old:
            return False, "Intel anterior a 2012, sin Vulkan: la IA usa el procesador."
        return True, "Intel con Vulkan (ANV, de Mesa)."
    if driver == "nouveau":
        if device_id is not None and device_id >= NVIDIA_FIRST_WITH_NVK:
            return True, "NVIDIA con Vulkan (NVK, el controlador libre de Mesa)."
        return False, (
            "NVIDIA anterior a las GTX 16 / RTX 20: el controlador libre no tiene Vulkan y "
            "S.O.I.A. no trae el de NVIDIA. La IA usa el procesador."
        )
    if driver == "nvidia":
        return True, "NVIDIA con su controlador (instalado aparte, no viene con S.O.I.A.)."
    return False, f"Controlador {driver} sin Vulkan conocido: la IA usa el procesador."


@dataclass(frozen=True)
class Hardware:
    cpu: Cpu
    ram_mib: int
    ram_available_mib: int
    gpus: tuple[Gpu, ...]
    disk_free_mib: int | None  # libre donde se guardarían los modelos (/var)
    laptop: bool
    version: int = SCHEMA_VERSION
    warnings: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @property
    def best_vram_mib(self) -> int:
        """La mayor VRAM dedicada que la IA puede usar (0 si no hay o no se sabe)."""
        return max(
            (g.vram_mib or 0 for g in self.gpus if g.integrated is False and g.ai_acceleration),
            default=0,
        )


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def detect_cpu(root: Path) -> Cpu:
    text = _read(root / "proc/cpuinfo") or ""
    model = "desconocido"
    flags: set[str] = set()
    logical = 0
    cores: set[tuple[str, str]] = set()
    physical_id = core_id = ""
    for line in text.splitlines():
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if key == "processor":
            logical += 1
        elif key == "model name" and model == "desconocido":
            model = value
        elif key == "flags" and not flags:
            flags = set(value.split())
        elif key == "physical id":
            physical_id = value
        elif key == "core id":
            core_id = value
            cores.add((physical_id, core_id))
    logical = logical or (os.cpu_count() or 1)
    return Cpu(
        model=re.sub(r"\s+", " ", model),
        architecture=platform.machine() or "desconocida",
        logical_cores=logical,
        physical_cores=len(cores) or logical,
        flags=tuple(f for f in CPU_FLAGS if f in flags),
    )


def detect_memory(root: Path) -> tuple[int, int]:
    values: dict[str, int] = {}
    for line in (_read(root / "proc/meminfo") or "").splitlines():
        key, _, rest = line.partition(":")
        number = rest.strip().split(" ")[0]
        if number.isdigit():
            values[key.strip()] = int(number) // 1024  # kB → MiB
    total = values.get("MemTotal", 0)
    return total, values.get("MemAvailable", total)


def detect_gpus(root: Path) -> list[Gpu]:
    gpus = []
    pci = root / "sys/bus/pci/devices"
    for device in sorted(pci.iterdir()) if pci.is_dir() else []:
        pci_class = (_read(device / "class") or "").strip()
        if not pci_class.startswith(("0x0300", "0x0302", "0x0380")):
            continue
        vendor_id = (_read(device / "vendor") or "").strip()
        driver_link = device / "driver"
        driver = os.path.basename(os.readlink(driver_link)) if driver_link.is_symlink() else None
        vram = None
        vram_text = _read(device / "mem_info_vram_total")  # solo lo publica amdgpu
        if vram_text and vram_text.strip().isdigit():
            vram = int(vram_text.strip()) // (1024 * 1024)
            driver = driver or "amdgpu"
        device_text = (_read(device / "device") or "").strip()
        device_id = int(device_text, 16) if re.fullmatch(r"0x[0-9a-fA-F]{4}", device_text) else None
        vendor = GPU_VENDORS.get(vendor_id, "otro")
        # Intel en el bus 00 es la gráfica integrada (las Arc dedicadas van en otro bus); las
        # AMD integradas (APU) solo reservan poca memoria propia (≤ 2 GiB); NVIDIA, dedicada.
        integrated: bool | None
        if vendor == "Intel":
            integrated = device.name.startswith("0000:00:")
        elif vendor == "AMD" and vram is not None:
            integrated = vram <= 2048
        elif vendor == "NVIDIA":
            integrated = False
        else:
            integrated = None
        accelerates, reason = ai_acceleration(vendor, driver, device_id)
        gpus.append(Gpu(vendor, driver, integrated, vram, pci_class[:6], accelerates, reason))
    return gpus


def detect_disk_free(root: Path) -> int | None:
    for candidate in (root / "var", root):
        statvfs = getattr(os, "statvfs", None)  # no existe en Windows: allí se devuelve None
        if statvfs is None:
            return None
        try:
            stats = statvfs(candidate)
        except OSError:
            continue
        return int(stats.f_bavail * stats.f_frsize // (1024 * 1024))
    return None


def detect_laptop(root: Path) -> bool:
    supplies = root / "sys/class/power_supply"
    if not supplies.is_dir():
        return False
    return any((_read(p / "type") or "").strip() == "Battery" for p in supplies.iterdir())


def detect(root: Path = Path("/")) -> Hardware:
    warnings = []
    cpu = detect_cpu(root)
    ram, available = detect_memory(root)
    if ram == 0:
        warnings.append("No se ha podido leer la memoria (/proc/meminfo).")
    gpus = detect_gpus(root)
    if any(g.vendor == "NVIDIA" and g.vram_mib is None for g in gpus):
        warnings.append("La VRAM de NVIDIA no se publica en /sys: se considera desconocida.")
    return Hardware(
        cpu=cpu,
        ram_mib=ram,
        ram_available_mib=available,
        gpus=tuple(gpus),
        disk_free_mib=detect_disk_free(root),
        laptop=detect_laptop(root),
        warnings=tuple(warnings),
    )
