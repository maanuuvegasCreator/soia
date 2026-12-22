"""Modelo de la búsqueda de documentos (f6-busqueda-semantica, decisiones 51 y 56).

La imagen no lo trae y nadie lo descarga por su cuenta: solo cuando la persona activa la
búsqueda (`soia-ia busqueda activar`, que deja la marca `/var/lib/soia/busqueda-activada`).
Entonces `soia-modelos` (sistema, con red; nunca el agente) baja `<repo>:busqueda-<nivel>`
con la firma verificada y comprueba el SHA256 de este catálogo
(`/usr/share/soia/busqueda.toml`). El nivel instalado es `/var/lib/soia/busqueda/actual`
→ `<nivel>/modelo.gguf`.

Aquí solo se lee el catálogo y se elige el nivel que cabe (como la voz: en CPU, la cuarta
parte de la RAM como mucho, y sitio en el disco salvo que ya esté descargado).
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from .hardware import Hardware
from .voice import MIB, VoiceError, VoiceFile, catalog_file, pick_tier

DEFAULT_CATALOG = Path("/usr/share/soia/busqueda.toml")
MODEL_DIR = Path("/var/lib/soia/busqueda")  # <nivel>/modelo.gguf y el enlace «actual»
ACTIVATED = Path("/var/lib/soia/busqueda-activada")  # la deja «soia-ia busqueda activar»
HOW_TO_ENABLE = (
    "La búsqueda de documentos no está activada en este equipo: se activa en el Asistente, "
    "en la página «Búsqueda» "
    "(o con «soia-ia busqueda activar»), que descarga su modelo después de enseñar cuánto "
    "ocupa. Hasta entonces no se lee ningún documento."
)


class SearchModelError(Exception):
    """El catálogo del modelo de búsqueda no se puede leer o está mal formado."""


@dataclass(frozen=True)
class SearchTier:
    id: str
    name: str
    memory_mib: int
    source: str
    revision: str
    file_name: str  # nombre del GGUF en el origen
    license: str
    attribution: str
    model: VoiceFile
    gpu_only: bool = False  # va siempre en CPU: lo pide el selector común

    @property
    def size_mib(self) -> int:
        return self.model.size // MIB


@dataclass(frozen=True)
class SearchSelection:
    tier: SearchTier | None
    reason: str

    def to_dict(self) -> dict[str, object]:
        """Lo que necesita el descargador y lo que la app enseña antes de bajarlo."""
        tier = self.tier
        return {
            "nivel": tier.id if tier else None,
            "modelo": tier.name if tier else None,
            "motivo": self.reason,
            "archivos": {"modelo": {"sha256": tier.model.sha256, "tamano": tier.model.size}}
            if tier
            else None,
            "tamano_mib": tier.size_mib if tier else None,
            "licencia": tier.license if tier else None,
            "atribucion": tier.attribution if tier else None,
        }


def load_search_tiers(path: Path = DEFAULT_CATALOG) -> list[SearchTier]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise SearchModelError(f"{path}: no se puede leer ({exc}).") from exc
    tiers = []
    for raw in data.get("nivel", []):
        try:
            tier_id = str(raw["id"])
            tier = SearchTier(
                id=tier_id,
                name=str(raw["nombre"]),
                memory_mib=int(raw["memoria_mib"]),
                source=str(raw["origen"]),
                revision=str(raw["revision"]),
                file_name=str(raw["archivo"]),
                license=str(raw["licencia"]),
                attribution=str(raw["atribucion"]),
                model=catalog_file(raw.get("modelo"), f"{tier_id}.modelo"),
            )
        except (KeyError, TypeError, ValueError, VoiceError) as exc:
            raise SearchModelError(f"{path}: nivel de búsqueda mal formado ({exc}).") from exc
        if not tier.id.isidentifier():
            raise SearchModelError(f"{path}: id no válido «{tier.id}».")
        tiers.append(tier)
    if not tiers:
        raise SearchModelError(f"{path}: no define ningún modelo de búsqueda.")
    if len({t.id for t in tiers}) != len(tiers):
        raise SearchModelError(f"{path}: hay niveles de búsqueda repetidos.")
    return sorted(tiers, key=lambda t: t.memory_mib)


def select_search(
    hw: Hardware, tiers: list[SearchTier], downloaded: frozenset[str] = frozenset()
) -> SearchSelection:
    """El mejor modelo de búsqueda que cabe (en CPU: no reserva VRAM)."""
    tier, reason = pick_tier(hw, tiers, 0, downloaded, "búsqueda", "los demás modelos")
    return SearchSelection(tier, reason)


def choose(
    hw: Hardware, catalog: Path = DEFAULT_CATALOG, model_dir: Path = MODEL_DIR
) -> SearchSelection:
    tiers = load_search_tiers(catalog)
    downloaded = frozenset(t.id for t in tiers if (model_dir / t.id / "modelo.gguf").is_file())
    return select_search(hw, tiers, downloaded)


def installed(model_dir: Path = MODEL_DIR) -> bool:
    """¿Hay un modelo de búsqueda activo? Sin él, el agente no lee nada."""
    return (model_dir / "actual" / "modelo.gguf").is_file()
