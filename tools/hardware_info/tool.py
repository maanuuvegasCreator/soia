"""Herramienta de hardware (f3-herramienta-hardware): solo lectura, sin identificadores."""

from __future__ import annotations

from collections.abc import Mapping

from soia_core.hardware import Hardware, detect
from soia_core.tool import Outcome, Plan, size_text


def brief(hw: Hardware) -> str:
    """Lo mismo, como se le cuenta al modelo."""
    kinds = {True: "integrada", False: "dedicada", None: ""}
    lines = [
        f"{'Portátil' if hw.laptop else 'Ordenador de sobremesa'}.",
        f"Procesador: {hw.cpu.model} ({hw.cpu.physical_cores} núcleos, "
        f"{hw.cpu.logical_cores} hilos).",
        f"Memoria RAM: {size_text(hw.ram_mib)}.",
    ]
    for gpu in hw.gpus:
        memory = f" con {size_text(gpu.vram_mib)}" if gpu.vram_mib else ""
        kind = " ".join(x for x in (gpu.vendor, kinds[gpu.integrated]) if x)
        speeds = "acelera la IA" if gpu.ai_acceleration else "no acelera la IA"
        lines.append(f"Gráfica: {kind}{memory} ({speeds}).")
    if hw.disk_free_mib is not None:
        lines.append(f"Disco: {size_text(hw.disk_free_mib)} libres.")
    return " ".join(lines)


def plan(args: Mapping[str, object]) -> Plan:
    return Plan(summary="Consultar el hardware del equipo.")


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    hw = detect()
    gpus = [
        {
            "fabricante": g.vendor,
            "tipo": {True: "integrada", False: "dedicada", None: "desconocido"}[g.integrated],
            "vram_mib": g.vram_mib,
            "acelera_la_ia": g.ai_acceleration,
            "motivo": g.ai_reason,
        }
        for g in hw.gpus
    ]
    return Outcome(
        result={
            "procesador": hw.cpu.model,
            "nucleos": hw.cpu.physical_cores,
            "hilos": hw.cpu.logical_cores,
            "ram_total_mib": hw.ram_mib,
            "ram_disponible_mib": hw.ram_available_mib,
            "graficas": gpus,
            "disco_libre_mib": hw.disk_free_mib,
            "portatil": hw.laptop,
        },
        brief=brief(hw),
    )


def undo(undo_data: Mapping[str, object]) -> None:
    return None
