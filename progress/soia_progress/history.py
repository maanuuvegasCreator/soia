"""Evolución del progreso: el porcentaje de la última etapa en cada versión de roadmap.yml.

Se reconstruye leyendo cada versión del archivo en el historial de git, así que no hace
falta guardar nada aparte: el historial ES el registro.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from .model import Roadmap, RoadmapError, last_stage, parse_roadmap, project_percent, stages
from .sources import RoadmapSnapshot


@dataclass(frozen=True)
class HistoryPoint:
    date: dt.datetime
    sha: str
    percent: float


def progress_history(snapshots: list[RoadmapSnapshot]) -> list[HistoryPoint]:
    """Un punto por versión válida de roadmap.yml (las que no validan se omiten).

    Solo se guardan los puntos en los que el porcentaje cambia, para no repetir valores. Las
    versiones de antes de la última etapa tampoco cuentan: medían otra cosa.
    """
    versions: list[tuple[RoadmapSnapshot, Roadmap]] = []
    for snapshot in snapshots:
        try:
            versions.append((snapshot, parse_roadmap(snapshot.text)))
        except RoadmapError:
            continue
    stage = last_stage(versions[-1][1]) if versions else 1
    points: list[HistoryPoint] = []
    for snapshot, roadmap in versions:
        if stage not in stages(roadmap):
            continue
        percent = project_percent(roadmap, stage)
        if points and abs(points[-1].percent - percent) < 1e-9:
            continue
        points.append(HistoryPoint(snapshot.date, snapshot.sha, percent))
    return points


def percent_at(points: list[HistoryPoint], moment: dt.datetime) -> float:
    """Porcentaje que había en `moment` (0 si aún no había ninguna versión)."""
    value = 0.0
    for point in points:
        if point.date <= moment:
            value = point.percent
    return value
