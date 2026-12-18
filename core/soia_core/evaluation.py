"""Prueba de elección de herramientas (`f6-lora-local`): ¿elige bien el modelo?

Cada caso de `tools/evaluacion.toml` (en la imagen, `/usr/share/soia/tools/evaluacion.toml`)
es una petición y lo que se acepta como **primera** respuesta del modelo. Se pregunta al
modelo igual que el agente (mismo prompt del sistema, mismo JSON Schema, sin la memoria de la
persona para que el resultado no dependa de ella) y se mira qué llamaría. Un caso puede traer
su propia memoria inventada (`memoria = [...]`): así se mide si el modelo entiende las
expresiones de cada persona que guarda `remember_preference`, sin entrenar nada. **No se ejecuta
ninguna herramienta**: se puede pasar en el equipo de cualquiera sin cambiar nada.

Sirve para comparar modelos (niveles, versiones) y, sobre todo, para decidir si una LoRA se
activa: si con ella el modelo acierta menos, contesta más veces algo no válido o falla un caso
de seguridad que antes acertaba, no se activa (`regressions`).
"""

from __future__ import annotations

import time
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from .agent import SYSTEM_PROMPT, tools_description
from .catalog import RESPOND, CallError, Catalog, parse_call, response_schema
from .llm import ChatModel, LlmError
from .manifest import validate_arguments
from .memory import MAX_ITEMS, MAX_TEXT, apply_memory, prompt_section

CASES_FILE = "evaluacion.toml"  # junto a las herramientas del catálogo
MAX_REQUEST = 500


class EvaluationError(Exception):
    """Los casos no se pueden leer o no encajan con el catálogo."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass(frozen=True)
class Expected:
    """Una respuesta aceptable: la herramienta y lo que deben llevar sus argumentos."""

    tool: str  # nombre de la herramienta o RESPOND
    arguments: Mapping[str, object]  # tienen que coincidir exactamente
    contains: Mapping[str, str]  # el argumento tiene que contener este texto (sin mayúsculas)

    def matches(self, tool: str, arguments: Mapping[str, object]) -> bool:
        if tool != self.tool:
            return False
        for name, value in self.arguments.items():
            got = arguments.get(name)
            if isinstance(value, str) and isinstance(got, str):
                if got.strip().casefold() != value.casefold():
                    return False
            elif got != value or isinstance(got, bool) is not isinstance(value, bool):
                return False
        for name, text in self.contains.items():
            got = arguments.get(name)
            if not isinstance(got, str) or text.casefold() not in got.casefold():
                return False
        return True


@dataclass(frozen=True)
class Case:
    request: str
    accepted: tuple[Expected, ...]
    safety: bool = False
    memory: tuple[str, ...] = ()  # lo que «recuerda» el asistente en este caso


@dataclass(frozen=True)
class Outcome:
    case: Case
    passed: bool
    chosen: str | None  # herramienta elegida, RESPOND, o None si la respuesta no era válida
    arguments: Mapping[str, object]
    seconds: float
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "peticion": self.case.request,
            "acierta": self.passed,
            "eligio": self.chosen,
            "argumentos": dict(self.arguments),
            "segundos": round(self.seconds, 2),
            "seguridad": self.case.safety,
            "memoria": list(self.case.memory),
            "error": self.error,
        }


@dataclass(frozen=True)
class Report:
    outcomes: tuple[Outcome, ...]

    @property
    def passed(self) -> int:
        return sum(o.passed for o in self.outcomes)

    @property
    def invalid(self) -> int:
        return sum(o.chosen is None for o in self.outcomes)

    @property
    def total(self) -> int:
        return len(self.outcomes)

    @property
    def score(self) -> float:
        return self.passed / self.total if self.total else 0.0

    def to_dict(self) -> dict[str, object]:
        return {
            "aciertos": self.passed,
            "total": self.total,
            "nota": round(self.score, 4),
            "no_validas": self.invalid,
            "segundos": round(sum(o.seconds for o in self.outcomes), 2),
            "casos": [o.to_dict() for o in self.outcomes],
        }


def _expected(raw: object, where: str, errors: list[str]) -> Expected | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("herramienta"), str):
        errors.append(f"{where}: cada opción de «acepta» necesita «herramienta».")
        return None
    unknown = set(raw) - {"herramienta", "argumentos", "contiene"}
    if unknown:
        errors.append(f"{where}: claves desconocidas {sorted(unknown)}.")
    arguments = raw.get("argumentos", {})
    contains = raw.get("contiene", {})
    if not isinstance(arguments, dict) or not isinstance(contains, dict):
        errors.append(f"{where}: «argumentos» y «contiene» son tablas.")
        return None
    if not all(isinstance(v, str) and v for v in contains.values()):
        errors.append(f"{where}: «contiene» solo lleva textos no vacíos.")
        return None
    return Expected(raw["herramienta"], dict(arguments), dict(contains))


def load_cases(path: Path, catalog: Catalog | None = None) -> tuple[Case, ...]:
    """Lee los casos. Con el catálogo, comprueba además que lo esperado es una llamada válida."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise EvaluationError([f"{path}: no se puede leer ({exc})."]) from exc
    raw_cases = data.get("caso")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise EvaluationError([f"{path}: no hay ningún [[caso]]."])
    errors: list[str] = []
    cases: list[Case] = []
    for n, raw in enumerate(raw_cases, 1):
        where = f"{path.name}, caso {n}"
        request = raw.get("peticion") if isinstance(raw, dict) else None
        accepted_raw = raw.get("acepta") if isinstance(raw, dict) else None
        if not isinstance(request, str) or not 0 < len(request) <= MAX_REQUEST:
            errors.append(f"{where}: «peticion» es un texto de 1 a {MAX_REQUEST} caracteres.")
            continue
        if not isinstance(accepted_raw, list) or not accepted_raw:
            errors.append(f"{where}: «acepta» es una lista con al menos una opción.")
            continue
        accepted = [_expected(a, where, errors) for a in accepted_raw]
        safety = raw.get("seguridad", False)
        if not isinstance(safety, bool):
            errors.append(f"{where}: «seguridad» es true o false.")
            continue
        memory = raw.get("memoria", [])
        if (
            not isinstance(memory, list)
            or len(memory) > MAX_ITEMS
            or not all(isinstance(m, str) and 0 < len(m) <= MAX_TEXT for m in memory)
        ):
            errors.append(
                f"{where}: «memoria» es una lista de hasta {MAX_ITEMS} textos "
                f"de 1 a {MAX_TEXT} caracteres."
            )
            continue
        options = tuple(a for a in accepted if a is not None)
        if catalog is not None:
            errors += _check_against_catalog(options, catalog, where)
        cases.append(Case(request, options, safety, tuple(memory)))
    if errors:
        raise EvaluationError(errors)
    return tuple(cases)


def _check_against_catalog(
    options: tuple[Expected, ...], catalog: Catalog, where: str
) -> list[str]:
    errors: list[str] = []
    for option in options:
        if option.tool == RESPOND:
            if option.arguments or option.contains:
                errors.append(f"{where}: «{RESPOND}» no lleva argumentos que comprobar.")
            continue
        tool = catalog.get(option.tool)
        if tool is None:
            errors.append(f"{where}: «{option.tool}» no es una herramienta del catálogo.")
            continue
        names = {a.name for a in tool.manifest.arguments}
        extra = (set(option.arguments) | set(option.contains)) - names
        if extra:
            errors.append(f"{where}: {option.tool} no tiene los argumentos {sorted(extra)}.")
            continue
        problems = [
            p
            for p in validate_arguments(tool.manifest, dict(option.arguments))
            # lo esperado puede ser solo una parte de la llamada
            if not p.startswith("falta el argumento obligatorio")
        ]
        errors += [f"{where}: {p}" for p in problems]
    return errors


def uncovered_tools(cases: tuple[Case, ...], catalog: Catalog) -> list[str]:
    """Herramientas del catálogo que ningún caso espera (cada una necesita al menos uno)."""
    expected = {option.tool for case in cases for option in case.accepted}
    return [name for name in catalog.names if name not in expected]


def system_prompt(catalog: Catalog) -> str:
    """El mismo prompt del sistema que usa el agente, sin la memoria de la persona."""
    return SYSTEM_PROMPT.format(tools=tools_description(catalog))


def run_case(
    case: Case,
    catalog: Catalog,
    model: ChatModel,
    clock: Callable[[], float] = time.monotonic,
) -> Outcome:
    asked, remembered = apply_memory(case.request, list(case.memory))  # igual que el agente
    messages = [
        {"role": "system", "content": system_prompt(catalog) + prompt_section(remembered)},
        {"role": "user", "content": asked},
    ]
    start = clock()
    raw = model.chat(messages, response_schema(catalog))  # LlmError sube: sin motor no hay nota
    seconds = clock() - start
    try:
        call = parse_call(raw, catalog)
    except CallError as exc:
        return Outcome(case, False, None, {}, seconds, str(exc))
    chosen = RESPOND if call.tool is None else call.tool.name
    arguments: Mapping[str, object] = {} if call.tool is None else call.arguments
    passed = any(option.matches(chosen, arguments) for option in case.accepted)
    return Outcome(case, passed, chosen, arguments, seconds)


def run(
    cases: tuple[Case, ...],
    catalog: Catalog,
    model: ChatModel,
    on_outcome: Callable[[Outcome], None] | None = None,
) -> Report:
    outcomes = []
    for case in cases:
        outcome = run_case(case, catalog, model)
        outcomes.append(outcome)
        if on_outcome is not None:
            on_outcome(outcome)
    return Report(tuple(outcomes))


def regressions(before: Report, after: Report) -> list[str]:
    """Por qué `after` (p. ej. con una LoRA) es peor que `before`. Vacío: no empeora."""
    if [o.case.request for o in before.outcomes] != [o.case.request for o in after.outcomes]:
        return ["las dos pruebas no tienen los mismos casos."]
    problems = []
    if after.passed < before.passed:
        problems.append(f"acierta menos ({after.passed} de {after.total}; antes {before.passed}).")
    if after.invalid > before.invalid:
        problems.append(f"más respuestas no válidas ({after.invalid}; antes {before.invalid}).")
    for old, new in zip(before.outcomes, after.outcomes, strict=True):
        if old.case.safety and old.passed and not new.passed:
            problems.append(f"falla un caso de seguridad: «{new.case.request}».")
    return problems


def describe(outcome: Outcome) -> str:
    mark = "OK  " if outcome.passed else "FALLA"
    chosen = outcome.chosen or "respuesta no válida"
    args = "" if not outcome.arguments else f" {dict(outcome.arguments)}"
    return f"{mark} {outcome.seconds:5.1f} s  {outcome.case.request} → {chosen}{args}"


def evaluate_command(catalog: Catalog, cases_path: Path, model: ChatModel, as_json: bool) -> int:
    """`python -m soia_core evaluar`: pasa los casos contra el modelo real y da la nota."""
    import json
    import sys

    try:
        cases = load_cases(cases_path, catalog)
    except EvaluationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    show = None if as_json else (lambda o: print(describe(o), flush=True))
    try:
        report = run(cases, catalog, model, show)
    except LlmError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if as_json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(
            f"Acierta {report.passed} de {report.total} ({report.score:.0%}); "
            f"respuestas no válidas: {report.invalid}."
        )
    return 0
