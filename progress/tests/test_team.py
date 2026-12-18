"""Equipo: asignaciones en roadmap.yml, combinación de ramas, estado para IAs y página."""

from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import NO_VALIDATION, make_yaml

from soia_progress.branches import (
    BranchInfo,
    blockers,
    combine,
    is_ready,
    level_percents,
    load_team_view,
    next_tasks,
    people,
)
from soia_progress.estado import to_json, to_markdown
from soia_progress.model import RoadmapError, parse_roadmap, person_percent
from soia_progress.render import PageData, render_page

NOW = dt.datetime(2026, 12, 17, 10, 0, tzinfo=dt.UTC)
TEAM = (
    "    - {nombre: Manu, puede_validar: true, rama: manu}\n"
    "    - {nombre: Jorge, puede_validar: true, rama: jorge}\n"
    "    - {nombre: Ana, puede_validar: false, rama: ana}\n"
)


def plan_yaml(states: dict[str, str] | None = None, extra: str = "") -> str:
    """Plan de prueba: a (Manu) → b (Jorge, depende de a) → c (Ana, depende de b); d (Ana)."""
    st = {"a": "pendiente", "b": "pendiente", "c": "pendiente", "d": "pendiente"} | (states or {})

    def task(tid: str, owner: str, backup: str, dep: str = "") -> str:
        date = ", fecha: 2026-12-16" if st[tid] == "hecho" else ""
        depends = f", depende: [{dep}]" if dep else ""
        return (
            f"      - {{id: {tid}, titulo: Tarea {tid}, estado: {st[tid]}{date}, "
            f"responsable: {owner}, suplente: {backup}{depends}}}\n"
        )

    phase = (
        f"  - id: f1\n    nombre: Fase 1\n    descripcion: D.\n    peso: 100\n"
        f"    validacion: {NO_VALIDATION}\n    tareas:\n"
        + task("a", "Manu", "Jorge")
        + task("b", "Jorge", "Manu", "a")
        + task("c", "Ana", "Jorge", "b")
        + task("d", "Ana", "Manu")
        + extra
    )
    return make_yaml(phase, TEAM)


def info(name: str, text: str, owner: str | None = None) -> BranchInfo:
    return BranchInfo(name, f"refs/heads/{name}", parse_roadmap(text), owner=owner)


# --- Validación -------------------------------------------------------------------------


def test_assignments_are_loaded() -> None:
    roadmap = parse_roadmap(plan_yaml())
    task_b = roadmap.phases[0].tasks[1]
    assert (task_b.owner, task_b.backup, task_b.depends) == ("Jorge", "Manu", ("a",))
    assert [m.branch for m in roadmap.team] == ["manu", "jorge", "ana"]
    assert person_percent(roadmap, "Ana") == 0.0


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (
            "      - {id: e, titulo: E, estado: pendiente, responsable: Pepe}\n",
            "no está en proyecto.equipo",
        ),
        (
            "      - {id: e, titulo: E, estado: pendiente, responsable: Ana, suplente: Ana}\n",
            "el suplente no puede ser el mismo",
        ),
        ("      - {id: e, titulo: E, estado: pendiente, depende: [zz]}\n", "no es el id"),
        ("      - {id: e, titulo: E, estado: pendiente, depende: [e]}\n", "de sí misma"),
        ("      - {id: e, titulo: E, estado: pendiente, depende: a}\n", "debe ser una lista"),
    ],
)
def test_invalid_assignments_are_rejected(extra: str, message: str) -> None:
    with pytest.raises(RoadmapError) as exc:
        parse_roadmap(plan_yaml(extra=extra))
    assert any(message in e for e in exc.value.errors)


def test_dependency_cycle_is_rejected() -> None:
    text = plan_yaml().replace(
        "responsable: Manu, suplente: Jorge}", "responsable: Manu, suplente: Jorge, depende: [c]}"
    )
    with pytest.raises(RoadmapError) as exc:
        parse_roadmap(text)
    assert any("circular" in e for e in exc.value.errors)


def test_invalid_branch_name_is_rejected() -> None:
    with pytest.raises(RoadmapError) as exc:
        parse_roadmap(plan_yaml().replace("rama: ana", "rama: Ana Mal"))
    assert any(".rama:" in e for e in exc.value.errors)


# --- Combinación de ramas -----------------------------------------------------------------


def team_view(branch_states: dict[str, dict[str, str]]) -> list[BranchInfo]:
    owners = {"manu": "Manu", "jorge": "Jorge", "ana": "Ana"}
    return [info(name, plan_yaml(st), owners.get(name)) for name, st in branch_states.items()]


def test_best_state_wins_and_says_where() -> None:
    base = parse_roadmap(plan_yaml())
    infos = team_view(
        {
            "produccion": {},
            "main": {"a": "hecho"},
            "jorge": {"a": "hecho", "b": "en_curso"},
            "ana": {"d": "hecho"},
        }
    )
    view = combine(base, infos)
    by_id = view.by_id()
    assert (by_id["a"].state, by_id["a"].where) == ("hecho", "main")  # main gana a la rama
    assert (by_id["b"].state, by_id["b"].where) == ("en_curso", "jorge")
    assert by_id["b"].worked_by == ("Jorge",)
    assert (by_id["d"].state, by_id["d"].where) == ("hecho", "ana")
    assert by_id["c"].state == "pendiente"


def test_ready_blocked_and_next() -> None:
    base = parse_roadmap(plan_yaml())
    view = combine(base, team_view({"main": {"a": "hecho"}}))
    by_id = view.by_id()
    assert is_ready(by_id["b"], view) and not is_ready(by_id["c"], view)
    assert [b.id for b in blockers(by_id["c"], view)] == ["b"]
    ana = next(p for p in people(view) if p.name == "Ana")
    assert [t.id for t in next_tasks(ana, view)] == ["d"]  # c está bloqueada
    assert [t.id for t in ana.backup_of] == []
    jorge = next(p for p in people(view) if p.name == "Jorge")
    assert {t.id for t in jorge.backup_of} == {"c"}  # a ya está hecha


def test_level_percents_are_cumulative() -> None:
    base = parse_roadmap(plan_yaml())
    infos = team_view(
        {"produccion": {}, "main": {"a": "hecho"}, "ana": {"a": "hecho", "d": "hecho"}}
    )
    published, integrated, every = level_percents(combine(base, infos))
    assert (published, integrated, every) == (0.0, 25.0, 50.0)


def test_plan_comes_from_main_unless_local() -> None:
    base = parse_roadmap(plan_yaml(extra="      - {id: e, titulo: Nueva, estado: pendiente}\n"))
    infos = team_view({"main": {}})
    assert "e" not in combine(base, infos).by_id()
    assert "e" in combine(base, infos, plan_local=True).by_id()


def test_unreadable_branch_is_ignored() -> None:
    base = parse_roadmap(plan_yaml())
    broken = BranchInfo("ana", "refs/heads/ana", None, error="Su roadmap.yml no es válido.")
    view = combine(base, [*team_view({"main": {"a": "hecho"}}), broken])
    assert view.by_id()["a"].state == "hecho"


# --- Estado para IAs y página -----------------------------------------------------------


def test_estado_json_and_markdown() -> None:
    base = parse_roadmap(plan_yaml())
    view = combine(
        base, team_view({"main": {"a": "hecho"}, "jorge": {"a": "hecho", "b": "en_curso"}})
    )
    data = json.loads(to_json(view, NOW))
    assert data["version"] == 1
    tasks = {t["id"]: t for t in data["tareas"]}
    assert tasks["b"]["estado"] == "en_curso" and tasks["b"]["donde"] == "jorge"
    assert tasks["c"]["bloqueada_por"] == ["b"]
    jorge = next(p for p in data["personas"] if p["nombre"] == "Jorge")
    assert jorge["siguiente"] == ["b"] and jorge["porcentaje"] == 50
    text = to_markdown(view, NOW, person="ana")
    assert "## Ana" in text and "## Jorge" not in text and "espera a `b`" in text


def test_team_page_sections_and_csp_safety() -> None:
    base = parse_roadmap(plan_yaml())
    view = combine(
        base, team_view({"main": {"a": "hecho"}, "jorge": {"a": "hecho", "b": "en_curso"}})
    )
    html = render_page(PageData(roadmap=base, generated_at=NOW, team=view))
    for anchor in ('id="hoy"', 'id="equipo"', 'id="tablero"', 'id="ias"', 'id="persona-ana"'):
        assert anchor in html
    assert "Qué toca ahora" in html and "Seguir con" in html
    assert "style=" not in html and "<script" not in html  # la CSP lo bloquearía


# --- Con un repositorio git real -----------------------------------------------------------

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git no disponible")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@needs_git
def test_load_team_view_reads_branches(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.name", "Prueba")
    _git(tmp_path, "config", "user.email", "prueba@example.invalid")
    roadmap_file = tmp_path / "progress" / "roadmap.yml"
    roadmap_file.parent.mkdir()
    roadmap_file.write_text(plan_yaml({"a": "hecho"}), encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "plan")
    _git(tmp_path, "switch", "-q", "-c", "ana")
    roadmap_file.write_text(plan_yaml({"a": "hecho", "d": "en_curso"}), encoding="utf-8")
    _git(tmp_path, "commit", "-q", "-am", "ana empieza d")
    _git(tmp_path, "switch", "-q", "-c", "jorge", "main")
    roadmap_file.write_text("esto: [no es válido", encoding="utf-8")
    _git(tmp_path, "commit", "-q", "-am", "roto")

    base = parse_roadmap(plan_yaml())
    view = load_team_view(tmp_path, base, "progress/roadmap.yml")
    assert view.by_id()["d"].state == "en_curso" and view.by_id()["d"].where == "ana"
    ana = view.branch("ana")
    assert ana is not None and ana.ahead == 1 and ana.behind == 0
    jorge = view.branch("jorge")
    assert jorge is not None and jorge.error and "no es válido" in jorge.error
    produccion = view.branch("produccion")
    assert produccion is not None and produccion.error == "La rama no existe (todavía)."


@needs_git
def test_load_team_view_reads_topic_branches(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.name", "Prueba")
    _git(tmp_path, "config", "user.email", "prueba@example.invalid")
    roadmap_file = tmp_path / "progress" / "roadmap.yml"
    roadmap_file.parent.mkdir()
    roadmap_file.write_text(plan_yaml(), encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "plan")
    _git(tmp_path, "branch", "manu")
    _git(tmp_path, "branch", "manu-fusionada")  # sin commits propios: no aporta nada
    _git(tmp_path, "switch", "-q", "-c", "manu-docs")
    roadmap_file.write_text(plan_yaml({"a": "en_curso"}), encoding="utf-8")
    _git(tmp_path, "commit", "-q", "-am", "manu empieza a en una rama de tema")

    base = parse_roadmap(plan_yaml())
    view = load_team_view(tmp_path, base, "progress/roadmap.yml")
    a = view.by_id()["a"]
    assert a.state == "en_curso" and a.where == "manu-docs" and a.worked_by == ("Manu",)
    docs = view.branch("manu-docs")
    assert docs is not None and docs.owner == "Manu" and docs.ahead == 1
    assert view.branch("manu-fusionada") is None
