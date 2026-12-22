"""Pruebas de system_load con un /proc falso."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="/proc de Linux")


def _module() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "system_load_tool", Path(__file__).with_name("tool.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _proc(root: Path, ticks: dict[int, int]) -> None:
    (root / "stat").write_text(f"cpu {sum(ticks.values()) + 1000} 0 0 0 0 0 0\n", encoding="utf-8")
    (root / "meminfo").write_text(
        "MemTotal: 8000000 kB\nMemAvailable: 4000000 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n",
        encoding="utf-8",
    )
    (root / "loadavg").write_text("1.50 1.00 0.50 2/300 1234\n", encoding="utf-8")
    names = {10: "firefox", 20: "baloo_file", 30: "kwin_wayland"}
    for pid, t in ticks.items():
        d = root / str(pid)
        d.mkdir(exist_ok=True)
        fields = ["S"] + ["0"] * 10 + [str(t), "0"] + ["0"] * 30
        (d / "stat").write_text(f"{pid} ({names[pid]}) {' '.join(fields)}\n", encoding="utf-8")
        (d / "status").write_text(
            f"Name:\t{names[pid]}\nVmRSS:\t{pid * 10240} kB\n", encoding="utf-8"
        )
        (d / "cmdline").write_text("--perfil /home/ana/secreto", encoding="utf-8")


def test_measure_ranks_processes_without_command_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _module()
    _proc(tmp_path, {10: 100, 20: 100, 30: 100})
    calls = {"n": 0}

    def fake_sleep(_: float) -> None:
        calls["n"] += 1
        _proc(tmp_path, {10: 400, 20: 150, 30: 110})

    monkeypatch.setattr(module.time, "sleep", fake_sleep)
    data = module.measure(tmp_path, top=2)
    assert calls["n"] == 1
    assert [p["programa"] for p in data["mas_cpu"]] == ["firefox", "baloo_file"]
    assert data["mas_memoria"][0]["programa"] == "kwin_wayland"
    assert data["carga_media_1_5_15_min"] == [1.5, 1.0, 0.5]
    assert "secreto" not in str(data) and "/home" not in str(data)


def test_own_ai_process_is_explained() -> None:
    module = _module()
    assert "nota" in module._entry("llama-server", "memoria_mib", 4800)
    assert "nota" not in module._entry("firefox", "memoria_mib", 900)


def test_brief_is_what_a_person_would_say() -> None:
    module = _module()
    text = module.brief(
        {
            "nucleos": 4,
            "memoria_total_mib": 7905,
            "memoria_disponible_mib": 3760,
            "swap_usada_mib": 900,
            "mas_cpu": [
                {"programa": "llama-server", "cpu_por_ciento": 300.0},
                {"programa": "firefox", "cpu_por_ciento": 200.0},
                {"programa": "kwin_wayland", "cpu_por_ciento": 2.0},
            ],
            "mas_memoria": [
                {"programa": "llama-server", "memoria_mib": 3100},
                {"programa": "firefox", "memoria_mib": 1500},
                {"programa": "sh", "memoria_mib": 3},
            ],
        }
    )
    assert "quedan libres 3,7 GB de 7,7 GB" in text and "900 MB de memoria de intercambio" in text
    assert "lo usan firefox (50 %)" in text and "kwin" not in text  # del equipo entero, sin ruido
    assert "firefox (1,5 GB)" in text and "sh (" not in text
    # Lo que gasta la propia IA se cuenta aparte: si no, aconseja «cerrar llama-server».
    assert "La IA del asistente usa 3,0 GB" in text and "llama-server" not in text
    assert "casi sin uso" in module.brief({"nucleos": 4, "mas_cpu": [], "mas_memoria": []})
