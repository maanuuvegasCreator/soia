"""El ciclo del agente: petición → modelo (restringido) → llamada validada → herramienta.

1. Se pregunta al modelo con el JSON Schema del catálogo: solo puede contestar con una
   llamada a una herramienta o con texto (`responder`).
2. La respuesta se lee como datos y se valida (`parse_call`). Si no es válida, se le dice al
   modelo qué falla y se reintenta; nunca se ejecuta nada que no sea una llamada válida.
3. Herramientas `leer`: se ejecutan y su resultado vuelve al modelo para que responda.
   Herramientas que cambian algo (`usuario`, `sistema`): NO se ejecutan aquí; quedan como
   propuesta en el ejecutor (`executor.py`, motor de permisos) y se devuelven como acción
   pendiente, con su plan y un id. Solo se ejecutan si el usuario la confirma por el socket.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

from .automations import Automations, is_due
from .catalog import Call, CallError, Catalog, parse_call, response_schema
from .executor import Executor, ExecutorError
from .history import History
from .llm import ChatModel, LlmError
from .manifest import Permission
from .memory import Memory
from .tool import TOOL_FAILURES

MAX_STEPS = 4  # llamadas a herramientas de lectura antes de dar una respuesta
MAX_INVALID = 2  # respuestas no válidas seguidas antes de rendirse

SYSTEM_PROMPT = """Eres el asistente de S.O.I.A., un sistema operativo libre. Ayudas a la persona \
a usar y entender su ordenador. Funcionas por completo en su equipo y sin conexión a internet.

Respondes SIEMPRE con un objeto JSON y nada más:
- Para contestar con texto: {{"herramienta": "responder", "argumentos": {{"texto": "..."}}}}
- Para usar una herramienta: {{"herramienta": "<nombre>", "argumentos": {{...}}}}

Solo existen estas herramientas; no inventes otras ni ejecutes órdenes:
{tools}

Si te preguntan por el estado del equipo (memoria, disco, procesador, por qué va lento, qué \
hardware tiene), usa PRIMERO las herramientas de consulta y responde con sus datos: nunca te \
inventes cifras. Si va lento, mira qué consume más y explica la causa más probable y qué se \
puede hacer.

Contesta en español, claro y breve: como mucho 3 o 4 frases, sin repetir los datos en \
bruto. Si una herramienta cambia algo, la persona tendrá que confirmarlo antes; explícale \
qué va a pasar."""


@dataclass(frozen=True)
class Action:
    tool: str
    arguments: dict[str, object]
    result: dict[str, object]


@dataclass(frozen=True)
class Pending:
    """Una acción que cambia algo y espera la confirmación del usuario."""

    id: str
    tool: str
    arguments: dict[str, object]
    summary: str
    changes: tuple[str, ...]
    permission: str
    undo_text: str
    warning: str | None


@dataclass(frozen=True)
class Reply:
    text: str
    actions: tuple[Action, ...] = ()
    pending: Pending | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "respuesta": self.text,
            "acciones": [
                {"herramienta": a.tool, "argumentos": a.arguments, "resultado": a.result}
                for a in self.actions
            ],
            "pendiente": (
                None
                if self.pending is None
                else {
                    "id": self.pending.id,
                    "herramienta": self.pending.tool,
                    "argumentos": self.pending.arguments,
                    "resumen": self.pending.summary,
                    "cambios": list(self.pending.changes),
                    "permiso": self.pending.permission,
                    "deshacer": self.pending.undo_text,
                    "aviso": self.pending.warning,
                }
            ),
            "error": self.error,
        }


def _short_json(value: object, limit: int = 4000) -> str:
    return json.dumps(value, ensure_ascii=False)[:limit]


def tools_description(catalog: Catalog) -> str:
    if not catalog.tools:
        return "(ninguna todavía: solo puedes contestar con texto)"
    lines = []
    for tool in catalog.tools:
        args = ", ".join(
            f"{a.name} ({a.type.value}{', obligatorio' if a.required else ''}): {a.description}"
            for a in tool.manifest.arguments
        )
        lines.append(f"- {tool.name}: {tool.manifest.description} Argumentos: {args or 'ninguno'}.")
    return "\n".join(lines)


class Agent:
    def __init__(
        self,
        catalog: Catalog,
        model: ChatModel,
        executor: Executor | None = None,
        memory: Memory | None = None,
        automations: Automations | None = None,
    ) -> None:
        self.catalog = catalog
        self.model = model
        self.executor = executor or Executor(catalog, History())
        self.memory = memory or Memory()
        self.automations = automations or Automations()
        self.schema = response_schema(catalog)
        self.system = SYSTEM_PROMPT.format(tools=tools_description(catalog))

    def run_automation(
        self, automation_id: str, now: datetime | None = None
    ) -> dict[str, object]:
        """Ejecuta una automatización guardada y actualiza su última ejecución."""
        when = now or datetime.now().astimezone()
        item = self.automations.get(automation_id)
        try:
            done = self.executor.run_automation(item)
        except ExecutorError as exc:
            self.automations.record_run(item.id, when, error=str(exc))
            raise
        self.automations.record_run(item.id, when, summary=str(done.get("resumen", "")))
        return done

    def run_due_automations(self, now: datetime | None = None) -> list[dict[str, object]]:
        """Ejecuta todas las automatizaciones activas cuya hora programada coincida con `now`."""
        when = now or datetime.now().astimezone()
        results: list[dict[str, object]] = []
        for item in self.automations.items():
            if not is_due(item, when):
                continue
            try:
                results.append(self.run_automation(item.id, when))
            except ExecutorError:
                continue
        return results

    def handle(self, request: str) -> Reply:
        messages = [
            # La memoria se lee en cada petición: lo olvidado deja de usarse al momento.
            {"role": "system", "content": self.system + self.memory.prompt_text()},
            {"role": "user", "content": request},
        ]
        actions: list[Action] = []
        invalid = 0
        for _ in range(MAX_STEPS + MAX_INVALID + 1):
            try:
                raw = self.model.chat(messages, self.schema)
            except LlmError as exc:
                return Reply(
                    "No puedo hablar con la IA local ahora mismo.", tuple(actions), error=str(exc)
                )
            try:
                call = parse_call(raw, self.catalog)
            except CallError as exc:
                invalid += 1
                if invalid > MAX_INVALID:
                    return Reply(
                        "No he sabido responder a eso. ¿Puedes decirlo de otra forma?",
                        tuple(actions),
                        error="; ".join(exc.errors),
                    )
                messages += [
                    {"role": "assistant", "content": raw[:2000]},
                    {
                        "role": "user",
                        "content": f"Respuesta no válida: {exc}. Responde solo con el JSON.",
                    },
                ]
                continue
            invalid = 0
            if call.tool is None:
                return Reply(call.text or "", tuple(actions))
            if call.tool.manifest.permission is not Permission.READ:
                try:
                    pending = self._propose(call)
                except TOOL_FAILURES as exc:
                    return Reply(
                        "No puedo preparar ese cambio ahora mismo.", tuple(actions), error=str(exc)
                    )
                return Reply(
                    f"Para hacerlo necesito que lo confirmes: {pending.summary}",
                    tuple(actions),
                    pending,
                )
            if len(actions) >= MAX_STEPS:
                return Reply("He hecho demasiadas consultas seguidas; para aquí.", tuple(actions))
            try:
                plan = call.tool.plan(call.arguments)
                outcome = call.tool.apply(call.arguments, plan)
            except TOOL_FAILURES as exc:
                result: dict[str, object] = {"error": str(exc)}
            else:
                result = outcome.result
            actions.append(Action(call.tool.name, call.arguments, result))
            messages += [
                {
                    "role": "assistant",
                    "content": json.dumps(
                        {"herramienta": call.tool.name, "argumentos": call.arguments},
                        ensure_ascii=False,
                    ),
                },
                {
                    "role": "user",
                    "content": f"Resultado de {call.tool.name}: {_short_json(result)}",
                },
            ]
        return Reply("No he podido terminar la respuesta.", tuple(actions))

    def _propose(self, call: Call) -> Pending:
        assert call.tool is not None
        plan = call.tool.plan(call.arguments)
        proposal = self.executor.propose(call, plan)
        manifest = call.tool.manifest
        return Pending(
            id=proposal.id,
            tool=manifest.name,
            arguments=call.arguments,
            summary=plan.summary,
            changes=plan.changes,
            permission=manifest.permission.value,
            undo_text=manifest.undo_text,
            warning=manifest.warning,
        )
