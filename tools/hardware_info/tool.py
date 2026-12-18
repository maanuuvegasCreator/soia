"""Herramienta de hardware (f3-herramienta-hardware): solo lectura, sin identificadores."""

from __future__ import annotations

from collections.abc import Mapping

from soia_core.hardware import detect
from soia_core.tool import Outcome, Plan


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
        }
    )


def undo(undo_data: Mapping[str, object]) -> None:
    return None
