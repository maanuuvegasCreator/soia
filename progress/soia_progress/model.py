"""Modelo del roadmap: validación de roadmap.yml y cálculo de porcentajes.

Reglas de cálculo (ver docs/pagina-progreso.md):
- Tarea: hecho = 100 %, en_curso = 50 %, pendiente = 0 %.
- Fase: media de sus tareas.
- Etapa: media de sus fases ponderada por su peso (los pesos de cada etapa suman 100).
- Proyecto: el porcentaje de la última etapa; las anteriores se enseñan aparte.
- Una fase solo está "Completada" si llega al 100 % y una persona la ha validado.
- Persona: media de las tareas de las que es responsable.
"""

from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import yaml

TASK_STATE_PERCENT: dict[str, float] = {"pendiente": 0.0, "en_curso": 50.0, "hecho": 100.0}
TOTAL_WEIGHT = 100

ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SHA_PATTERN = re.compile(r"^[0-9a-f]{7,40}$")

PROJECT_KEYS = {"nombre", "lema", "equipo"}
MEMBER_KEYS = {"nombre", "rol", "puede_validar", "rama"}
PHASE_KEYS = {"id", "nombre", "descripcion", "etapa", "peso", "validacion", "tareas"}
VALIDATION_KEYS = {"validada", "validada_por", "fecha"}
TASK_KEYS = {
    "id", "titulo", "estado", "fecha", "commit", "pr", "nota",
    "responsable", "suplente", "depende",
}  # fmt: skip
BRANCH_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
ORDINALS = ("primera", "segunda", "tercera", "cuarta", "quinta")


class RoadmapError(Exception):
    """roadmap.yml no es válido. `errors` contiene un mensaje por problema encontrado."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("\n".join(errors))
        self.errors = errors


class PhaseStatus(Enum):
    """Estado visible de una fase. El valor es el texto que se muestra en la página."""

    PENDING = "Pendiente"
    IN_PROGRESS = "En curso"
    AWAITING_TEST = "Pendiente de prueba"
    COMPLETED = "Completada"


@dataclass(frozen=True)
class TeamMember:
    name: str
    role: str | None
    can_validate: bool
    branch: str | None = None


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    state: str
    date: dt.date | None = None
    commit: str | None = None
    pr: int | None = None
    note: str | None = None
    owner: str | None = None
    backup: str | None = None
    depends: tuple[str, ...] = ()


@dataclass(frozen=True)
class Validation:
    validated: bool
    by: str | None = None
    date: dt.date | None = None


@dataclass(frozen=True)
class Phase:
    id: str
    name: str
    description: str
    weight: int
    validation: Validation
    tasks: tuple[Task, ...]
    stage: int = 1


@dataclass(frozen=True)
class Roadmap:
    name: str
    tagline: str
    team: tuple[TeamMember, ...]
    phases: tuple[Phase, ...]


# --- Cálculo ------------------------------------------------------------------


def task_percent(task: Task) -> float:
    return TASK_STATE_PERCENT[task.state]


def phase_percent(phase: Phase) -> float:
    if not phase.tasks:
        return 0.0
    return sum(task_percent(t) for t in phase.tasks) / len(phase.tasks)


def stages(roadmap: Roadmap) -> tuple[int, ...]:
    """Etapas del proyecto, en orden (1 si las fases no dicen otra cosa)."""
    return tuple(sorted({p.stage for p in roadmap.phases}))


def last_stage(roadmap: Roadmap) -> int:
    return max((p.stage for p in roadmap.phases), default=1)


def stage_name(stage: int) -> str:
    """«primera etapa», «segunda etapa»…"""
    return f"{ORDINALS[stage - 1]} etapa" if stage <= len(ORDINALS) else f"etapa {stage}"


def project_percent(roadmap: Roadmap, stage: int | None = None) -> float:
    """Progreso de una etapa (por defecto, la última). 0 si el roadmap aún no la tiene."""
    wanted = last_stage(roadmap) if stage is None else stage
    phases = [p for p in roadmap.phases if p.stage == wanted]
    total_weight = sum(p.weight for p in phases)
    if total_weight == 0:
        return 0.0
    return sum(phase_percent(p) * p.weight for p in phases) / total_weight


def tasks_of(roadmap: Roadmap, name: str) -> list[Task]:
    """Tareas de las que `name` es responsable, en el orden del roadmap."""
    return [t for p in roadmap.phases for t in p.tasks if t.owner == name]


def person_percent(roadmap: Roadmap, name: str) -> float:
    tasks = tasks_of(roadmap, name)
    if not tasks:
        return 0.0
    return sum(task_percent(t) for t in tasks) / len(tasks)


def display_percent(value: float) -> int:
    """Porcentaje entero para mostrar. Redondea hacia abajo: nunca enseña 100 % sin estarlo."""
    return min(100, max(0, math.floor(value + 1e-9)))


def phase_status(phase: Phase) -> PhaseStatus:
    percent = phase_percent(phase)
    if percent >= 100.0:
        return PhaseStatus.COMPLETED if phase.validation.validated else PhaseStatus.AWAITING_TEST
    if percent <= 0.0:
        return PhaseStatus.PENDING
    return PhaseStatus.IN_PROGRESS


def current_phase(roadmap: Roadmap) -> Phase | None:
    """La fase en la que se trabaja ahora.

    Es la primera con tareas sin terminar. Una fase al 100 % que espera su prueba
    («Pendiente de prueba») no es la actual si hay otra detrás con trabajo: así la página
    muestra lo que de verdad falta. Se mira primero la última etapa: lo que quede suelto de
    una anterior no la tapa. Si todas están al 100 %, la actual es la primera que espera su
    prueba; None si todas están completadas (validadas).
    """
    for phase in sorted(roadmap.phases, key=lambda p: -p.stage):
        if phase_percent(phase) < 100.0:
            return phase
    for phase in roadmap.phases:
        if phase_status(phase) is not PhaseStatus.COMPLETED:
            return phase
    return None


# --- Validación -----------------------------------------------------------------


def _parse_date(value: object) -> dt.date | None:
    """Acepta un date de YAML o una cadena AAAA-MM-DD. Devuelve None si no es válida."""
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        try:
            return dt.date.fromisoformat(value)
        except ValueError:
            return None
    return None


def _is_text(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _check_keys(
    obj: dict[object, object], allowed: set[str], where: str, errors: list[str]
) -> None:
    for key in obj:
        if key not in allowed:
            permitidas = ", ".join(sorted(allowed))
            errors.append(f"{where}: clave desconocida «{key}» (permitidas: {permitidas}).")


def _single_line_task_ids(text: str) -> set[str]:
    """Ids de las tareas escritas en una sola línea como `- {id: xxx, ...}`."""
    pattern = re.compile(r"^\s*-\s*\{\s*id:\s*([a-z0-9][a-z0-9-]*)\s*,.*\}\s*(#.*)?$")
    found: set[str] = set()
    for line in text.splitlines():
        match = pattern.match(line)
        if match:
            found.add(match.group(1))
    return found


def team_names(project: object) -> set[str]:
    """Nombres del equipo (vacío si el documento no tiene la forma esperada)."""
    if not isinstance(project, dict) or not isinstance(project.get("equipo"), list):
        return set()
    return {
        str(m["nombre"])
        for m in project["equipo"]
        if isinstance(m, dict) and _is_text(m.get("nombre"))
    }


def _validate_team(project: dict[object, object], errors: list[str]) -> set[str]:
    validators: set[str] = set()
    team = project.get("equipo")
    if not isinstance(team, list) or not team:
        errors.append("proyecto.equipo: debe ser una lista con al menos una persona.")
        return validators
    for i, member in enumerate(team):
        where = f"proyecto.equipo[{i}]"
        if not isinstance(member, dict):
            errors.append(f"{where}: debe ser un objeto.")
            continue
        _check_keys(member, MEMBER_KEYS, where, errors)
        if not _is_text(member.get("nombre")):
            errors.append(f"{where}.nombre: obligatorio.")
        if member.get("rol") is not None and not _is_text(member.get("rol")):
            errors.append(f"{where}.rol: debe ser texto o no estar.")
        branch = member.get("rama")
        if branch is not None and (not isinstance(branch, str) or not BRANCH_PATTERN.match(branch)):
            errors.append(f"{where}.rama: debe ser el nombre de una rama (p. ej. jorge).")
        can_validate = member.get("puede_validar", False)
        if not isinstance(can_validate, bool):
            errors.append(f"{where}.puede_validar: debe ser true o false.")
        elif can_validate and _is_text(member.get("nombre")):
            validators.add(str(member["nombre"]))
    if not validators:
        errors.append("proyecto.equipo: al menos una persona debe tener puede_validar: true.")
    return validators


def _validate_task(task: object, where: str, errors: list[str], team: set[str]) -> str | None:
    if not isinstance(task, dict):
        errors.append(f"{where}: debe ser un objeto.")
        return None
    _check_keys(task, TASK_KEYS, where, errors)
    task_id = task.get("id")
    if not isinstance(task_id, str) or not ID_PATTERN.match(task_id):
        errors.append(
            f"{where}.id: obligatorio, en minúsculas, cifras y guiones (p. ej. f1-cosign)."
        )
        task_id = None
    else:
        where = f"{where} ({task_id})"
    if not _is_text(task.get("titulo")):
        errors.append(f"{where}.titulo: obligatorio.")
    state = task.get("estado")
    if state not in TASK_STATE_PERCENT:
        permitidos = " | ".join(TASK_STATE_PERCENT)
        errors.append(f"{where}.estado: «{state}» no es válido (permitidos: {permitidos}).")
    if "fecha" in task and task["fecha"] is not None and _parse_date(task["fecha"]) is None:
        errors.append(f"{where}.fecha: debe ser una fecha AAAA-MM-DD.")
    if state == "hecho" and _parse_date(task.get("fecha")) is None:
        errors.append(f"{where}: una tarea «hecho» necesita fecha (AAAA-MM-DD).")
    commit = task.get("commit")
    if commit is not None and (not isinstance(commit, str) or not SHA_PATTERN.match(commit)):
        errors.append(f"{where}.commit: debe ser un hash de git (7 a 40 caracteres hexadecimales).")
    pr = task.get("pr")
    if pr is not None and (not isinstance(pr, int) or isinstance(pr, bool) or pr <= 0):
        errors.append(f"{where}.pr: debe ser el número del PR (entero positivo).")
    if (commit is not None or pr is not None) and state != "hecho":
        errors.append(f"{where}: commit/pr solo tienen sentido en tareas «hecho».")
    if task.get("nota") is not None and not _is_text(task.get("nota")):
        errors.append(f"{where}.nota: debe ser texto.")
    for key in ("responsable", "suplente"):
        person = task.get(key)
        if person is not None and person not in team:
            nombres = ", ".join(sorted(team))
            errors.append(f"{where}.{key}: «{person}» no está en proyecto.equipo ({nombres}).")
    if task.get("suplente") is not None and task.get("suplente") == task.get("responsable"):
        errors.append(f"{where}: el suplente no puede ser el mismo que el responsable.")
    depends = task.get("depende")
    if depends is not None and (
        not isinstance(depends, list) or not all(isinstance(d, str) for d in depends)
    ):
        errors.append(f"{where}.depende: debe ser una lista de ids de tarea, p. ej. [f2-x, f3-y].")
    return task_id


def _validate_validation(
    value: object, where: str, validators: set[str], errors: list[str]
) -> None:
    if not isinstance(value, dict):
        errors.append(
            f"{where}: obligatoria, p. ej. {{validada: false, validada_por: null, fecha: null}}."
        )
        return
    _check_keys(value, VALIDATION_KEYS, where, errors)
    validated = value.get("validada")
    if not isinstance(validated, bool):
        errors.append(f"{where}.validada: debe ser true o false.")
        return
    if validated:
        by = value.get("validada_por")
        if by not in validators:
            quien = " o ".join(sorted(validators))
            errors.append(f"{where}.validada_por: solo puede validar {quien} (está «{by}»).")
        if _parse_date(value.get("fecha")) is None:
            errors.append(f"{where}.fecha: una fase validada necesita fecha (AAAA-MM-DD).")
    elif value.get("validada_por") is not None or value.get("fecha") is not None:
        errors.append(f"{where}: si validada es false, validada_por y fecha deben ser null.")


def validate_document(data: object, text: str) -> list[str]:
    """Devuelve la lista de errores de roadmap.yml (vacía si es válido).

    `data` es el YAML ya cargado y `text` el archivo en bruto (para comprobar el formato
    de una tarea por línea).
    """
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["El documento debe ser un objeto con las claves «proyecto» y «fases»."]
    _check_keys(data, {"proyecto", "fases"}, "raíz", errors)

    project = data.get("proyecto")
    validators: set[str] = set()
    if not isinstance(project, dict):
        errors.append("proyecto: obligatorio.")
    else:
        _check_keys(project, PROJECT_KEYS, "proyecto", errors)
        for key in ("nombre", "lema"):
            if not _is_text(project.get(key)):
                errors.append(f"proyecto.{key}: obligatorio.")
        validators = _validate_team(project, errors)

    phases = data.get("fases")
    if not isinstance(phases, list) or not phases:
        errors.append("fases: debe ser una lista con al menos una fase.")
        return errors

    seen_ids: set[str] = set()
    task_ids: list[str] = []
    dependencies: list[tuple[str, str, str]] = []  # (dónde, tarea, de qué depende)
    team = team_names(project)
    weight_sums: dict[int, int] = {}
    weights_ok = True
    previous_stage = 1

    def register(identifier: str, where: str) -> None:
        if identifier in seen_ids:
            errors.append(f"{where}: el id «{identifier}» está repetido.")
        seen_ids.add(identifier)

    for i, phase in enumerate(phases):
        where = f"fases[{i}]"
        if not isinstance(phase, dict):
            errors.append(f"{where}: debe ser un objeto.")
            continue
        _check_keys(phase, PHASE_KEYS, where, errors)
        phase_id = phase.get("id")
        if not isinstance(phase_id, str) or not ID_PATTERN.match(phase_id):
            errors.append(f"{where}.id: obligatorio, en minúsculas, cifras y guiones (p. ej. f1).")
        else:
            where = f"{where} ({phase_id})"
            register(phase_id, where)
        for key in ("nombre", "descripcion"):
            if not _is_text(phase.get(key)):
                errors.append(f"{where}.{key}: obligatorio.")
        stage = phase.get("etapa", 1)
        if not isinstance(stage, int) or isinstance(stage, bool) or stage <= 0:
            errors.append(f"{where}.etapa: debe ser un entero positivo (1 si no está).")
            stage = previous_stage
        elif not previous_stage <= stage <= previous_stage + 1 or (i == 0 and stage != 1):
            errors.append(f"{where}.etapa: las etapas van en orden y sin saltos, desde la 1.")
        previous_stage = stage
        weight = phase.get("peso")
        if not isinstance(weight, int) or isinstance(weight, bool) or weight <= 0:
            errors.append(f"{where}.peso: debe ser un entero positivo.")
            weights_ok = False
        else:
            weight_sums[stage] = weight_sums.get(stage, 0) + weight
        _validate_validation(phase.get("validacion"), f"{where}.validacion", validators, errors)

        tasks = phase.get("tareas")
        if not isinstance(tasks, list) or not tasks:
            errors.append(f"{where}.tareas: debe ser una lista con al menos una tarea.")
            continue
        for j, task in enumerate(tasks):
            task_where = f"{where}.tareas[{j}]"
            task_id = _validate_task(task, task_where, errors, team)
            if task_id is not None:
                register(task_id, task_where)
                task_ids.append(task_id)
                depends = task.get("depende") if isinstance(task, dict) else None
                if isinstance(depends, list):
                    dependencies += [(task_where, task_id, str(d)) for d in depends]

    for stage, weight_sum in weight_sums.items():
        if weights_ok and weight_sum != TOTAL_WEIGHT:
            of_stage = f" de la {stage_name(stage)}" if len(weight_sums) > 1 else ""
            errors.append(
                f"fases: los pesos{of_stage} suman {weight_sum} y deben sumar {TOTAL_WEIGHT}."
            )

    known = set(task_ids)
    for where, task_id, dep in dependencies:
        if dep == task_id:
            errors.append(f"{where}.depende: una tarea no puede depender de sí misma.")
        elif dep not in known:
            errors.append(f"{where}.depende: «{dep}» no es el id de ninguna tarea.")
    errors += _cycle_errors(dependencies)

    single_line = _single_line_task_ids(text)
    for task_id in task_ids:
        if task_id not in single_line:
            errors.append(
                f"tarea «{task_id}»: escríbela en una sola línea empezando por "
                f"`- {{id: {task_id}, ...}}` (hace falta para detectar su commit)."
            )
    return errors


def _cycle_errors(dependencies: list[tuple[str, str, str]]) -> list[str]:
    """Dependencias circulares (a depende de b y b, directa o indirectamente, de a)."""
    graph: dict[str, set[str]] = {}
    for _, task_id, dep in dependencies:
        graph.setdefault(task_id, set()).add(dep)
    errors: list[str] = []
    state: dict[str, int] = {}  # 1 = visitando, 2 = terminado

    def visit(node: str, path: list[str]) -> None:
        state[node] = 1
        for nxt in sorted(graph.get(node, ())):
            if state.get(nxt) == 1:
                cycle = [*path[path.index(nxt) :], nxt] if nxt in path else [node, nxt]
                errors.append("depende: dependencia circular " + " → ".join(cycle) + ".")
            elif state.get(nxt) is None:
                visit(nxt, [*path, nxt])
        state[node] = 2

    for node in sorted(graph):
        if state.get(node) is None:
            visit(node, [node])
    return errors


def warnings_for(roadmap: Roadmap) -> list[str]:
    """Situaciones válidas pero que conviene revisar (no rompen el CI)."""
    warnings: list[str] = []
    for phase in roadmap.phases:
        if phase.validation.validated and phase_percent(phase) < 100.0:
            warnings.append(
                f"La fase {phase.id} está validada pero no está al 100 % "
                "(¿se añadieron tareas después?). Se muestra como «En curso»."
            )
    return warnings


# --- Carga --------------------------------------------------------------------------


def _optional_text(value: object) -> str | None:
    return str(value).strip() if _is_text(value) else None


def _build_roadmap(data: dict[str, object]) -> Roadmap:
    """Convierte el YAML (ya validado) en objetos tipados."""
    project = data["proyecto"]
    assert isinstance(project, dict)
    team_raw = project["equipo"]
    assert isinstance(team_raw, list)
    team = tuple(
        TeamMember(
            name=str(m["nombre"]),
            role=_optional_text(m.get("rol")),
            can_validate=bool(m.get("puede_validar", False)),
            branch=_optional_text(m.get("rama")),
        )
        for m in team_raw
    )
    phases_raw = data["fases"]
    assert isinstance(phases_raw, list)
    phases: list[Phase] = []
    for p in phases_raw:
        validation_raw = p["validacion"]
        validation = Validation(
            validated=bool(validation_raw["validada"]),
            by=_optional_text(validation_raw.get("validada_por")),
            date=_parse_date(validation_raw.get("fecha")),
        )
        tasks = tuple(
            Task(
                id=str(t["id"]),
                title=str(t["titulo"]),
                state=str(t["estado"]),
                date=_parse_date(t.get("fecha")),
                commit=_optional_text(t.get("commit")),
                pr=t.get("pr") if isinstance(t.get("pr"), int) else None,
                note=_optional_text(t.get("nota")),
                owner=_optional_text(t.get("responsable")),
                backup=_optional_text(t.get("suplente")),
                depends=tuple(str(d) for d in t.get("depende") or ()),
            )
            for t in p["tareas"]
        )
        phases.append(
            Phase(
                id=str(p["id"]),
                name=str(p["nombre"]),
                description=str(p["descripcion"]),
                weight=int(p["peso"]),
                validation=validation,
                tasks=tasks,
                stage=int(p.get("etapa", 1)),
            )
        )
    return Roadmap(
        name=str(project["nombre"]),
        tagline=str(project["lema"]),
        team=team,
        phases=tuple(phases),
    )


def parse_roadmap(text: str) -> Roadmap:
    """Valida y carga el contenido de roadmap.yml. Lanza RoadmapError si no es válido."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise RoadmapError([f"YAML no válido: {exc}"]) from exc
    errors = validate_document(data, text)
    if errors:
        raise RoadmapError(errors)
    assert isinstance(data, dict)
    return _build_roadmap(data)


def load_roadmap(path: Path) -> Roadmap:
    return parse_roadmap(path.read_text(encoding="utf-8"))
