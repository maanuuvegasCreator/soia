"""Selector de modelo por niveles (`f2-selector-modelo`).

Con lo que dice el detector de hardware, elige el MAYOR nivel de `modelos.toml` que cabe:

- Si hay GPU dedicada con VRAM conocida, el presupuesto es su VRAM (la IA va en la GPU).
- Si no, el 60 % de la RAM (decisión 52; el resto queda para el sistema y las aplicaciones).
  Con 4 GB cabe así el nivel básico, y el modelo solo está cargado mientras se usa.
- Cada modelo necesita su tamaño más un margen del 30 % (contexto y memoria de trabajo).
- Además tiene que haber sitio en el disco (tamaño + 1 GiB), salvo que ya esté descargado.
- Los niveles `solo_gpu` (demasiado lentos en CPU para conversar) exigen GPU dedicada.

Si no cabe ninguno, no se elige modelo y la IA queda sin activar (el sistema sigue igual).
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .hardware import Hardware
from .llm import DEFAULT_MODEL_LINK

DEFAULT_CATALOG = Path("/usr/share/soia/modelos.toml")
OVERHEAD = 1.3  # memoria que necesita = tamaño del modelo por 1,3
DISK_MARGIN_MIB = 1024
CPU_SHARE = 0.6  # parte de la RAM para el modelo si va en la CPU (decisión 52)
MIB = 1024 * 1024


class ModelCatalogError(Exception):
    pass


@dataclass(frozen=True)
class Tier:
    id: str
    name: str
    file: str
    size: int  # bytes
    sha256: str
    source: str
    license: str
    gpu_only: bool = False

    @property
    def needed_mib(self) -> int:
        return int(self.size * OVERHEAD / MIB)

    @property
    def size_mib(self) -> int:
        return self.size // MIB


@dataclass(frozen=True)
class Selection:
    tier: Tier | None
    budget_mib: int
    on_gpu: bool
    reason: str

    def to_dict(self) -> dict[str, object]:
        return {
            "nivel": self.tier.id if self.tier else None,
            "modelo": self.tier.name if self.tier else None,
            "archivo": self.tier.file if self.tier else None,
            "sha256": self.tier.sha256 if self.tier else None,
            "tamano": self.tier.size if self.tier else None,
            "presupuesto_mib": self.budget_mib,
            "en_gpu": self.on_gpu,
            "motivo": self.reason,
        }


def load_tiers(path: Path = DEFAULT_CATALOG) -> list[Tier]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ModelCatalogError(f"{path}: no se puede leer ({exc}).") from exc
    tiers = []
    for raw in data.get("nivel", []):
        try:
            tier = Tier(
                id=str(raw["id"]),
                name=str(raw["nombre"]),
                file=str(raw["archivo"]),
                size=int(raw["tamano"]),
                sha256=str(raw["sha256"]).lower(),
                source=str(raw["origen"]),
                license=str(raw["licencia"]),
                gpu_only=raw.get("solo_gpu", False) is True,
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ModelCatalogError(f"{path}: nivel mal formado ({exc}).") from exc
        if len(tier.sha256) != 64 or any(c not in "0123456789abcdef" for c in tier.sha256):
            raise ModelCatalogError(f"{path}: SHA256 no válido en «{tier.id}».")
        if not tier.file.endswith(".gguf") or "/" in tier.file:
            raise ModelCatalogError(f"{path}: archivo no válido en «{tier.id}».")
        tiers.append(tier)
    if not tiers:
        raise ModelCatalogError(f"{path}: no define ningún nivel.")
    ids = [t.id for t in tiers]
    if len(set(ids)) != len(ids):
        raise ModelCatalogError(f"{path}: hay niveles repetidos.")
    return sorted(tiers, key=lambda t: t.size)


def installed_level(
    model_link: Path = DEFAULT_MODEL_LINK, catalog: Path = DEFAULT_CATALOG
) -> str | None:
    """El nivel del modelo que hay puesto, o None si no hay ninguno o no es de los nuestros."""
    try:
        file = Path(os.readlink(model_link)).name
        return next((tier.id for tier in load_tiers(catalog) if tier.file == file), None)
    except (OSError, ModelCatalogError):
        return None


def select(hw: Hardware, tiers: list[Tier], downloaded: frozenset[str] = frozenset()) -> Selection:
    """El mayor nivel que cabe en memoria (y en disco, si hay que descargarlo)."""
    vram = hw.best_vram_mib
    on_gpu = vram > 0
    budget = vram if on_gpu else int(hw.ram_mib * CPU_SHARE)
    where = f"{vram} MiB de VRAM dedicada" if on_gpu else f"el 60 % de {hw.ram_mib} MiB de RAM"
    fitting = [t for t in tiers if t.needed_mib <= budget and (on_gpu or not t.gpu_only)]
    for tier in sorted(fitting, key=lambda t: t.size, reverse=True):
        if tier.file in downloaded:
            return Selection(tier, budget, on_gpu, f"Cabe en {where} y ya está descargado.")
        if hw.disk_free_mib is None or hw.disk_free_mib >= tier.size_mib + DISK_MARGIN_MIB:
            return Selection(tier, budget, on_gpu, f"El mayor modelo que cabe en {where}.")
    if fitting:
        return Selection(None, budget, on_gpu, "Cabe en memoria, pero no hay espacio en el disco.")
    smallest = tiers[0]
    return Selection(
        None,
        budget,
        on_gpu,
        f"No cabe ningún modelo: el más pequeño necesita {smallest.needed_mib} MiB y hay {where}.",
    )
