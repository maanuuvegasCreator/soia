"""La interfaz de una herramienta (`tool.py`) y su carga.

Cada `tool.py` del catálogo define tres funciones:

    def plan(args: Mapping[str, object]) -> Plan
        Qué va a hacer, SIN efectos: es lo que se enseña al usuario para confirmar.
    def apply(args: Mapping[str, object], plan: Plan) -> Outcome
        Lo hace. Devuelve el resultado y, si cambia algo, los datos para deshacerlo.
    def undo(undo_data: Mapping[str, object]) -> None
        Deshace un `apply` con los datos que devolvió.

Los datos para deshacer se guardan ANTES de actuar (principio 4): `apply` debe leer el estado
anterior y devolverlo en `Outcome.undo_data`; el ejecutor (fase 4) lo persiste en el historial.
"""

from __future__ import annotations

import importlib.util
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

from .manifest import Manifest


@dataclass(frozen=True)
class Plan:
    """Lo que la herramienta va a hacer, en español, para enseñarlo y confirmarlo."""

    summary: str
    changes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Outcome:
    """Resultado de `apply`: lo que se devuelve al modelo/usuario y cómo deshacerlo."""

    result: dict[str, object] = field(default_factory=dict)
    undo_data: dict[str, object] | None = None


PlanFn = Callable[[Mapping[str, object]], Plan]
ApplyFn = Callable[[Mapping[str, object], Plan], Outcome]
UndoFn = Callable[[Mapping[str, object]], None]


class ToolError(Exception):
    """La herramienta no se puede cargar o su resultado no cumple el contrato."""


@dataclass(frozen=True)
class Tool:
    manifest: Manifest
    path: Path
    plan: PlanFn
    apply: ApplyFn
    undo: UndoFn

    @property
    def name(self) -> str:
        return self.manifest.name


def _function(module: ModuleType, name: str, path: Path) -> Callable[..., object]:
    value: object = getattr(module, name, None)
    if not callable(value):
        raise ToolError(f"{path}: falta la función {name}().")
    return value


def load_tool_module(manifest: Manifest, path: Path) -> Tool:
    """Carga `tool.py` de la carpeta de una herramienta (código del repositorio)."""
    source = path / "tool.py"
    if not source.is_file():
        raise ToolError(f"{path}: falta tool.py.")
    spec = importlib.util.spec_from_file_location(f"soia_tool_{manifest.name}", source)
    if spec is None or spec.loader is None:
        raise ToolError(f"{source}: no se puede cargar.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return Tool(
        manifest=manifest,
        path=path,
        plan=_function(module, "plan", source),  # type: ignore[arg-type]
        apply=_function(module, "apply", source),  # type: ignore[arg-type]
        undo=_function(module, "undo", source),  # type: ignore[arg-type]
    )


def check_outcome(tool: Tool, outcome: object) -> Outcome:
    """Comprueba que `apply` cumple el contrato: si cambia algo, sabe deshacerlo."""
    if not isinstance(outcome, Outcome):
        raise ToolError(f"{tool.name}: apply() debe devolver un Outcome.")
    changes_system = tool.manifest.permission.needs_confirmation
    if changes_system and tool.manifest.reversible and outcome.undo_data is None:
        raise ToolError(
            f"{tool.name}: es reversible y cambia algo, así que apply() debe devolver undo_data."
        )
    return outcome
