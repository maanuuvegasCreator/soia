"""La interfaz de una herramienta (`tool.py`) y su carga.

Cada `tool.py` del catálogo define tres funciones:

    def plan(args: Mapping[str, object]) -> Plan
        Qué va a hacer, SIN efectos: es lo que se enseña al usuario para confirmar. Si la
        herramienta cambia algo, `Plan.undo_data` es la instantánea del estado actual
        (lo que hace falta para volver atrás), leída sin tocar nada.
    def apply(args: Mapping[str, object], plan: Plan) -> Outcome
        Lo hace. Devuelve el resultado y, si cambia algo, los datos para deshacerlo.
    def undo(undo_data: Mapping[str, object]) -> None
        Deshace un `apply` con los datos que devolvió.

Y, si las frases de sus `[[atajos]]` no bastan para entender algunas peticiones claras, una más:

    def understand(request: str) -> dict[str, object] | None
        Los argumentos de la petición, entendida con reglas fijas y SIN efectos; None si no está
        claro que pida esto (decisión 72).

Los datos para deshacer se guardan ANTES de actuar (principio 4): el ejecutor
(`executor.py`) calcula el plan justo antes de actuar y anota su `undo_data` en el historial;
después llama a `apply`. Si `apply` necesita añadir algo que solo sabe al actuar, lo devuelve
en `Outcome.undo_data`, que sustituye a la instantánea.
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
    # Instantánea del estado anterior, para deshacer (f4-snapshot). Sin efectos al leerla.
    undo_data: dict[str, object] | None = None
    # Los argumentos ya concretos, si dependen del momento («en 20 minutos» → las 10:40): al
    # confirmar se usan estos, para hacer justo lo que se ha enseñado.
    fixed_arguments: dict[str, object] | None = None
    # «Ya está puesto el modo oscuro.»: si ya está como se pide. El asistente contesta esto y no
    # propone nada. Una rutina no lo mira: puede estar así hoy y no el día que toque.
    already: str = ""
    # Abre una ventana. Si en la misma petición hay cambios que confirmar, se deja para después de
    # contestarlos: taparía la pregunta.
    opens_window: bool = False


@dataclass(frozen=True)
class Outcome:
    """Resultado de `apply`: lo que se devuelve al modelo/usuario y cómo deshacerlo.

    `brief` es lo que lee el modelo, si la herramienta lo da: lo mismo que `result`, pero
    corto, redondeado y sin lo que no aporta (decisión 58). La app recibe `result` entero.
    """

    result: dict[str, object] = field(default_factory=dict)
    undo_data: dict[str, object] | None = None
    brief: str | None = None


def size_text(mib: float) -> str:
    """Un tamaño como lo diría una persona: «3,7 GB», «512 MB»."""
    if mib >= 1000:
        return f"{mib / 1024:.1f} GB".replace(".", ",")
    return f"{mib:.0f} MB"


PlanFn = Callable[[Mapping[str, object]], Plan]
ApplyFn = Callable[[Mapping[str, object], Plan], Outcome]
UndoFn = Callable[[Mapping[str, object]], None]
UnderstandFn = Callable[[str], dict[str, object] | None]


class ToolError(Exception):
    """La herramienta no se puede cargar o su resultado no cumple el contrato."""


class ArgumentError(ValueError):
    """`plan()` rechaza los argumentos (p. ej. una rutina semanal sin día). El agente le pasa el
    motivo al modelo para que corrija la llamada; nada se ha cambiado todavía. Los fallos del
    entorno (un servicio que no responde) no son esto: siguen siendo errores normales.

    `hint` es lo que debe hacer el modelo («pregúntale cuándo»): a la persona no se le enseña."""

    def __init__(self, reason: str, hint: str = "") -> None:
        super().__init__(reason)
        self.hint = hint


class NothingToDo(ArgumentError):
    """No hay nada que cambiar («GIMP ya está instalada.»). El motivo es la respuesta: se le dice a
    la persona tal cual, sin confirmar nada ni volver a preguntarle al modelo."""


# Cualquier fallo al ejecutar el código de una herramienta (p. ej. un programa que devuelve
# error: subprocess.CalledProcessError). Se recoge entero para que el agente siempre responda
# y el historial nunca se quede a medias sin anotar el fallo.
TOOL_FAILURES: tuple[type[BaseException], ...] = (Exception,)


@dataclass(frozen=True)
class Tool:
    manifest: Manifest
    path: Path
    plan: PlanFn
    apply: ApplyFn
    undo: UndoFn
    understand: UnderstandFn | None = None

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
    understand = _function(module, "understand", source) if hasattr(module, "understand") else None
    return Tool(
        manifest=manifest,
        path=path,
        plan=_function(module, "plan", source),  # type: ignore[arg-type]
        apply=_function(module, "apply", source),  # type: ignore[arg-type]
        undo=_function(module, "undo", source),  # type: ignore[arg-type]
        understand=understand,  # type: ignore[arg-type]
    )


def check_outcome(tool: Tool, outcome: object, plan: Plan | None = None) -> Outcome:
    """Comprueba que `apply` cumple el contrato: si cambia algo, sabe deshacerlo."""
    if not isinstance(outcome, Outcome):
        raise ToolError(f"{tool.name}: apply() debe devolver un Outcome.")
    changes_system = tool.manifest.permission.needs_confirmation
    snapshot = plan.undo_data if plan is not None else None
    if (
        changes_system
        and tool.manifest.reversible
        and outcome.undo_data is None
        and snapshot is None
    ):
        raise ToolError(
            f"{tool.name}: es reversible y cambia algo, así que plan() o apply() deben dar "
            "undo_data."
        )
    return outcome
