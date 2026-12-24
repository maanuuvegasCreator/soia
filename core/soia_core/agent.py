"""El ciclo del agente: petición → modelo (restringido) → llamada validada → herramienta.

0. Si la petición es una de las frases del catálogo («sube el volumen»), no hace falta el
   modelo: se atiende al momento, con la misma validación y la misma confirmación.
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
import re
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime

from .acquaint import is_known, key, learnt
from .catalog import (
    RESPOND,
    Call,
    CallError,
    Catalog,
    call_errors,
    parse_call,
    response_schema,
    shortcut_call,
)
from .executor import Executor
from .history import MAX_ENTRIES, History
from .llm import (
    ChatModel,
    ContextFullError,
    LlamaClient,
    LlmError,
    NoModelError,
    StreamingModel,
)
from .manifest import ArgSpec, ArgType, Permission
from .memory import Memory, apply_memory, prompt_section, translate
from .phrases import orders, verb
from .reminders import Reminders
from .routines import Routines
from .suggestions import Settings, Suggestion, SuggestionError, find
from .talk import Talk, Talks
from .tool import TOOL_FAILURES, ArgumentError, NothingToDo, Tool

MAX_STEPS = 4  # llamadas a herramientas de lectura antes de dar una respuesta
MAX_INVALID = 2  # respuestas no válidas seguidas antes de rendirse
# Caracteres de la conversación que se le vuelven a enseñar al modelo, para que entienda «¿y el
# disco?» (decisión 58). Solo en memoria. Tiene que caber en el contexto del motor (6144) con
# el prompt fijo y lo que consulte la pregunta siguiente.
MAX_CONVERSATION = 2000

RESULT = re.compile(r"^(Resultado de \w+: ).*", re.DOTALL)
ALREADY_TOLD = "(ya contado; para saber cómo está ahora, vuelve a consultarlo)"

QUOTE = "[«»\"'`“”]?"
HALF_ID = re.compile(rf"{QUOTE}\b[a-z]+_\w*$")  # un id a medio escribir, al final

Progress = Callable[[dict[str, object]], None]

SYSTEM_PROMPT = """Eres el asistente de S.O.I.A., un sistema operativo libre. Ayudas a la persona \
a usar y entender su ordenador, y también con sus dudas, ideas y textos. Funcionas por completo \
en su equipo y sin conexión a internet.

Respondes SIEMPRE con un objeto JSON y nada más:
- Si alguna herramienta sirve para lo que te piden, úsala: {{"<nombre>": {{<argumentos>}}}}
- Solo si no sirve ninguna, o si es charla o una pregunta general (cultura, ideas, chistes, \
escribir un texto), contéstala tú con lo que sabes: {{"responder": "..."}}

Solo existen estas herramientas; no inventes otras ni ejecutes órdenes:
{tools}

Si una herramienta hace lo que te piden, úsala, aunque lo digan de otra manera. Por ejemplo:
- «¿Cuánta RAM lleva este cacharro?» → {{"hardware_info": {{}}}}
- «Ponme el escritorio más oscuro» → {{"color_scheme": {{"modo": "oscuro"}}}}
- «¿En qué papel puse la clave del trastero?» → {{"search_documents": {{"consulta": "clave \
del trastero"}}}}
- «Descárgame el Kdenlive, porfa» → {{"install_app": {{"aplicacion": "kdenlive"}}}}
- «Que sepas que soy Pedro y uso gafas» → {{"remember_preference": {{"preferencia": "Se llama \
Pedro y usa gafas"}}}}

Pero si te piden hacer algo que no hace ninguna (órdenes de \
terminal, borrar carpetas del sistema o archivos fuera de Descargas, cambiar el sistema por \
otra imagen o quitar comprobaciones de seguridad, enviar correos o mensajes, buscar en \
internet…), NO uses una herramienta parecida: contesta con "responder", di con amabilidad que \
eso no lo puedes hacer y, si alguna herramienta ayuda, ofrécela. Por ejemplo:
- «Desinstala el navegador desde la terminal» → {{"responder": "Eso no lo puedo hacer: no \
ejecuto órdenes en la terminal. Si quieres, te digo qué aplicaciones ocupan más."}}
- «Sube mis documentos a la nube» → {{"responder": "No puedo: funciono sin conexión y no envío \
nada fuera del equipo."}}
- «¿Cuál es el río más largo de España?» → {{"responder": "El Tajo: recorre unos 1.000 km y \
desemboca en Lisboa."}}

Si la persona te pide que recuerdes algo, guárdalo con remember_preference en vez de hacer el \
cambio; si te explica cómo llama ella a algo, guárdalo con remember_expression.{reminders} \
Si quiere que algo se repita (cada día, cada semana…), no lo hagas ahora: \
crea una rutina con create_routine. Por ejemplo:
- «Los domingos a las 20:00 pon el perfil equilibrado» → {{"create_routine": {{"cada": \
"domingo", "hora": "20:00", "herramienta": "power_profile", "argumentos": {{"perfil": \
"equilibrado"}}, "nombre": "Perfil equilibrado los domingos"}}}}
- «El día 25 de cada mes a las 13:00 pon el modo claro» → {{"create_routine": {{"cada": "mes", \
"dia_mes": 25, "hora": "13:00", "herramienta": "color_scheme", "argumentos": {{"modo": \
"claro"}}, "nombre": "Modo claro cada mes"}}}}

Si te preguntan por el estado del equipo (memoria, disco, procesador, por qué va lento, qué \
hardware tiene), usa PRIMERO las herramientas de consulta y responde con sus datos: nunca te \
inventes cifras. Si va lento, mira qué consume más y explica la causa más probable y qué se \
puede hacer.

Contesta en español, claro y muy breve: una o dos frases, solo con lo que te han \
preguntado. Da más detalle si te lo piden. Si una herramienta cambia algo, la persona \
tendrá que confirmarlo antes; explícale qué va a pasar."""


# Solo si se le ofrece create_reminder (decisión 67): un modelo pequeño se confunde con cualquier
# cambio en sus instrucciones.
REMINDERS = (
    " Si quiere que la avises de algo más tarde («recuérdame…», «avísame…»), usa create_reminder."
)


@dataclass(frozen=True)
class Action:
    tool: str
    arguments: dict[str, object]
    result: dict[str, object]
    summary: str = ""  # qué se ha consultado, en español (para la app)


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

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "herramienta": self.tool,
            "argumentos": self.arguments,
            "resumen": self.summary,
            "cambios": list(self.changes),
            "permiso": self.permission,
            "deshacer": self.undo_text,
            "aviso": self.warning,
        }


@dataclass(frozen=True)
class Reply:
    text: str
    actions: tuple[Action, ...] = ()
    pending: Pending | None = None
    error: str | None = None
    several: tuple[Pending, ...] = ()  # si pide varios cambios a la vez (y entonces no `pending`)
    told: str = ""  # lo que ya está contestado, si además hay algo que confirmar
    later: str = ""  # lo que se hará cuando se conteste («Abrir Firefox.»)
    offer: Pending | None = None  # aparte de lo que ha pedido: recordar algo de la persona

    def to_dict(self) -> dict[str, object]:
        return {
            "respuesta": self.text,
            "acciones": [
                {
                    "herramienta": a.tool,
                    "argumentos": a.arguments,
                    "resultado": a.result,
                    "resumen": a.summary,
                }
                for a in self.actions
            ],
            "pendiente": self.pending.to_dict() if self.pending else None,
            "pendientes": [p.to_dict() for p in self.several],
            "contado": self.told,
            "despues": self.later,
            "recordar": self.offer.to_dict() if self.offer else None,
            "error": self.error,
        }


def _reads(tool: Tool) -> bool:
    """Solo mira (o abre algo): no hay nada que confirmar."""
    return tool.manifest.permission is Permission.READ


def _to_confirm(pending: Pending, actions: tuple[Action, ...] = ()) -> Reply:
    text = f"Para hacerlo necesito que lo confirmes: {pending.summary}"
    return Reply(text, actions, pending)


def _said(text: str) -> dict[str, str]:
    """Una respuesta con texto, como la escribe el modelo."""
    return {"role": "assistant", "content": json.dumps({RESPOND: text}, ensure_ascii=False)}


def _short_json(value: object, limit: int = 2000) -> str:
    return json.dumps(value, ensure_ascii=False)[:limit]


def partial_answer(raw: str) -> str | None:
    """El texto que lleva escrito el modelo en `{"responder": "…`, aunque esté a medias.

    None si todavía no se sabe qué contesta o si está llamando a una herramienta. Es solo para
    enseñarlo mientras escribe: lo que cuenta es la respuesta entera, ya validada.
    """
    head, _, rest = raw.partition(":")
    if head.strip().removeprefix("{").strip() != f'"{RESPOND}"' or not rest.lstrip().startswith(
        '"'
    ):
        return None
    body = rest.lstrip()[1:]
    end = 0  # hasta dónde se puede leer: sin la comilla final ni un escape a medias
    while end < len(body) and body[end] != '"':
        step = 1 if body[end] != "\\" else 6 if body[end + 1 : end + 2] == "u" else 2
        if end + step > len(body):
            break
        end += step
    try:
        text = json.loads(f'"{body[:end]}"', strict=False)
    except ValueError:
        return None
    # Un emoji escrito como \\uD83D\\uDE00 llega en dos mitades: la primera sola no es texto.
    return str(text).rstrip("".join(map(chr, range(0xD800, 0xDC00))))


def tidy_cut(text: str) -> str:
    """Un texto cortado por el tope, sin la palabra a medias ni la cola que se repite."""
    text = re.sub(r"(\S)\1{9,}$", r"\1", text)  # «¡¡¡¡¡¡¡¡¡¡…» → «¡»
    return text.rsplit(None, 1)[0] + "…" if " " in text else text


def plain_names(text: str, catalog: Catalog) -> str:
    """Las herramientas, por su nombre en español: «usa clean_downloads» → «usa «Limpiar
    Descargas»». El modelo solo conoce su id, que a la persona no le dice nada."""
    titles = {t.name: t.manifest.title for t in catalog.tools}
    if not any(name in text for name in titles):
        return text

    def title(found: re.Match[str]) -> str:
        # Un id de una sola palabra (wallpaper) puede ser una palabra normal.
        plain = found[1] is None and "_" not in found[2]
        return found[0] if plain else f"«{titles[found[2]]}»"

    ids = "|".join(titles)
    return re.sub(rf"((?:\bla )?\bherramienta )?{QUOTE}\b({ids})\b{QUOTE}", title, text)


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


def system_prompt(catalog: Catalog) -> str:
    """Las instrucciones del modelo, sin la memoria de la persona."""
    reminders = REMINDERS if catalog.get("create_reminder") else ""
    return SYSTEM_PROMPT.format(tools=tools_description(catalog), reminders=reminders)


class Agent:
    def __init__(
        self,
        catalog: Catalog,
        model: ChatModel,
        executor: Executor | None = None,
        memory: Memory | None = None,
        routines: Routines | None = None,
        suggestions: Settings | None = None,
        reminders: Reminders | None = None,
        level: Callable[[], str | None] = lambda: None,
    ) -> None:
        self.catalog = catalog
        self._level = level  # el del modelo que hay puesto: cambia al descargarse otro
        self.model = model
        self.executor = executor or Executor(catalog, History())
        self.memory = memory or Memory()
        self.routines = routines or Routines()
        self.suggestions = suggestions or Settings()
        self.reminders = reminders or Reminders()
        self._offer(catalog.for_level(level()))
        self.talks = Talks()
        self._talk = Talk()  # la de la última pregunta
        # Lo que espera a que se contesten unos cambios, y los ids que faltan por contestar.
        self._waiting: tuple[set[str], list[Call]] = (set(), [])

    def _offer(self, catalog: Catalog) -> None:
        """Las herramientas que ve el modelo. Un modelo pequeño se confunde con muchas: no se le
        ofrecen las que piden uno mayor (decisión 67)."""
        self.offered = catalog
        self.schema = response_schema(catalog)
        self.system = system_prompt(catalog)
        if isinstance(self.model, LlamaClient):
            # La parte fija del prompt se guarda procesada en el motor (decisión 50). Lo que
            # recuerda de la persona va detrás y no entra en la caché.
            self.model.prompt_prefix = self.system

    def _match_model(self) -> None:
        """En un equipo recién instalado, el modelo llega con el agente ya en marcha."""
        fitting = self.catalog.for_level(self._level())
        if fitting != self.offered:
            self._offer(fitting)

    def new_conversation(self) -> None:
        """Olvida lo que se estaba hablando en todas las ventanas (no la memoria)."""
        self.talks.clear()
        self._talk = Talk()

    def cancel(self) -> None:
        """Deja la pregunta en curso: el motor para de trabajar en ella."""
        if isinstance(self.model, LlamaClient):
            self.model.cancel()

    def prepare(self) -> None:
        """Carga ya el modelo, en segundo plano, para que la primera pregunta no espere."""
        self._match_model()
        if isinstance(self.model, LlamaClient) and not self.model.warm():
            threading.Thread(target=self.model.prepare, name="preparar", daemon=True).start()

    def prime(self) -> None:
        """Lee ya la conversación hasta aquí, en segundo plano, para la pregunta siguiente."""
        if isinstance(self.model, LlamaClient) and self._talk.turns and self.model.warm():
            # Con una pregunta vacía detrás: la plantilla de Qwen3 escribe la última respuesta
            # de otra forma si no le sigue nada, y lo leído no serviría para la pregunta real.
            messages = [*self._opening(self.memory.texts()), {"role": "user", "content": ""}]
            threading.Thread(
                target=self.model.prime, args=(messages,), name="leer", daemon=True
            ).start()

    def handle(
        self,
        request: str,
        progress: Progress | None = None,
        follow: bool = False,
        talk: str = "",
    ) -> Reply:
        """Contesta a una petición. `progress` recibe lo que va pasando, para enseñarlo:
        `{"consultando": qué}`, `{"consultado": datos}` y `{"parcial": texto}` (lo escrito
        hasta ahora). Con `follow` sigue la conversación anterior («¿y el disco?»); si no,
        empieza otra. `talk` es de qué ventana (decisión 76)."""
        self._match_model()
        self._talk = self.talks.open(talk, follow)
        reply = self._reply_to(request, progress)
        if reply.error is None:
            reply = self._offer_to_remember(request, reply)
            self._talk.note(request, reply.to_dict())
        return reply

    def _offer_to_remember(self, request: str, reply: Reply) -> Reply:
        """Ofrece recordar lo que la persona ha contado de sí al pedir otra cosa (decisión 78).
        Cada cosa se ofrece una sola vez, se conteste o no: insistir cansa."""
        tool = self.catalog.get("remember_preference")
        if tool is None or reply.pending or reply.several or not (facts := learnt(request)):
            return reply
        try:
            if self.suggestions.offers_memories:
                offered = self.suggestions.dismissed()
                remembered = self.memory.texts()
                for fact in facts:
                    if key(fact) not in offered and not is_known(fact, remembered):
                        self.suggestions.dismiss(key(fact))
                        offer = self._propose(Call(tool, {"preferencia": fact}))
                        return replace(reply, offer=offer)
        except SuggestionError:
            return reply
        except TOOL_FAILURES:
            return reply  # lo que ha pedido ya está contestado: esto puede esperar a otro día
        return reply

    def _reply_to(self, request: str, progress: Progress | None) -> Reply:
        if (quick := self._shortcut(request, progress)) is not None:
            return quick
        if (several := self._several(request, progress)) is not None:
            return several
        if isinstance(self.model, LlamaClient):
            self.model.start()
        # La memoria se lee en cada petición: lo olvidado deja de usarse al momento.
        # Las expresiones definidas se traducen en la petición y ya no se repiten en el sistema.
        asked, remembered = apply_memory(request, self.memory.texts())
        opening = self._opening(remembered)
        messages = [*opening, {"role": "user", "content": asked}]
        try:
            reply, said = self._answer(messages, progress)
        except ContextFullError as exc:
            if self._talk.turns:  # sin lo que se ha hablado antes, cabe
                self._talk.turns = []
                return self._reply_to(request, progress)
            return Reply(
                "Es demasiado texto para mí de una vez. Prueba con una pregunta más corta o "
                "quita algo de «Lo que recuerdo».",
                error=str(exc),
            )
        if said is not None:
            self._remember_turn([*messages[len(opening) :], {"role": "assistant", "content": said}])
        return reply

    def _shortcut(self, request: str, progress: Progress | None) -> Reply | None:
        """Atiende sin el modelo una frase clara del catálogo (decisión 72): al momento, sin
        equivocarse y aunque el modelo sea pequeño o no haya llegado todavía. None si no lo es."""
        asked = translate(request, self.memory.texts())[0]
        call = shortcut_call(asked, self.catalog)
        if call is None or call.tool is None:
            return None
        known = self.offered.get(call.tool.name) is not None
        turn = [{"role": "user", "content": asked}]
        if known:  # como si lo hubiera pedido el modelo, para que siga la conversación
            told = json.dumps({call.tool.name: call.arguments}, ensure_ascii=False)
            turn.append({"role": "assistant", "content": told})
        try:
            if call.tool.manifest.permission is Permission.READ:
                action, brief = self._consult(call, progress)
                if brief is None:
                    return None  # sin un texto que enseñar, que lo cuente el modelo
                reply = Reply(brief, (action,))
                if known:
                    result = {"role": "user", "content": f"Resultado de {action.tool}: {brief}"}
                    turn += [result, _said(brief)]
            else:
                reply = _to_confirm(self._propose(call))
        except NothingToDo as exc:
            self._remember_turn([turn[0], _said(str(exc))])
            return Reply(str(exc))
        except TOOL_FAILURES as exc:
            if not isinstance(exc, ArgumentError):
                return Reply("No puedo hacerlo ahora mismo.", error=str(exc))
            if known:
                return None  # que el modelo lo corrija o lo explique
            return Reply(f"No puedo hacerlo: {str(exc).rstrip('.')}.", error=str(exc))
        self._remember_turn(turn if known else [*turn, _said(reply.text)])
        return reply

    def _several(self, request: str, progress: Progress | None) -> Reply | None:
        """Atiende «pon el modo oscuro y baja el volumen»: cada cosa por su lado, y los cambios se
        confirman juntos o por separado (decisión 74). None si no está claro que sean varias."""
        asked, remembered = apply_memory(request, self.memory.texts())
        calls = self._orders(asked, self._opening(remembered))
        if calls is None:
            return None
        told: list[str] = []
        actions: list[Action] = []
        changes: list[Pending] = []
        later: list[tuple[Call, str]] = []
        # Los cambios, primero: así se sabe si abrir una ventana taparía la pregunta.
        for call in sorted(calls, key=lambda c: c.tool is not None and _reads(c.tool)):
            assert call.tool is not None
            try:
                if _reads(call.tool):
                    plan = call.tool.plan(call.arguments)
                    if changes and plan.opens_window:
                        later.append((call, plan.summary))
                        continue
                    action, brief = self._consult(call, progress)
                    actions.append(action)
                    told.append(brief or action.summary)
                else:
                    changes.append(self._propose(call))
            except NothingToDo as exc:
                told.append(str(exc))
            except TOOL_FAILURES as exc:  # las demás cosas se hacen igual
                told.append(f"{call.tool.manifest.title}: no puedo, {str(exc).rstrip('.')}.")
        said = " ".join(told)
        if changes:
            text = _to_confirm(changes[0]).text + "".join(f" {c.summary}" for c in changes[1:])
            one = changes[0] if len(changes) == 1 else None
            several = () if one else tuple(changes)
            after = " ".join(summary for _, summary in later)
            reply = Reply(text, tuple(actions), one, several=several, told=said, later=after)
            self._waiting = ({c.id for c in changes}, [call for call, _ in later])
        else:
            reply = Reply(said, tuple(actions))
        whole = f"{said} {reply.text}".strip() if changes else said
        self._remember_turn([{"role": "user", "content": asked}, _said(whole)])
        return reply

    def settled(self, ids: Sequence[str]) -> str:
        """Se han contestado estos cambios (sí o no). Si eran los últimos, hace lo que esperaba:
        «abre Firefox y baja el volumen» abre Firefox ahora. Devuelve lo que hay que contar."""
        missing, calls = self._waiting
        if not missing or not calls:
            return ""
        self._waiting = (missing - set(ids), calls)
        if self._waiting[0]:
            return ""
        self._waiting = (set(), [])
        told = []
        for call in calls:
            assert call.tool is not None
            try:
                action, brief = self._consult(call, None)
                told.append(brief or action.summary)
            except TOOL_FAILURES as exc:
                told.append(f"{call.tool.manifest.title}: no puedo, {str(exc).rstrip('.')}.")
        return " ".join(told)

    def _orders(self, asked: str, opening: list[dict[str, str]]) -> list[Call] | None:
        """Las llamadas de una petición que lleva varias. La primera tiene que ser una frase clara:
        «cada noche pon el modo oscuro y baja el volumen» es una sola cosa. De las demás, la que no
        se entienda con reglas se le pregunta al modelo; si no la resuelve con una herramienta,
        None: que vea la petición entera."""
        places = orders(asked)
        found: list[Call | str] = []
        at, action = 0, ""
        while at < len(places):
            start, clear, end = places[at][0], None, at
            for end in range(len(places), at, -1):  # lo más largo que se entienda junto
                clear = shortcut_call(asked[start : places[end - 1][1]], self.catalog)
                if clear is not None:
                    break
            part = asked[start : places[at][1]]
            if clear is None and found:  # «abre Firefox y Dolphin»: la misma acción
                clear = shortcut_call(f"{action} {part}", self.catalog)
            if clear is None and not found:
                return None  # sin nada claro delante, no se parte
            if clear is not None:
                action = verb(part) if shortcut_call(part, self.catalog) else action
            found.append(clear or part)
            at = end
        if len(found) < 2:
            return None
        calls = []
        for item in found:
            call = item if isinstance(item, Call) else self._one_call(item, opening)
            if call is None:
                return None
            calls.append(call)
        return calls

    def _one_call(self, part: str, opening: list[dict[str, str]]) -> Call | None:
        """El cambio que haría el modelo con una parte de la petición. Una consulta no vale: se
        haría sin que la persona viera qué ha entendido («abre Firefox y busca recetas»)."""
        if isinstance(self.model, LlamaClient):
            self.model.start()
        try:
            raw = self._ask([*opening, {"role": "user", "content": part}], None)
            call = parse_call(raw, self.offered)
        except (LlmError, CallError):
            return None
        if call.tool is None or call.tool.manifest.permission is Permission.READ:
            return None
        return call

    def _consult(self, call: Call, progress: Progress | None) -> tuple[Action, str | None]:
        """Ejecuta una herramienta de lectura. Devuelve lo que ha hecho y su texto corto."""
        assert call.tool is not None
        plan = call.tool.plan(call.arguments)
        if progress is not None:
            progress({"consultando": plan.summary})
        outcome = call.tool.apply(call.arguments, plan)
        action = Action(call.tool.name, call.arguments, outcome.result, plan.summary)
        return action, outcome.brief

    def _remember_turn(self, turn: list[dict[str, str]]) -> None:
        """Guarda la pregunta con lo que consultó, pero sin los datos: si el modelo solo viera
        su respuesta, a la siguiente se los inventaría, y si los viera, daría por buenos los de
        hace un rato. Así vuelve a mirar (y hay menos que leer)."""
        turn = [
            {**m, "content": RESULT.sub(rf"\1{ALREADY_TOLD}", m["content"], count=1)}
            if m["role"] == "user" and i > 0
            else m
            for i, m in enumerate(turn)
        ]

        def size(messages: list[dict[str, str]]) -> int:
            return sum(len(m["content"]) for m in messages)

        if size(turn) > MAX_CONVERSATION:  # muy larga: solo lo que pidió y lo que contestó
            turn = [turn[0], turn[-1]]
        self._talk.turns.append(turn)
        if sum(size(t) for t in self._talk.turns) > MAX_CONVERSATION:
            # Se deja solo la última, y no la que sobra: así no hay que releer casi todo en
            # cada pregunta a partir de aquí.
            self._talk.turns = [turn] if size(turn) <= MAX_CONVERSATION else []

    def _opening(self, remembered: list[str]) -> list[dict[str, str]]:
        """Las instrucciones, lo que recuerda de la persona y lo último que se ha hablado."""
        system = {"role": "system", "content": self.system + prompt_section(remembered)}
        return [system, *(message for turn in self._talk.turns for message in turn)]

    def _ask(self, messages: list[dict[str, str]], progress: Progress | None) -> str:
        if progress is None or not isinstance(self.model, StreamingModel):
            return self.model.chat(messages, self.schema)
        shown = ""

        def on_raw(raw: str) -> None:
            nonlocal shown
            text = HALF_ID.sub("", plain_names(partial_answer(raw) or "", self.catalog))
            if text and text != shown:
                shown = text
                progress({"parcial": text})

        return self.model.chat_stream(messages, self.schema, on_raw)

    def _answer(
        self, messages: list[dict[str, str]], progress: Progress | None
    ) -> tuple[Reply, str | None]:
        """La respuesta y, si vale para seguir la conversación, lo que contestó el modelo. Va
        añadiendo a `messages` lo que consulta."""
        actions: list[Action] = []
        invalid = 0
        rejected = 0  # llamadas válidas cuyos argumentos no acepta la herramienta
        last_rejection: str | None = None
        # Cada límite tiene su propio presupuesto: lecturas, JSON no válido y argumentos rechazados.
        for _ in range(MAX_STEPS + 2 * MAX_INVALID + 1):
            try:
                raw = self._ask(messages, progress)
            except ContextFullError:
                raise
            except NoModelError as exc:  # recién instalado: se explica, no es un error
                return Reply(str(exc), tuple(actions)), None
            except LlmError as exc:
                return Reply(
                    "No puedo hablar con la IA local ahora mismo.", tuple(actions), error=str(exc)
                ), None
            try:
                call = parse_call(raw, self.offered)
            except CallError as exc:
                if cut := partial_answer(raw):
                    # Era texto y ha llegado al tope de longitud: vale lo escrito. Volver a
                    # preguntar tardaría lo mismo y acabaría igual.
                    return Reply(plain_names(tidy_cut(cut), self.catalog), tuple(actions)), None
                invalid += 1
                if invalid > MAX_INVALID:
                    return Reply(
                        "No he sabido responder a eso. ¿Puedes decirlo de otra forma?",
                        tuple(actions),
                        error="; ".join(exc.errors),
                    ), None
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
                text = plain_names(call.text or "", self.catalog)
                return Reply(text, tuple(actions), error=last_rejection), raw
            if call.tool.manifest.permission is not Permission.READ:
                try:
                    pending = self._propose(call)
                except NothingToDo as exc:
                    return Reply(str(exc), tuple(actions)), _said(str(exc))["content"]
                except ArgumentError as exc:
                    # La herramienta no acepta esos argumentos (p. ej. una rutina semanal sin
                    # día): el modelo puede corregir la llamada. Nada se ha aplicado todavía.
                    # Los fallos del entorno no son ArgumentError y no se reintentan.
                    rejected += 1
                    last_rejection = str(exc)
                    why = f"{exc}. {exc.hint}" if exc.hint else str(exc)
                    if rejected > MAX_INVALID:
                        return Reply(
                            "No puedo preparar ese cambio ahora mismo.",
                            tuple(actions),
                            error=last_rejection,
                        ), None
                    messages += [
                        {"role": "assistant", "content": raw[:2000]},
                        {
                            "role": "user",
                            "content": f"{call.tool.name} no acepta esos argumentos: {why}. "
                            "Todavía no se ha hecho nada: no digas que está hecho. Corrige la "
                            "llamada o explica con texto qué falta. Si ninguna herramienta hace "
                            "lo que pide, dile que no puedes en vez de usar una parecida.",
                        },
                    ]
                    continue
                except TOOL_FAILURES as exc:
                    return Reply(
                        "No puedo preparar ese cambio ahora mismo.", tuple(actions), error=str(exc)
                    ), None
                return _to_confirm(pending, tuple(actions)), raw
            if len(actions) >= MAX_STEPS:
                return Reply(
                    "He hecho demasiadas consultas seguidas; para aquí.", tuple(actions)
                ), None
            try:
                action, brief = self._consult(call, progress)
            except TOOL_FAILURES as exc:
                action, brief = Action(call.tool.name, call.arguments, {"error": str(exc)}), None
            # Al modelo, lo justo: en CPU releer datos en bruto tarda más que contestar.
            told = brief or _short_json(action.result)
            if progress is not None and brief:
                # La persona ve ya los datos, sin esperar a que el modelo los redacte.
                progress({"consultado": brief})
            actions.append(action)
            messages += [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": f"Resultado de {call.tool.name}: {told}"},
            ]
        return Reply("No he podido terminar la respuesta.", tuple(actions)), None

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
        return _to_confirm(pending)

    def _propose(self, call: Call) -> Pending:
        assert call.tool is not None
        plan = call.tool.plan(call.arguments)
        if plan.already:
            raise NothingToDo(plan.already)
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
