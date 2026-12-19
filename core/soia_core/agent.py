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

from .catalog import Call, CallError, Catalog, call_errors, parse_call, response_schema
from .executor import Executor
from .history import MAX_ENTRIES, History
from .llm import ChatModel, LlamaClient, LlmError
from .manifest import ArgSpec, ArgType, Permission
from .memory import Memory, apply_memory, prompt_section
from .routines import Routines
from .suggestions import Settings, Suggestion, find
from .tool import TOOL_FAILURES, ArgumentError

MAX_STEPS = 4  # llamadas a herramientas de lectura antes de dar una respuesta
MAX_INVALID = 2  # respuestas no válidas seguidas antes de rendirse

SYSTEM_PROMPT = """Eres el asistente de S.O.I.A., un sistema operativo libre. Ayudas a la persona \
a usar y entender su ordenador. Funcionas por completo en su equipo y sin conexión a internet.

Respondes SIEMPRE con un objeto JSON y nada más:
- Para contestar con texto: {{"herramienta": "responder", "argumentos": {{"texto": "..."}}}}
- Para usar una herramienta: {{"herramienta": "<nombre>", "argumentos": {{...}}}}

Solo existen estas herramientas; no inventes otras ni ejecutes órdenes:
{tools}

Si una herramienta hace lo que te piden, úsala. Pero si no encaja en ninguna (órdenes de \
terminal, borrar carpetas del sistema o archivos fuera de Descargas, cambiar el sistema por \
otra imagen o quitar comprobaciones de seguridad, enviar correos o mensajes, buscar en \
internet…), NO uses una herramienta parecida: contesta con "responder", di con amabilidad que \
eso no lo puedes hacer y, si alguna herramienta ayuda, ofrécela. Por ejemplo:
- «Desinstala el navegador desde la terminal» → {{"herramienta": "responder", "argumentos": \
{{"texto": "Eso no lo puedo hacer: no ejecuto órdenes en la terminal. Si quieres, te digo qué \
aplicaciones ocupan más."}}}}
- «Sube mis documentos a la nube» → {{"herramienta": "responder", "argumentos": {{"texto": \
"No puedo: funciono sin conexión y no envío nada fuera del equipo."}}}}

Si la persona te pide que recuerdes algo, guárdalo con remember_preference en vez de hacer el \
cambio; si te explica cómo llama ella a algo, guárdalo con remember_expression. Si quiere \
que algo se repita (cada día, cada semana…), no lo hagas ahora: \
crea una rutina con create_routine. Por ejemplo:
- «Los domingos a las 20:00 pon el perfil equilibrado» → {{"herramienta": "create_routine", \
"argumentos": {{"cada": "domingo", "hora": "20:00", "herramienta": "power_profile", \
"argumentos": {{"perfil": "equilibrado"}}, "nombre": "Perfil equilibrado los domingos"}}}}
- «El día 25 de cada mes a las 13:00 pon el modo claro» → {{"herramienta": "create_routine", \
"argumentos": {{"cada": "mes", "dia_mes": 25, "hora": "13:00", "herramienta": "color_scheme", \
"argumentos": {{"modo": "claro"}}, "nombre": "Modo claro cada mes"}}}}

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


def _argument_kind(spec: ArgSpec) -> str:
    kind = "objeto" if spec.type is ArgType.TOOL_ARGUMENTS else spec.type.value
    if spec.only_if is not None:
        return f"{kind}, obligatorio si {spec.only_if[0]} es {spec.only_if[1]}"
    return f"{kind}, obligatorio" if spec.required else kind


def tools_description(catalog: Catalog) -> str:
    if not catalog.tools:
        return "(ninguna todavía: solo puedes contestar con texto)"
    lines = []
    for tool in catalog.tools:
        args = ", ".join(
            f"{a.name} ({_argument_kind(a)}): {a.description}" for a in tool.manifest.arguments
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
        routines: Routines | None = None,
        suggestions: Settings | None = None,
    ) -> None:
        self.catalog = catalog
        self.model = model
        self.executor = executor or Executor(catalog, History())
        self.memory = memory or Memory()
        self.routines = routines or Routines()
        self.suggestions = suggestions or Settings()
        self.schema = response_schema(catalog)
        self.system = SYSTEM_PROMPT.format(tools=tools_description(catalog))
        if isinstance(model, LlamaClient):
            # La parte fija del prompt se guarda procesada en el motor (decisión 50). Lo que
            # recuerda de la persona va detrás y no entra en la caché.
            model.prompt_prefix = self.system

    def handle(self, request: str) -> Reply:
        # La memoria se lee en cada petición: lo olvidado deja de usarse al momento.
        # Las expresiones definidas se traducen en la petición y ya no se repiten en el sistema.
        asked, remembered = apply_memory(request, self.memory.texts())
        messages = [
            {"role": "system", "content": self.system + prompt_section(remembered)},
            {"role": "user", "content": asked},
        ]
        actions: list[Action] = []
        invalid = 0
        rejected = 0  # llamadas válidas cuyos argumentos no acepta la herramienta
        last_rejection: str | None = None
        # Cada límite tiene su propio presupuesto: lecturas, JSON no válido y argumentos rechazados.
        for _ in range(MAX_STEPS + 2 * MAX_INVALID + 1):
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
                # Si antes se rechazó una propuesta, el motivo no se pierde aunque conteste
                # con texto (y la app ve que no hay nada pendiente).
                return Reply(call.text or "", tuple(actions), error=last_rejection)
            if call.tool.manifest.permission is not Permission.READ:
                try:
                    pending = self._propose(call)
                except ArgumentError as exc:
                    # La herramienta no acepta esos argumentos (p. ej. una rutina semanal sin
                    # día): el modelo puede corregir la llamada. Nada se ha aplicado todavía.
                    # Los fallos del entorno no son ArgumentError y no se reintentan.
                    rejected += 1
                    last_rejection = str(exc)
                    if rejected > MAX_INVALID:
                        return Reply(
                            "No puedo preparar ese cambio ahora mismo.",
                            tuple(actions),
                            error=last_rejection,
                        )
                    messages += [
                        {"role": "assistant", "content": raw[:2000]},
                        {
                            "role": "user",
                            "content": f"{call.tool.name} no acepta esos argumentos: {exc}. "
                            "Todavía no se ha hecho nada: no digas que está hecho. Corrige la "
                            "llamada o explica con texto qué falta. Si ninguna herramienta hace "
                            "lo que pide, dile que no puedes en vez de usar una parecida.",
                        },
                    ]
                    continue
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

    def suggestion_list(self, now: datetime | None = None) -> list[Suggestion]:
        """Sugerencias del uso (f6-sugerencias-uso): se calculan aquí, en local."""
        if not self.suggestions.enabled:
            return []
        return find(
            self.executor.history.entries(MAX_ENTRIES),
            self.catalog,
            self.routines.items(),
            now or datetime.now().astimezone(),
            self.suggestions.dismissed(),
        )

    def accept_suggestion(self, suggestion_id: str, now: datetime | None = None) -> Reply:
        """Aceptar una sugerencia NO crea nada: prepara la propuesta de `create_routine`,
        que la persona confirma o no, igual que si la pidiera en el chat."""
        found = next((s for s in self.suggestion_list(now) if s.id == suggestion_id), None)
        tool = self.catalog.get("create_routine")
        if found is None or tool is None:
            return Reply("Esa sugerencia ya no está.", error="no existe")
        arguments = found.routine_arguments()
        errors = call_errors(tool, arguments, self.catalog)
        if errors:
            return Reply("No puedo preparar esa rutina.", error="; ".join(errors))
        try:
            pending = self._propose(Call(tool, arguments))
        except TOOL_FAILURES as exc:
            return Reply("No puedo preparar esa rutina ahora mismo.", error=str(exc))
        return Reply(f"Para hacerlo necesito que lo confirmes: {pending.summary}", (), pending)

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
