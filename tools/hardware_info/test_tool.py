"""Pruebas de hardware_info."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from soia_core.catalog import load_catalog

TOOLS = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(sys.platform == "win32", reason="lee /proc y /sys (Linux)")
def test_hardware_info_returns_summary_without_identifiers() -> None:
    tool = load_catalog(TOOLS).get("hardware_info")
    assert tool is not None and tool.manifest.permission.value == "leer"
    outcome = tool.apply({}, tool.plan({}))
    assert outcome.undo_data is None
    assert outcome.result["hilos"] and "ram_total_mib" in outcome.result
    assert outcome.brief and "Memoria RAM" in outcome.brief
    text = str(outcome.result).lower() + outcome.brief.lower()
    assert "serial" not in text and "mac" not in text
