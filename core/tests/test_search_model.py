"""Modelo de la búsqueda de documentos (f6-busqueda-semantica): catálogo y selector."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from soia_core.__main__ import main
from soia_core.hardware import Cpu, Hardware
from soia_core.search_model import (
    SearchModelError,
    choose,
    installed,
    load_search_tiers,
    select_search,
)

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "image/system_files/usr/share/soia/busqueda.toml"
CPU = Cpu("x", "x86_64", 8, 4, ("avx2",))


def hw(ram_gib: float, disk_gib: float | None = 100) -> Hardware:
    disk = None if disk_gib is None else int(disk_gib * 1024)
    return Hardware(CPU, int(ram_gib * 1024), int(ram_gib * 1024), (), disk, False)


def test_catalog_is_valid() -> None:
    (tier,) = load_search_tiers(CATALOG)
    assert tier.id == "basico" and tier.license == "Apache-2.0"
    assert tier.source == "https://huggingface.co/nomic-ai/nomic-embed-text-v2-moe-GGUF"
    assert len(tier.revision) == 40 and tier.file_name.endswith(".gguf")
    assert tier.size_mib == 488 and not tier.gpu_only


def test_fits_in_a_quarter_of_the_ram() -> None:
    tiers = load_search_tiers(CATALOG)
    assert select_search(hw(4), tiers).tier is not None  # 1024 MiB ≥ 700
    small = select_search(hw(2), tiers)
    assert small.tier is None and "No cabe" in small.reason


def test_needs_disk_unless_downloaded() -> None:
    tiers = load_search_tiers(CATALOG)
    full = select_search(hw(8, disk_gib=1), tiers)
    assert full.tier is None and "disco" in full.reason
    assert select_search(hw(8, disk_gib=1), tiers, frozenset({"basico"})).tier is not None


def test_downloader_fields() -> None:
    data = choose(hw(8), CATALOG, Path("/nonexistent")).to_dict()
    assert data["nivel"] == "basico"
    assert data["archivos"] == {
        "modelo": {
            "sha256": "06e7a7e594a26985523c18383aba4aad39fe6e14f08ffc6ab5b554e1ccdc3cff",
            "tamano": 512225120,
        }
    }
    assert data["tamano_mib"] == 488 and "Nomic AI" in str(data["atribucion"])
    empty = select_search(hw(1), load_search_tiers(CATALOG)).to_dict()
    assert empty["nivel"] is None and empty["archivos"] is None


@pytest.mark.parametrize(
    "text",
    [
        "",
        '[[nivel]]\nid = "basico"\n',
        '[[nivel]]\nid = "a b"\nnombre = "x"\nmemoria_mib = 1\norigen = "o"\nrevision = "r"\n'
        'archivo = "m.gguf"\nlicencia = "l"\natribucion = "a"\n'
        'modelo = { tamano = 1, sha256 = "' + "0" * 64 + '" }\n',
        '[[nivel]]\nid = "x"\nnombre = "x"\nmemoria_mib = 1\norigen = "o"\nrevision = "r"\n'
        'archivo = "m.gguf"\nlicencia = "l"\natribucion = "a"\n'
        'modelo = { tamano = 1, sha256 = "corto" }\n',
    ],
)
def test_bad_catalog(tmp_path: Path, text: str) -> None:
    bad = tmp_path / "busqueda.toml"
    bad.write_text(text, encoding="utf-8")
    with pytest.raises(SearchModelError):
        load_search_tiers(bad)


def test_installed_follows_the_active_link(tmp_path: Path) -> None:
    assert not installed(tmp_path)
    (tmp_path / "actual").mkdir()
    (tmp_path / "actual" / "modelo.gguf").write_bytes(b"GGUF")
    assert installed(tmp_path)


def test_cli_prints_the_selection(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["busqueda", "modelo", "--catalogo", str(CATALOG)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert set(data) >= {"nivel", "motivo", "archivos", "tamano_mib", "atribucion"}


def test_cli_bad_catalog(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["busqueda", "modelo", "--catalogo", str(tmp_path / "no.toml")]) == 1
    assert "ERROR" in capsys.readouterr().err
