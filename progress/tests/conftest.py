"""Utilidades comunes de las pruebas."""

from __future__ import annotations

import textwrap


def make_yaml(phases: str, team: str | None = None) -> str:
    """Construye un roadmap.yml mínimo con las fases dadas (texto YAML ya indentado)."""
    team = team or (
        "    - {nombre: Manu, rol: responsable, puede_validar: true}\n"
        "    - {nombre: Jorge, puede_validar: true}\n"
    )
    header = textwrap.dedent(
        """\
        proyecto:
          nombre: "S.O.I.A."
          lema: "Sistema Operativo con IA local"
          equipo:
        """
    )
    return header + team + "fases:\n" + textwrap.dedent(phases)


NO_VALIDATION = "{validada: false, validada_por: null, fecha: null}"


def phase(
    pid: str,
    weight: int,
    tasks: list[str],
    validation: str = NO_VALIDATION,
    stage: int | None = None,
) -> str:
    """Una fase en YAML. Cada tarea es «id:estado» (las «hecho» reciben fecha)."""
    lines = [
        f"  - id: {pid}",
        f"    nombre: Fase {pid}",
        "    descripcion: Descripción.",
        f"    peso: {weight}",
        f"    validacion: {validation}",
        *([] if stage is None else [f"    etapa: {stage}"]),
        "    tareas:",
    ]
    for spec in tasks:
        tid, state = spec.split(":")
        date = ", fecha: 2026-12-16" if state == "hecho" else ""
        lines.append(f"      - {{id: {tid}, titulo: Tarea {tid}, estado: {state}{date}}}")
    return "\n".join(lines) + "\n"
