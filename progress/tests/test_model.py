"""Pruebas del cálculo de porcentajes, estados de fase y validación de roadmap.yml."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import make_yaml, phase

from soia_progress.model import (
    PhaseStatus,
    RoadmapError,
    current_phase,
    display_percent,
    load_roadmap,
    parse_roadmap,
    phase_percent,
    phase_status,
    project_percent,
    stages,
    warnings_for,
)

VALIDATED_BY_MANU = "{validada: true, validada_por: Manu, fecha: 2026-12-20}"
REAL_ROADMAP = Path(__file__).resolve().parents[1] / "roadmap.yml"


def errors_of(text: str) -> list[str]:
    with pytest.raises(RoadmapError) as info:
        parse_roadmap(text)
    return info.value.errors


# --- Cálculo ---------------------------------------------------------------------


def test_task_weights_hecho_en_curso_pendiente() -> None:
    roadmap = parse_roadmap(
        make_yaml(phase("a", 100, ["a1:hecho", "a2:en_curso", "a3:pendiente", "a4:pendiente"]))
    )
    # (100 + 50 + 0 + 0) / 4
    assert phase_percent(roadmap.phases[0]) == pytest.approx(37.5)


def test_project_is_weighted_mean_of_phases() -> None:
    roadmap = parse_roadmap(
        make_yaml(
            phase("a", 20, ["a1:hecho"])  # 100 %
            + phase("b", 30, ["b1:en_curso"])  # 50 %
            + phase("c", 50, ["c1:pendiente"])  # 0 %
        )
    )
    # 100*0.2 + 50*0.3 + 0*0.5 = 35
    assert project_percent(roadmap) == pytest.approx(35.0)


def test_weight_changes_total_not_task_count() -> None:
    # Una fase con muchas tareas no pesa más que otra con pocas: solo cuenta el peso.
    roadmap = parse_roadmap(
        make_yaml(
            phase("a", 50, ["a1:hecho"]) + phase("b", 50, [f"b{i}:pendiente" for i in range(10)])
        )
    )
    assert project_percent(roadmap) == pytest.approx(50.0)


def test_real_roadmap_percentages() -> None:
    roadmap = load_roadmap(REAL_ROADMAP)
    for stage in stages(roadmap):
        expected = (
            sum(
                sum({"hecho": 100, "en_curso": 50, "pendiente": 0}[t.state] for t in p.tasks)
                / len(p.tasks)
                * p.weight
                for p in roadmap.phases
                if p.stage == stage
            )
            / 100
        )
        assert project_percent(roadmap, stage) == pytest.approx(expected)


def test_each_stage_has_its_own_percentage() -> None:
    roadmap = parse_roadmap(
        make_yaml(
            phase("a", 100, ["a1:hecho", "a2:en_curso"])
            + phase("b", 60, ["b1:hecho"], stage=2)
            + phase("c", 40, ["c1:pendiente"], stage=2)
        )
    )
    assert stages(roadmap) == (1, 2)
    assert project_percent(roadmap, 1) == pytest.approx(75.0)
    assert project_percent(roadmap) == pytest.approx(60.0)  # la última
    assert project_percent(roadmap, 3) == 0.0
    current = current_phase(roadmap)
    assert current is not None and current.id == "c"  # lo suelto de la primera no la tapa


@pytest.mark.parametrize(
    ("phases", "message"),
    [
        ([("a", 100, 1), ("b", 90, 2)], "los pesos de la segunda etapa suman 90"),
        ([("a", 100, 2)], "desde la 1"),
        ([("a", 100, 1), ("b", 100, 3)], "sin saltos"),
        ([("a", 100, 0)], "entero positivo"),
    ],
)
def test_wrong_stages_are_rejected(phases: list[tuple[str, int, int]], message: str) -> None:
    text = make_yaml("".join(phase(p, w, [f"{p}1:hecho"], stage=s) for p, w, s in phases))
    with pytest.raises(RoadmapError) as excinfo:
        parse_roadmap(text)
    assert any(message in e for e in excinfo.value.errors)


@pytest.mark.parametrize(
    ("value", "shown"),
    [(0.0, 0), (4.94, 4), (99.9, 99), (99.999999, 99), (100.0, 100), (33.333333333, 33)],
)
def test_display_percent_never_rounds_up_to_100(value: float, shown: int) -> None:
    assert display_percent(value) == shown


# --- Estados de fase ------------------------------------------------------------


def test_phase_status_pending_in_progress() -> None:
    roadmap = parse_roadmap(
        make_yaml(phase("a", 50, ["a1:pendiente"]) + phase("b", 50, ["b1:en_curso"]))
    )
    assert phase_status(roadmap.phases[0]) is PhaseStatus.PENDING
    assert phase_status(roadmap.phases[1]) is PhaseStatus.IN_PROGRESS


def test_phase_at_100_without_validation_is_awaiting_test() -> None:
    roadmap = parse_roadmap(make_yaml(phase("a", 100, ["a1:hecho", "a2:hecho"])))
    assert phase_status(roadmap.phases[0]) is PhaseStatus.AWAITING_TEST
    assert phase_status(roadmap.phases[0]).value == "Pendiente de prueba"


def test_phase_at_100_and_validated_is_completed() -> None:
    roadmap = parse_roadmap(make_yaml(phase("a", 100, ["a1:hecho"], VALIDATED_BY_MANU)))
    assert phase_status(roadmap.phases[0]) is PhaseStatus.COMPLETED


def test_validated_but_unfinished_phase_is_in_progress_with_warning() -> None:
    roadmap = parse_roadmap(
        make_yaml(phase("a", 100, ["a1:hecho", "a2:pendiente"], VALIDATED_BY_MANU))
    )
    assert phase_status(roadmap.phases[0]) is PhaseStatus.IN_PROGRESS
    assert len(warnings_for(roadmap)) == 1


def test_current_phase_is_first_with_unfinished_tasks() -> None:
    roadmap = parse_roadmap(
        make_yaml(
            phase("a", 30, ["a1:hecho"], VALIDATED_BY_MANU)
            + phase("b", 30, ["b1:hecho"])  # al 100 % sin validar: espera su prueba
            + phase("c", 40, ["c1:en_curso", "c2:pendiente"])
        )
    )
    # La fase que espera su prueba no tapa el trabajo de la siguiente.
    current = current_phase(roadmap)
    assert current is not None and current.id == "c"


def test_current_phase_awaiting_test_when_all_at_100() -> None:
    roadmap = parse_roadmap(
        make_yaml(
            phase("a", 30, ["a1:hecho"], VALIDATED_BY_MANU)
            + phase("b", 30, ["b1:hecho"])  # al 100 % sin validar
            + phase("c", 40, ["c1:hecho"])  # al 100 % sin validar
        )
    )
    current = current_phase(roadmap)
    assert current is not None and current.id == "b"


def test_current_phase_none_when_all_completed() -> None:
    roadmap = parse_roadmap(make_yaml(phase("a", 100, ["a1:hecho"], VALIDATED_BY_MANU)))
    assert current_phase(roadmap) is None


# --- Validación --------------------------------------------------------------


def test_real_roadmap_is_valid() -> None:
    load_roadmap(REAL_ROADMAP)


def test_real_roadmap_has_no_validated_phase_without_a_person() -> None:
    for p in load_roadmap(REAL_ROADMAP).phases:
        if p.validation.validated:
            assert p.validation.by in {"Manu", "Jorge"}


def test_weights_must_sum_100() -> None:
    errors = errors_of(make_yaml(phase("a", 40, ["a1:hecho"]) + phase("b", 40, ["b1:hecho"])))
    assert any("suman 80" in e for e in errors)


def test_invalid_task_state() -> None:
    errors = errors_of(make_yaml(phase("a", 100, ["a1:terminado"])))
    assert any("«terminado» no es válido" in e for e in errors)


def test_duplicate_ids_across_phases_and_tasks() -> None:
    errors = errors_of(
        make_yaml(phase("a", 50, ["x1:pendiente"]) + phase("b", 50, ["x1:pendiente"]))
    )
    assert any("«x1» está repetido" in e for e in errors)
    errors = errors_of(make_yaml(phase("a", 50, ["a:pendiente"]) + phase("b", 50, ["b1:hecho"])))
    assert any("«a» está repetido" in e for e in errors)


def test_done_task_requires_date() -> None:
    text = make_yaml(phase("a", 100, ["a1:pendiente"])).replace(
        "estado: pendiente", "estado: hecho"
    )
    assert any("necesita fecha" in e for e in errors_of(text))


def test_only_team_validators_can_validate() -> None:
    text = make_yaml(
        phase("a", 100, ["a1:hecho"], "{validada: true, validada_por: Claude, fecha: 2026-12-20}")
    )
    assert any("solo puede validar Jorge o Manu" in e for e in errors_of(text))


def test_validated_phase_requires_date() -> None:
    text = make_yaml(
        phase("a", 100, ["a1:hecho"], "{validada: true, validada_por: Jorge, fecha: null}")
    )
    assert any("necesita fecha" in e for e in errors_of(text))


def test_unknown_keys_are_rejected() -> None:
    text = make_yaml(phase("a", 100, ["a1:pendiente"])).replace(
        "estado: pendiente", "estado: pendiente, estdo: hecho"
    )
    assert any("clave desconocida «estdo»" in e for e in errors_of(text))


def test_commit_must_be_hex_and_only_on_done_tasks() -> None:
    bad_hash = make_yaml(phase("a", 100, ["a1:hecho"])).replace(
        "fecha: 2026-12-16", "fecha: 2026-12-16, commit: zzzzzzz"
    )
    assert any("hash de git" in e for e in errors_of(bad_hash))
    not_done = make_yaml(phase("a", 100, ["a1:pendiente"])).replace(
        "estado: pendiente", "estado: pendiente, pr: 3"
    )
    assert any("solo tienen sentido" in e for e in errors_of(not_done))


def test_tasks_must_be_single_line() -> None:
    text = make_yaml(phase("a", 100, ["a1:pendiente"])).replace(
        "    - {id: a1, titulo: Tarea a1, estado: pendiente}",
        "    - id: a1\n      titulo: Tarea a1\n      estado: pendiente",
    )
    assert any("una sola línea" in e for e in errors_of(text))


def test_phase_without_tasks_is_rejected() -> None:
    text = make_yaml(
        "  - id: a\n    nombre: A\n    descripcion: D.\n    peso: 100\n"
        "    validacion: {validada: false, validada_por: null, fecha: null}\n    tareas: []\n"
    )
    assert any("al menos una tarea" in e for e in errors_of(text))


def test_broken_yaml_is_reported() -> None:
    assert any("YAML no válido" in e for e in errors_of("fases: [\n"))
