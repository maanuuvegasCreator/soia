"""Visión del equipo: el roadmap.yml de cada rama, combinado.

La página se genera desde `produccion`, pero el trabajo vive en varias ramas:

- `produccion`: lo publicado (lo que reciben los usuarios).
- `main`: lo integrado.
- La rama de cada persona (`rama:` en proyecto.equipo): lo que lleva entre manos.
- Sus ramas de tema (`<rama>-<tema>`, docs/ramas.md) con commits que main no tiene: así se
  ve también lo que una persona o su IA lleva fuera de su rama personal.

De cada rama solo se LEE su `progress/roadmap.yml` con `git show` (datos, nunca código), se
valida igual que el principal y, si no es válido, se ignora y se informa. El plan (fases,
tareas, responsables y dependencias) sale de `main`; el estado de cada tarea es el más
avanzado que tenga en cualquier rama, indicando dónde está.
"""

from __future__ import annotations

import datetime as dt
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .model import (
    TASK_STATE_PERCENT,
    Phase,
    Roadmap,
    RoadmapError,
    Task,
    last_stage,
    parse_roadmap,
    project_percent,
)

PUBLISHED = "produccion"
INTEGRATED = "main"
STATE_ORDER = {"pendiente": 0, "en_curso": 1, "hecho": 2}


@dataclass(frozen=True)
class BranchInfo:
    """Una rama leída (o el motivo de no poder leerla)."""

    name: str
    ref: str | None
    roadmap: Roadmap | None
    last_commit: dt.datetime | None = None
    ahead: int = 0  # commits que tiene y main no (trabajo sin integrar)
    behind: int = 0  # commits de main que le faltan
    error: str | None = None
    owner: str | None = None  # persona dueña de la rama, si es personal


@dataclass(frozen=True)
class TaskView:
    """Una tarea del plan con su estado combinado de todas las ramas."""

    task: Task  # tal como está en el plan (main)
    phase: Phase
    phase_index: int
    state: str  # el más avanzado en cualquier rama
    where: str  # rama donde tiene ese estado (la más consolidada si empatan)
    states: dict[str, str] = field(default_factory=dict)  # rama → estado
    worked_by: tuple[str, ...] = ()  # personas que la llevan en su rama (en curso o hecha)

    @property
    def id(self) -> str:
        return self.task.id


@dataclass(frozen=True)
class TeamView:
    plan: Roadmap  # el roadmap que manda (main, o el base si no hay main)
    plan_branch: str
    branches: tuple[BranchInfo, ...]
    tasks: tuple[TaskView, ...]

    def by_id(self) -> dict[str, TaskView]:
        return {t.id: t for t in self.tasks}

    def branch(self, name: str) -> BranchInfo | None:
        return next((b for b in self.branches if b.name == name), None)


# --- git --------------------------------------------------------------------------------


def _git(repo_dir: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_dir), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout if result.returncode == 0 else None


def resolve_ref(repo_dir: Path, branch: str) -> str | None:
    """`origin/<rama>` si existe (así está en el CI); si no, la rama local."""
    for ref in (f"refs/remotes/origin/{branch}", f"refs/heads/{branch}"):
        if _git(repo_dir, "rev-parse", "--verify", "--quiet", ref) is not None:
            return ref
    return None


def topic_branches(repo_dir: Path, branch: str) -> list[str]:
    """Ramas de tema de una persona (`<rama>-<tema>`), remotas o locales, sin repetir."""
    out = _git(
        repo_dir,
        "for-each-ref",
        "--format=%(refname)",
        f"refs/remotes/origin/{branch}-*",
        f"refs/heads/{branch}-*",
    )
    names: set[str] = set()
    for line in (out or "").splitlines():
        for prefix in ("refs/remotes/origin/", "refs/heads/"):
            if line.startswith(prefix):
                names.add(line.removeprefix(prefix))
    return sorted(names)


def read_branch(
    repo_dir: Path,
    branch: str,
    roadmap_rel: str,
    main_ref: str | None,
    owner: str | None = None,
) -> BranchInfo:
    ref = resolve_ref(repo_dir, branch)
    if ref is None:
        return BranchInfo(branch, None, None, error="La rama no existe (todavía).", owner=owner)
    text = _git(repo_dir, "show", f"{ref}:{roadmap_rel}")
    last = _git(repo_dir, "log", "-1", "--format=%cI", ref)
    last_commit = dt.datetime.fromisoformat(last.strip()) if last and last.strip() else None
    ahead = behind = 0
    if main_ref is not None and ref != main_ref:
        counts = _git(repo_dir, "rev-list", "--left-right", "--count", f"{ref}...{main_ref}")
        if counts:
            left, right = counts.split()
            ahead, behind = int(left), int(right)
    if text is None:
        return BranchInfo(
            branch, ref, None, last_commit, ahead, behind, "No tiene roadmap.yml.", owner
        )
    try:
        roadmap = parse_roadmap(text)
    except RoadmapError as exc:
        first = exc.errors[0] if exc.errors else "no es válido"
        error = f"Su roadmap.yml no es válido ({first}); no se tiene en cuenta."
        return BranchInfo(branch, ref, None, last_commit, ahead, behind, error, owner)
    return BranchInfo(branch, ref, roadmap, last_commit, ahead, behind, None, owner)


# --- Combinación ---------------------------------------------------------------------------


def _rank(branch: str) -> int:
    """Para desempatar: lo publicado manda sobre lo integrado, y eso sobre las ramas."""
    return {PUBLISHED: 0, INTEGRATED: 1}.get(branch, 2)


def combine(base: Roadmap, branches: list[BranchInfo], plan_local: bool = False) -> TeamView:
    """Combina el plan (main, o `base`) con el estado de todas las ramas legibles.

    `plan_local=True` toma el plan del roadmap.yml local (`base`) aunque exista main: sirve
    para previsualizar cambios del plan antes de subirlos.
    """
    readable = [b for b in branches if b.roadmap is not None]
    main = next((b for b in readable if b.name == INTEGRATED), None)
    if main and main.roadmap and not plan_local:
        plan, plan_branch = main.roadmap, INTEGRATED
    else:
        plan, plan_branch = base, "local" if plan_local else "base"
    owners = {b.name: b.owner for b in branches}

    per_task: dict[str, dict[str, str]] = {}
    for info in readable:
        assert info.roadmap is not None
        for phase in info.roadmap.phases:
            for task in phase.tasks:
                per_task.setdefault(task.id, {})[info.name] = task.state

    views: list[TaskView] = []
    for index, phase in enumerate(plan.phases):
        for task in phase.tasks:
            states = per_task.get(task.id, {})
            if not states:
                states = {plan_branch: task.state}
            best_state = max(states.values(), key=lambda s: STATE_ORDER[s])
            candidates = sorted((b for b, s in states.items() if s == best_state), key=_rank)
            worked = tuple(
                sorted(
                    {
                        owner
                        for b, s in states.items()
                        if s != "pendiente" and (owner := owners.get(b)) is not None
                    }
                )
            )
            views.append(
                TaskView(
                    task=task,
                    phase=phase,
                    phase_index=index,
                    state=best_state,
                    where=candidates[0],
                    states=dict(states),
                    worked_by=worked,
                )
            )
    return TeamView(plan, plan_branch, tuple(branches), tuple(views))


def load_team_view(
    repo_dir: Path, base: Roadmap, roadmap_rel: str, plan_local: bool = False
) -> TeamView:
    """Lee produccion, main, la rama de cada persona y sus ramas de tema, y las combina."""
    main_ref = resolve_ref(repo_dir, INTEGRATED)
    names: list[tuple[str, str | None]] = [(PUBLISHED, None), (INTEGRATED, None)]
    for member in base.team:
        if member.branch and member.branch not in {n for n, _ in names}:
            names.append((member.branch, member.name))
    infos = [read_branch(repo_dir, name, roadmap_rel, main_ref, owner) for name, owner in names]
    view = combine(base, infos, plan_local)
    # Si main añade personas con rama que el base no conoce, se leen también.
    known = {n for n, _ in names}
    extra = [(m.branch, m.name) for m in view.plan.team if m.branch and m.branch not in known]
    if extra:
        infos += [
            read_branch(repo_dir, name, roadmap_rel, main_ref, owner) for name, owner in extra
        ]
        view = combine(base, infos, plan_local)
    # Ramas de tema: solo las que tienen trabajo sin integrar (las fusionadas no aportan nada).
    known |= {n for n, _ in extra}
    topics = [
        info
        for member in view.plan.team
        if member.branch
        for name in topic_branches(repo_dir, member.branch)
        if name not in known
        and (info := read_branch(repo_dir, name, roadmap_rel, main_ref, member.name)).ahead
    ]
    if topics:
        infos += topics
        view = combine(base, infos, plan_local)
    return view


# --- Cálculos sobre la vista --------------------------------------------------------------


def view_percent(view: TeamView) -> float:
    """Progreso de la última etapa contando el trabajo de todas las ramas."""
    best = {t.id: t.state for t in view.tasks}
    phases = [p for p in view.plan.phases if p.stage == last_stage(view.plan)]
    total_weight = sum(p.weight for p in phases)
    if total_weight == 0:
        return 0.0
    acc = 0.0
    for phase in phases:
        if phase.tasks:
            values = [TASK_STATE_PERCENT[best[t.id]] for t in phase.tasks]
            acc += sum(values) / len(values) * phase.weight
    return acc / total_weight


def level_percents(view: TeamView) -> tuple[float, float, float]:
    """(publicado, integrado, con ramas) de la última etapa: cada uno incluye al anterior."""
    stage = last_stage(view.plan)
    published = view.branch(PUBLISHED)
    integrated = view.branch(INTEGRATED)
    pub = project_percent(published.roadmap, stage) if published and published.roadmap else 0.0
    integ = project_percent(integrated.roadmap, stage) if integrated and integrated.roadmap else pub
    every = view_percent(view)
    integ = max(integ, pub)
    return pub, integ, max(every, integ)


def is_ready(task: TaskView, view: TeamView) -> bool:
    """Se puede empezar: todas sus dependencias están hechas (en alguna rama)."""
    by_id = view.by_id()
    return all(by_id[d].state == "hecho" for d in task.task.depends if d in by_id)


def blockers(task: TaskView, view: TeamView) -> list[TaskView]:
    by_id = view.by_id()
    return [by_id[d] for d in task.task.depends if d in by_id and by_id[d].state != "hecho"]


@dataclass(frozen=True)
class PersonView:
    name: str
    role: str | None
    branch: str | None
    can_validate: bool
    tasks: tuple[TaskView, ...]
    backup_of: tuple[TaskView, ...]  # tareas sin terminar en las que es suplente

    @property
    def percent(self) -> float:
        if not self.tasks:
            return 0.0
        return sum(TASK_STATE_PERCENT[t.state] for t in self.tasks) / len(self.tasks)

    def count(self, state: str) -> int:
        return sum(1 for t in self.tasks if t.state == state)


def people(view: TeamView) -> list[PersonView]:
    result = []
    for member in view.plan.team:
        own = tuple(t for t in view.tasks if t.task.owner == member.name)
        backup = tuple(t for t in view.tasks if t.task.backup == member.name and t.state != "hecho")
        result.append(
            PersonView(member.name, member.role, member.branch, member.can_validate, own, backup)
        )
    return result


def next_tasks(person: PersonView, view: TeamView, limit: int = 3) -> list[TaskView]:
    """Lo siguiente: primero lo que ya tiene en curso; después lo que puede empezar."""
    ongoing = [t for t in person.tasks if t.state == "en_curso"]
    ready = [t for t in person.tasks if t.state == "pendiente" and is_ready(t, view)]
    return (ongoing + ready)[:limit]


def where_label(branch: str, view: TeamView) -> str:
    if branch == PUBLISHED:
        return "publicado"
    if branch == INTEGRATED:
        return "integrado en main"
    info = view.branch(branch)
    if info and info.owner:
        return f"en la rama de {info.owner}"
    return f"en la rama {branch}"
