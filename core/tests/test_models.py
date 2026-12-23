"""Selector de modelo por niveles."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from soia_core.__main__ import main
from soia_core.hardware import Cpu, Gpu, Hardware
from soia_core.manifest import LEVELS
from soia_core.models import ModelCatalogError, installed_level, load_tiers, select

CATALOG = Path(__file__).resolve().parents[2] / "image/system_files/usr/share/soia/modelos.toml"
CPU = Cpu("x", "x86_64", 8, 4, ("avx2",))


def hw(ram_gib: float, vram_gib: float = 0, disk_gib: float | None = 100) -> Hardware:
    gpu = Gpu("AMD", "amdgpu", False, int(vram_gib * 1024), "0x0300", ai_acceleration=True)
    gpus = (gpu,) if vram_gib else ()
    disk = None if disk_gib is None else int(disk_gib * 1024)
    return Hardware(CPU, int(ram_gib * 1024), int(ram_gib * 1024), gpus, disk, False)


@pytest.mark.parametrize(
    ("ram", "vram", "expected"),
    [
        (3, 0, None),  # 1,8 GiB de presupuesto: ni el básico (≈2,2 GiB)
        (3.79, 0, "basico"),  # un equipo de 4 GB (3880 MiB): 2328 MiB ≥ 2274 (decisión 52)
        (4, 0, "basico"),
        (6, 0, "medio"),  # 3,6 GiB ≥ ≈3,0 GiB que necesita el 4B
        (8, 0, "medio"),
        (12, 0, "alto"),  # 7,2 GiB ≥ ≈6,1 GiB que necesita el 8B
        (16, 0, "alto"),
        (24, 0, "alto"),  # el 14B cabría en 12 GiB, pero es solo_gpu
        (64, 0, "alto"),
        (8, 8, "alto"),  # con GPU dedicada de 8 GiB manda la VRAM
        (64, 4, "medio"),  # la VRAM pequeña limita aunque haya mucha RAM
        (16, 16, "maximo"),
    ],
)
def test_selects_largest_fitting_tier(ram: float, vram: float, expected: str | None) -> None:
    tiers = load_tiers(CATALOG)
    selection = select(hw(ram, vram), tiers)
    assert (selection.tier.id if selection.tier else None) == expected, selection.reason
    assert selection.on_gpu is bool(vram)


def test_catalog_is_valid_and_ordered() -> None:
    tiers = load_tiers(CATALOG)
    assert [t.id for t in tiers] == ["basico", "medio", "alto", "maximo"]
    assert all(t.license == "Apache-2.0" and len(t.sha256) == 64 for t in tiers)
    assert [t.id for t in tiers if t.gpu_only] == ["maximo"]


def test_disk_space_and_already_downloaded() -> None:
    tiers = load_tiers(CATALOG)
    no_disk = select(hw(64, disk_gib=1), tiers)
    assert no_disk.tier is None and "disco" in no_disk.reason
    already = select(hw(64, disk_gib=1), tiers, frozenset({"Qwen3-8B-Q4_K_M.gguf"}))
    assert already.tier is not None and already.tier.id == "alto"
    unknown_disk = select(hw(8, disk_gib=None), tiers)
    assert unknown_disk.tier is not None


def test_bad_catalogs_are_rejected(tmp_path: Path) -> None:
    bad = tmp_path / "m.toml"
    bad.write_text('[[nivel]]\nid = "x"\n', encoding="utf-8")
    with pytest.raises(ModelCatalogError):
        load_tiers(bad)
    text = CATALOG.read_text(encoding="utf-8").replace("061b54da", "ZZZZZZZZ")
    bad.write_text(text, encoding="utf-8")
    with pytest.raises(ModelCatalogError):
        load_tiers(bad)


def test_cli_modelo(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["modelo", "--catalogo", str(CATALOG)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert "nivel" in data and "motivo" in data
    # Con esto dice el Asistente cuánto falta por descargar (soia-ia preparacion).
    assert (data["tamano"] is None) == (data["nivel"] is None)


def test_the_levels_a_tool_can_ask_for_are_the_ones_in_the_catalog() -> None:
    assert tuple(tier.id for tier in load_tiers(CATALOG)) == LEVELS  # del menor al mayor


def test_installed_level(monkeypatch: pytest.MonkeyPatch) -> None:
    link = Path("/var/lib/soia/modelos/actual.gguf")
    target = "Qwen3-1.7B-Q8_0.gguf"
    monkeypatch.setattr("soia_core.models.os.readlink", lambda _: target)
    assert installed_level(link, CATALOG) == "basico"
    target = "otro.gguf"  # uno puesto a mano: no se sabe de qué es capaz
    assert installed_level(link, CATALOG) is None

    def missing(_: object) -> str:
        raise FileNotFoundError

    monkeypatch.setattr("soia_core.models.os.readlink", missing)
    assert installed_level(link, CATALOG) is None  # recién instalado
