"""Herramienta de rendimiento (f3-herramienta-rendimiento): solo lectura.

Lee /proc dos veces separadas por un instante para medir el uso de CPU de cada proceso. De
cada proceso solo se devuelve su NOMBRE (comm), nunca su línea de órdenes, que puede llevar
rutas, documentos o datos personales.
"""

from __future__ import annotations

import os
import time
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path

from soia_core.tool import Outcome, Plan

SAMPLE_SECONDS = 0.5


def _cpu_total(proc: Path) -> int:
    fields = (proc / "stat").read_text(encoding="utf-8").splitlines()[0].split()[1:]
    return sum(int(x) for x in fields)


def _processes(proc: Path) -> dict[int, tuple[str, int, int]]:
    """pid → (nombre, ticks de CPU, memoria residente en KiB)."""
    result = {}
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text(encoding="utf-8")
            status = (entry / "status").read_text(encoding="utf-8")
        except OSError:
            continue  # el proceso terminó entre medias
        name = stat[stat.index("(") + 1 : stat.rindex(")")]
        rest = stat[stat.rindex(")") + 2 :].split()
        ticks = int(rest[11]) + int(rest[12])  # utime + stime
        rss = next(
            (int(line.split()[1]) for line in status.splitlines() if line.startswith("VmRSS:")), 0
        )
        result[int(entry.name)] = (name, ticks, rss)
    return result


def _meminfo(proc: Path) -> dict[str, int]:
    values = {}
    for line in (proc / "meminfo").read_text(encoding="utf-8").splitlines():
        key, _, rest = line.partition(":")
        number = rest.strip().split(" ")[0]
        if number.isdigit():
            values[key] = int(number) // 1024
    return values


# Procesos de la propia IA: se marcan para que el asistente no los confunda con la causa
# de un problema sin explicar qué son (la memoria del modelo se libera sola sin uso).
OWN = {
    "llama-server": (
        "es la propia IA del asistente mientras responde: no hay que cerrarla, libera la "
        "memoria sola tras 10 minutos sin uso; si molesta, se puede apagar la IA desde el "
        "menú del Asistente"
    ),
    "soia-ia-proxyd": "es parte de la IA del asistente; apenas consume",
}


def _entry(name: str, key: str, value: object) -> dict[str, object]:
    entry: dict[str, object] = {"programa": name, key: value}
    if name in OWN:
        entry["nota"] = OWN[name]
    return entry


def measure(
    proc: Path = Path("/proc"), top: int = 5, sample: float = SAMPLE_SECONDS
) -> dict[str, object]:
    cpus = os.cpu_count() or 1
    total1, procs1 = _cpu_total(proc), _processes(proc)
    time.sleep(sample)
    total2, procs2 = _cpu_total(proc), _processes(proc)
    elapsed = max(1, total2 - total1)  # ticks de todas las CPU
    cpu_by_name: dict[str, float] = defaultdict(float)
    mem_by_name: dict[str, int] = defaultdict(int)
    for pid, (name, ticks, rss) in procs2.items():
        before = procs1.get(pid)
        if before is not None:
            cpu_by_name[name] += 100.0 * cpus * (ticks - before[1]) / elapsed
        mem_by_name[name] += rss
    mem = _meminfo(proc)
    load = (proc / "loadavg").read_text(encoding="utf-8").split()[:3]
    return {
        "nucleos": cpus,
        "carga_media_1_5_15_min": [float(x) for x in load],
        "memoria_total_mib": mem.get("MemTotal", 0),
        "memoria_disponible_mib": mem.get("MemAvailable", 0),
        "swap_usada_mib": mem.get("SwapTotal", 0) - mem.get("SwapFree", 0),
        "mas_cpu": [
            _entry(n, "cpu_por_ciento", round(v, 1))
            for n, v in sorted(cpu_by_name.items(), key=lambda x: -x[1])[:top]
        ],
        "mas_memoria": [
            _entry(n, "memoria_mib", v // 1024)
            for n, v in sorted(mem_by_name.items(), key=lambda x: -x[1])[:top]
        ],
    }


def plan(args: Mapping[str, object]) -> Plan:
    return Plan(summary="Medir el uso del procesador y de la memoria.")


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    top = args.get("cuantos", 5)
    return Outcome(result=measure(top=top if isinstance(top, int) else 5))


def undo(undo_data: Mapping[str, object]) -> None:
    return None
