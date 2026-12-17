"""Motor de permisos y ciclo plan / apply / undo (f4-motor-permisos, f4-plan-apply-undo).

El modelo solo PROPONE: una herramienta que cambia algo nunca se ejecuta porque el modelo la
pida. El agente la deja aquí como propuesta, con un identificador, y se enseña al usuario.
Solo se ejecuta cuando llega su confirmación por el socket del agente, que únicamente puede
usar el propio usuario (carpeta 0700). El modelo no tiene forma de confirmar nada.

Niveles (decisión 38):
- `leer`: no cambia nada; el agente la ejecuta sin preguntar.
- `usuario`: cambia algo del usuario; pide confirmación y se puede deshacer.
- `sistema`: cambia el sistema para todos. El agente (que corre como el usuario, sin red ni
  privilegios) no lo hace él: la herramienta se lo pide a un ejecutor del sistema, que vuelve
  a comprobar con polkit que la persona puede hacerlo (p. ej. `soia-instalador`, decisión 43).
  Además, aquí se exige el punto de restauración: sin instantánea en `plan()`, no se actúa.

Al confirmar: se vuelve a calcular el plan con el estado de AHORA (su `undo_data` es la
instantánea de lo que se va a cambiar), se anota en el historial ANTES de actuar, se actúa y
se anota el resultado. Deshacer usa lo anotado.
"""

from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass

from .automations import Automation, check_manifest_automatable
from .catalog import Call, Catalog
from .history import History, HistoryError
from .manifest import Permission, validate_arguments
from .tool import TOOL_FAILURES, Plan, check_outcome

PROPOSAL_TTL = 15 * 60  # segundos que dura una propuesta sin confirmar
MAX_PROPOSALS = 20


class ExecutorError(Exception):
    """No se puede confirmar o deshacer (mensaje para el usuario, en español)."""


@dataclass(frozen=True)
class Proposal:
    id: str
    call: Call
    plan: Plan
    created: float


class Executor:
    def __init__(self, catalog: Catalog, history: History) -> None:
        self.catalog = catalog
        self.history = history
        self._proposals: dict[str, Proposal] = {}
        self._lock = threading.Lock()

    def propose(self, call: Call, plan: Plan) -> Proposal:
        """Guarda una acción que cambia algo, a la espera de que el usuario la confirme."""
        if call.tool is None or not call.tool.manifest.permission.needs_confirmation:
            raise ValueError("solo se proponen herramientas que cambian algo")
        proposal = Proposal(secrets.token_hex(6), call, plan, time.monotonic())
        with self._lock:
            self._expire()
            self._proposals[proposal.id] = proposal
            while len(self._proposals) > MAX_PROPOSALS:
                del self._proposals[next(iter(self._proposals))]
        return proposal

    def _expire(self) -> None:
        now = time.monotonic()
        for key in [k for k, p in self._proposals.items() if now - p.created > PROPOSAL_TTL]:
            del self._proposals[key]

    def _take(self, proposal_id: str) -> Proposal:
        with self._lock:
            self._expire()
            proposal = self._proposals.pop(proposal_id, None)
        if proposal is None:
            raise ExecutorError(
                "Esa propuesta ya no está disponible (caducó o ya se respondió). Pídelo otra vez."
            )
        return proposal

    def cancel(self, proposal_id: str) -> None:
        self._take(proposal_id)

    def confirm(self, proposal_id: str) -> dict[str, object]:
        """El usuario ha dicho que sí: se hace, anotándolo antes en el historial."""
        proposal = self._take(proposal_id)
        tool = proposal.call.tool
        assert tool is not None
        manifest = tool.manifest
        arguments = proposal.call.arguments
        try:
            plan = tool.plan(arguments)  # instantánea del estado de ahora mismo
        except TOOL_FAILURES as exc:
            raise ExecutorError(f"No se puede preparar el cambio: {exc}") from exc
        if manifest.permission.needs_restore_point and manifest.reversible and not plan.undo_data:
            # Nivel sistema: el punto de restauración se guarda ANTES de actuar o no se actúa.
            raise ExecutorError("No se hace el cambio: no se ha podido guardar cómo volver atrás.")
        try:
            entry = self.history.start(
                tool=manifest.name,
                arguments=arguments,
                summary=plan.summary,
                changes=plan.changes,
                permission=manifest.permission.value,
                reversible=manifest.reversible,
                undo_text=manifest.undo_text,
                undo_data=plan.undo_data,
            )
        except (HistoryError, OSError) as exc:
            # Sin poder anotar cómo deshacerlo, no se toca nada (principio 4).
            raise ExecutorError(
                f"No se hace el cambio: no se puede guardar el historial ({exc})."
            ) from exc
        try:
            outcome = check_outcome(tool, tool.apply(arguments, plan), plan)
        except TOOL_FAILURES as exc:
            self.history.fail(entry.id, str(exc))
            raise ExecutorError(
                f"El cambio ha fallado: {str(exc).rstrip('.')}. Está en el historial por si "
                "hay que deshacerlo."
            ) from exc
        done = self.history.finish(entry.id, outcome.result, outcome.undo_data)
        return done.public()

    def undo(self, entry_id: str) -> dict[str, object]:
        try:
            entry = self.history.get(entry_id)
        except HistoryError as exc:
            raise ExecutorError(str(exc)) from exc
        if not entry.can_undo or entry.datos_deshacer is None:
            raise ExecutorError("Esa acción no se puede deshacer (o ya se deshizo).")
        tool = self.catalog.get(entry.herramienta)
        if tool is None:
            raise ExecutorError(f"La herramienta {entry.herramienta} ya no está en el sistema.")
        try:
            tool.undo(entry.datos_deshacer)
        except TOOL_FAILURES as exc:
            raise ExecutorError(f"No se ha podido deshacer: {exc}") from exc
        return self.history.mark_undone(entry.id).public()

    def run_automation(self, automation: Automation) -> dict[str, object]:
        """Ejecuta una automatización del catálogo guardando historial y datos de deshacer."""
        tool = self.catalog.get(automation.herramienta)
        if tool is None:
            raise ExecutorError(
                f"La herramienta {automation.herramienta} ya no está en el sistema."
            )
        manifest = tool.manifest
        try:
            check_manifest_automatable(manifest)
        except ValueError as exc:
            raise ExecutorError(f"No se puede ejecutar la automatización: {exc}.") from exc
        arg_errors = validate_arguments(manifest, automation.argumentos)
        if arg_errors:
            raise ExecutorError(
                f"Los argumentos de la automatización no son válidos: {'; '.join(arg_errors)}"
            )
        try:
            plan = tool.plan(automation.argumentos)
        except TOOL_FAILURES as exc:
            raise ExecutorError(f"No se puede preparar la automatización: {exc}") from exc
        if manifest.permission is Permission.READ:
            try:
                outcome = tool.apply(automation.argumentos, plan)
            except TOOL_FAILURES as exc:
                raise ExecutorError(f"La automatización ha fallado: {exc}") from exc
            return {
                "herramienta": manifest.name,
                "resumen": plan.summary,
                "resultado": outcome.result,
                "se_puede_deshacer": False,
            }
        summary = f"[Rutina: {automation.nombre}] {plan.summary}"
        try:
            entry = self.history.start(
                tool=manifest.name,
                arguments=automation.argumentos,
                summary=summary,
                changes=plan.changes,
                permission=manifest.permission.value,
                reversible=manifest.reversible,
                undo_text=manifest.undo_text,
                undo_data=plan.undo_data,
            )
        except (HistoryError, OSError) as exc:
            raise ExecutorError(
                f"No se ejecuta la automatización: no se puede guardar el historial ({exc})."
            ) from exc
        try:
            outcome = check_outcome(tool, tool.apply(automation.argumentos, plan), plan)
        except TOOL_FAILURES as exc:
            self.history.fail(entry.id, str(exc))
            raise ExecutorError(
                f"La automatización ha fallado: {str(exc).rstrip('.')}. Está en el historial por "
                "si hay que deshacerla."
            ) from exc
        done = self.history.finish(entry.id, outcome.result, outcome.undo_data)
        return done.public()
