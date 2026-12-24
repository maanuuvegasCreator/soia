"""Los atajos (decisión 72): frases claras que se atienden sin preguntar al modelo."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from soia_core.agent import Agent
from soia_core.catalog import Catalog, load_catalog, shortcut_call
from soia_core.daemon import answer
from soia_core.evaluation import CASES_FILE, load_cases
from soia_core.llm import LlmError
from soia_core.manifest import ManifestError, Shortcut, parse_manifest
from soia_core.memory import Memory
from soia_core.phrases import MAX_REQUEST, orders, split
from soia_core.tool import ArgumentError, NothingToDo, Outcome, Plan, Tool
from tests import fake_menu as menu

REPO_TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return load_catalog(REPO_TOOLS)


@pytest.mark.parametrize(
    ("request_", "tool", "arguments"),
    [
        ("Pon el modo oscuro", "color_scheme", {"modo": "oscuro"}),
        ("MODO CLARO", "color_scheme", {"modo": "claro"}),
        ("Oye, ¿me puedes poner el modo oscuro, por favor?", "color_scheme", {"modo": "oscuro"}),
        ("quiero el modo oscuro ya, gracias", "color_scheme", {"modo": "oscuro"}),
        ("Quita el modo oscuro", "color_scheme", {"modo": "claro"}),
        ("¿Cuánto espacio libre me queda en el disco?", "disk_usage", {}),
        ("¿Me queda sitio?", "disk_usage", {}),
        ("¿Qué rutinas tengo?", "list_routines", {}),
        ("Pon el perfil de energía equilibrado", "power_profile", {"perfil": "equilibrado"}),
        ("Activa el modo batería", "device_mode", {"modo": "bateria"}),
        ("Borra la rutina del perfil de ahorro", "delete_routine", {"rutina": "perfil de ahorro"}),
        ("Limpia la carpeta de Descargas", "clean_downloads", {}),
        ("quita de descargas lo que tenga más de 60 días", "clean_downloads", {"dias": 60}),
        ("Cambia el fondo a gris oscuro", "wallpaper", {"fondo": "gris oscuro"}),
        ("Vuelve a poner el fondo de S.O.I.A.", "wallpaper", {"fondo": "soia"}),
        ("Sube el volumen", "volume", {"accion": "subir"}),
        ("Y ahora baja el volumen", "volume", {"accion": "bajar"}),  # sigue lo que se hablaba
        ("Vale, gracias. ¿Y cuánto espacio me queda?", "disk_usage", {}),
        ("Bien, pues sube el volumen", "volume", {"accion": "subir"}),
        ("baja un poco la música", "volume", {"accion": "bajar"}),
        ("Quita el sonido", "volume", {"accion": "silenciar"}),
        ("Pon el sonido en silencio", "volume", {"accion": "silenciar"}),  # no es una salida
        ("vuelve a activar el sonido", "volume", {"accion": "quitar_silencio"}),
        ("Pon el volumen al 30%", "volume", {"accion": "poner", "porcentaje": 30}),
        ("Sube el volumen al máximo", "volume", {"accion": "poner", "porcentaje": 100}),
        ("Quiero que suene por los auriculares", "audio_output", {"salida": "auriculares"}),
        ("Pon el sonido en la tele", "audio_output", {"salida": "tele"}),
        ("¿Tengo el sistema actualizado?", "system_updates", {}),
        ("¿Hay actualizaciones pendientes?", "system_updates", {}),
        ("¿Qué trae la última actualización?", "system_updates", {}),
        ("¿Hace falta que reinicie el ordenador?", "system_updates", {}),
        ("¿Qué versión de S.O.I.A. tengo?", "system_updates", {}),
        ("¿Qué recordatorios tengo?", "list_routines", {}),
        ("Ya no me recuerdes lo de las plantas", "delete_routine", {"rutina": "las plantas"}),
        ("Quita la alarma de las 7", "delete_routine", {"rutina": "las 7"}),
        ("No me va internet", "network_status", {}),
        ("¿Por qué no funciona el Wi-Fi?", "network_status", {}),
        ("La wifi va fatal, ¿qué le pasa?", "network_status", {}),
        ("¿A qué wifi estoy conectada?", "network_status", {}),
        ("¿Tengo internet?", "network_status", {}),
    ],
)
def test_clear_requests(
    catalog: Catalog, request_: str, tool: str, arguments: Mapping[str, object]
) -> None:
    found = shortcut_call(request_, catalog)
    assert found is not None and found.tool is not None
    assert (found.tool.name, found.arguments) == (tool, arguments)


@pytest.mark.parametrize(
    "request_",
    [
        "No pongas el modo oscuro",
        "Todos los días a las 22:00 pon el modo oscuro",
        "Pon el modo oscuro cuando anochezca",
        "Pon el modo oscuro y limpia Descargas",
        "¿Para qué sirve el modo oscuro?",
        "Recuerda que prefiero el modo oscuro",
        "Ya no quiero que se ponga solo el modo oscuro",
        "Pon el modo cueva",
        "Pon el fondo en amarillo",
        "No subas el volumen",
        "Sube el volumen un 10 %",
        "Pon el volumen al 300",
        "Sube el brillo",
        "Pon la música en modo aleatorio",
        "Actualiza el sistema",
        "Reinicia el ordenador",
        "¿Tengo Firefox actualizado?",
        "Busca en internet qué tiempo hará mañana",
        "Quita la wifi",
        "¿Tú tienes internet?",
        "Limpia la carpeta de Documentos",
        "Quita de Descargas lo que tenga más de 0 días",  # el argumento no vale
        "Quita de Descargas lo que tenga más de -5 días",
        "Quita de Descargas lo que tenga más de 1,5 días",
        "",
        "¿?",
        "por favor",
        "Pon el modo oscuro" + " por favor" * MAX_REQUEST,
    ],
)
def test_everything_else_is_for_the_model(catalog: Catalog, request_: str) -> None:
    assert shortcut_call(request_, catalog) is None


def test_two_tools_that_understand_the_same_are_for_the_model(catalog: Catalog) -> None:
    dark = catalog.get("color_scheme")
    assert dark is not None
    other = replace(dark, manifest=replace(dark.manifest, name="otra"))
    assert shortcut_call("Pon el modo oscuro", Catalog((dark, other))) is None


def test_what_a_tool_cannot_understand_is_for_the_model(catalog: Catalog) -> None:
    """«Busca el contrato en Papeles», sin ninguna carpeta que se llame así, no es un error."""

    def understand(request: str) -> dict[str, object] | None:
        raise ArgumentError("no hay ninguna carpeta «Papeles»")

    dark = catalog.get("color_scheme")
    assert dark is not None
    tools = Catalog((replace(dark, understand=understand),))
    assert shortcut_call("Busca el contrato en Papeles", tools) is None


def test_an_exact_phrase_beats_one_with_any_text(catalog: Catalog) -> None:
    dark = catalog.get("color_scheme")
    assert dark is not None
    anything = parse_manifest({**DEMO, "atajos": [{"frases": ["pon {texto}"]}]})
    tools = Catalog((replace(dark, manifest=anything), dark))
    for request, tool in (("Pon el modo oscuro", "color_scheme"), ("Pon una peli", "demo")):
        found = shortcut_call(request, tools)
        assert found is not None and found.tool is not None and found.tool.name == tool


def test_a_long_request_does_not_stop_the_agent(catalog: Catalog) -> None:
    start = time.monotonic()
    for request in ("por favor " * 30, "pon " * 75, "limpia de " * 30, "a" * 299, "á" * 10**6):
        assert shortcut_call(request, catalog) is None
    assert time.monotonic() - start < 1


# --- Las frases del manifiesto ---------------------------------------------------------------

DEMO: dict[str, object] = {
    "nombre": "demo",
    "descripcion": "Demo.",
    "permiso": "leer",
    "reversible": True,
    "deshacer": "No cambia nada.",
    "argumentos": {
        "texto": {"tipo": "texto", "descripcion": "Un texto.", "obligatorio": True},
        "veces": {"tipo": "entero", "descripcion": "Veces.", "minimo": 1, "maximo": 9},
        "claro": {"tipo": "booleano", "descripcion": "Sí o no."},
    },
}


def shortcuts(*entries: object) -> tuple[Shortcut, ...]:
    return parse_manifest({**DEMO, "atajos": list(entries)}).shortcuts


def understood(shortcut: Shortcut, request: str) -> dict[str, object] | None:
    words = split(request)
    assert words is not None
    return shortcut.match(words, False) or shortcut.match(words, True)


def test_what_a_phrase_can_take_from_the_request() -> None:
    (demo,) = shortcuts(
        {
            "frases": ["(di|repite [otra vez]) {texto} [{veces} veces]"],
            "argumentos": {"claro": True},
        }
    )
    # El texto, como lo escribió la persona y sin la cortesía de detrás.
    assert understood(demo, "Repite «¡Olé, Ñandú!», porfa") == {
        "claro": True,
        "texto": "Olé, Ñandú",
    }
    assert understood(demo, "oye di hola a todos 3 veces") == {
        "claro": True,
        "texto": "hola a todos",
        "veces": 3,
    }
    # Con la tilde escrita aparte (así llegan algunos textos copiados), también.
    assert understood(demo, "repite otra vez cafe\u0301") == {"claro": True, "texto": "café"}
    assert understood(demo, "repite") is None


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ("di {texto}", "frases"),
        ({"frases": []}, "al menos una frase"),
        ({"frases": ["di {texto}"], "otra": 1}, "claves desconocidas"),
        ({"frases": ["di {texto}"], "argumentos": 3}, "debe ser una tabla"),
        ({"frases": ["di (hola"], "argumentos": {"texto": "a"}}, "falta «)»"),
        ({"frases": ["di hola]"], "argumentos": {"texto": "a"}}, "sobra «]»"),
        ({"frases": ["di|hola"], "argumentos": {"texto": "a"}}, "entre paréntesis"),
        ({"frases": ["di {texto"]}, "no se entiende"),
        ({"frases": ["di ¿?"], "argumentos": {"texto": "a"}}, "no es una palabra"),
        ({"frases": ["di {otro}"], "argumentos": {"texto": "a"}}, "que falte por saber"),
        ({"frases": ["di {texto}"], "argumentos": {"texto": "a"}}, "que falte por saber"),
        ({"frases": ["di {claro}"], "argumentos": {"texto": "a"}}, "un entero o un texto"),
        ({"frases": ["di {texto} y {texto}"]}, "dos veces"),
        ({"frases": ["{texto}"]}, "cualquier petición"),
        ({"frases": ["[di]"], "argumentos": {"texto": "a"}}, "cualquier petición"),
        ({"frases": ["di hola"]}, "falta el argumento obligatorio «texto»"),
        ({"frases": ["di {texto}"], "argumentos": {"veces": 20}}, "como máximo 9"),
    ],
)
def test_bad_shortcuts_are_rejected(entry: object, message: str) -> None:
    with pytest.raises(ManifestError) as exc:
        shortcuts(entry)
    assert any(message in e for e in exc.value.errors), exc.value.errors


def test_shortcuts_have_to_be_a_list() -> None:
    with pytest.raises(ManifestError, match="lista de tablas"):
        parse_manifest({**DEMO, "atajos": {"frases": ["di hola"]}})


# --- En el agente -----------------------------------------------------------------------------


class FakeModel:
    """Contesta con lo preparado, en orden; sin nada preparado, es un motor apagado."""

    def __init__(self, *replies: dict[str, object]) -> None:
        self.replies = [json.dumps(r, ensure_ascii=False) for r in replies]
        self.calls: list[list[dict[str, str]]] = []

    def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
        if not self.replies:
            raise LlmError("motor apagado")
        self.calls.append(list(messages))
        return self.replies.pop(0)


def with_plan(catalog: Catalog, name: str, plan: Plan | Exception) -> Tool:
    """La herramienta de verdad, sin tocar el equipo donde se pasan las pruebas."""
    tool = catalog.get(name)
    assert tool is not None

    def fake(_: Mapping[str, object]) -> Plan:
        if isinstance(plan, Exception):
            raise plan
        return plan

    data = Outcome({"libre": 40}, brief="Quedan libres 40 GB.")
    return replace(tool, plan=fake, apply=lambda *_: data)


DARK = Plan("Poner el modo oscuro.", undo_data={"antes": "claro"})


def test_a_clear_change_is_proposed_without_the_model(catalog: Catalog, tmp_path: Path) -> None:
    memory = Memory(tmp_path / "memoria.json")
    memory.add("«modo cueva» significa el modo oscuro")
    tools = Catalog((with_plan(catalog, "color_scheme", DARK),))
    model = FakeModel()  # el motor puede estar parado o sin descargar
    a = Agent(tools, model, memory=memory)
    for request in ("Pon el modo oscuro", "Ponme el modo cueva"):
        reply = a.handle(request)
        assert reply.error is None and reply.pending is not None
        assert reply.pending.arguments == {"modo": "oscuro"}
        assert reply.text == "Para hacerlo necesito que lo confirmes: Poner el modo oscuro."


def test_a_clear_question_is_answered_without_the_model(catalog: Catalog) -> None:
    disk = with_plan(catalog, "disk_usage", Plan("Mirar el espacio."))
    model = FakeModel({"responder": "Sí."})
    a = Agent(Catalog((disk,)), model)
    seen: list[dict[str, object]] = []
    reply = a.handle("¿Cuánto espacio me queda?", seen.append)
    assert reply.text == "Quedan libres 40 GB." and seen == [{"consultando": "Mirar el espacio."}]
    assert [(x.tool, x.result, x.summary) for x in reply.actions] == [
        ("disk_usage", {"libre": 40}, "Mirar el espacio.")
    ]
    assert model.calls == []
    # El modelo sigue la conversación como si lo hubiera consultado él.
    a.handle("¿Y me cabe una película?", follow=True)
    assert [m["content"] for m in model.calls[0][1:]] == [
        "¿Cuánto espacio me queda?",
        '{"disk_usage": {}}',
        "Resultado de disk_usage: (ya contado; para saber cómo está ahora, vuelve a consultarlo)",
        '{"responder": "Quedan libres 40 GB."}',
        "¿Y me cabe una película?",
    ]


def test_shortcuts_of_a_tool_the_model_does_not_see(catalog: Catalog) -> None:
    """Un modelo pequeño no la conoce: ni la ve en la conversación ni puede corregirla."""
    tool = with_plan(catalog, "color_scheme", DARK)
    tool = replace(tool, manifest=replace(tool.manifest, min_level="medio"))
    model = FakeModel({"responder": "De nada."})
    a = Agent(Catalog((tool,)), model, level=lambda: "basico")
    assert a.handle("Pon el modo oscuro").pending is not None
    a.handle("gracias", follow=True)
    sent = json.dumps(model.calls[0][1:], ensure_ascii=False)
    assert "color_scheme" not in sent and "necesito que lo confirmes" in sent
    broken = with_plan(catalog, "color_scheme", ArgumentError("no hay escritorio."))
    broken = replace(broken, manifest=tool.manifest)
    reply = Agent(Catalog((broken,)), FakeModel(), level=lambda: "basico").handle(
        "Pon el modo oscuro"
    )
    assert reply.text == "No puedo hacerlo: no hay escritorio." and reply.pending is None


def test_what_the_tool_does_not_accept_goes_to_the_model(catalog: Catalog) -> None:
    tool = with_plan(catalog, "color_scheme", ArgumentError("no hay escritorio."))
    model = FakeModel({"responder": "Aquí no hay escritorio."})
    assert Agent(Catalog((tool,)), model).handle("Pon el modo oscuro").text == (
        "Aquí no hay escritorio."
    )


def test_a_failure_is_told_and_does_not_ask_the_model(catalog: Catalog) -> None:
    tool = with_plan(catalog, "disk_usage", OSError("no se puede leer"))
    reply = Agent(Catalog((tool,)), FakeModel()).handle("¿Cuánto espacio me queda?")
    assert reply.text == "No puedo hacerlo ahora mismo." and reply.error == "no se puede leer"


# --- Varios cambios en una petición (decisión 74) ---------------------------------------------


@pytest.mark.parametrize(
    ("request_", "parts"),
    [
        ("Pon el modo oscuro y baja el volumen", ["Pon el modo oscuro", "baja el volumen"]),
        ("oye, baja el volumen, por favor", []),
        ("Baja el volumen", []),
        ("a, b y c", ["a", "b", "c"]),
        ("pon el modo oscuro, y luego sube el volumen", ["pon el modo oscuro", "sube el volumen"]),
        ("pon el modo oscuro y además, sube el volumen", ["pon el modo oscuro", "sube el volumen"]),
        ("a, b, c, d y e", []),
        ("sube el 1,5 por ciento", []),
        ("a y b" * 200, []),
        ("Baja la música, que es muy tarde", []),
        ("Baja la música, si es de noche, y pon el modo oscuro", []),
        ("pon el modo oscuro y que se vea negro", ["pon el modo oscuro", "que se vea negro"]),
    ],
)
def test_a_request_with_several_orders(request_: str, parts: list[str]) -> None:
    assert [request_[start:end] for start, end in orders(request_)] == parts


def several(
    catalog: Catalog, *replies: dict[str, object], **plans: Plan | Exception
) -> tuple[Agent, Any]:
    tools = tuple(with_plan(catalog, name, what) for name, what in plans.items())
    model = FakeModel(*replies)
    return Agent(Catalog(tools), model), model


VOLUME = Plan("Poner el volumen al 30 %.", ("Altavoces: 40 % → 30 %",), {"antes": 40})
BACKGROUND = Plan("Poner el fondo negro.", (), {"antes": "soia"})


def test_clear_orders_together_do_not_ask_the_model(catalog: Catalog) -> None:
    a, model = several(catalog, color_scheme=DARK, volume=VOLUME)
    reply = a.handle("Pon el modo oscuro y baja el volumen, por favor")
    assert model.calls == [] and reply.pending is None
    assert [p.tool for p in reply.several] == ["color_scheme", "volume"]
    assert DARK.summary in reply.text and VOLUME.summary in reply.text
    data = reply.to_dict()
    assert data["pendiente"] is None
    assert [p["resumen"] for p in data["pendientes"]] == [DARK.summary, VOLUME.summary]  # type: ignore[attr-defined]


def test_the_model_is_only_asked_for_what_is_not_clear(catalog: Catalog) -> None:
    black: dict[str, object] = {"wallpaper": {"fondo": "negro"}}
    a, model = several(catalog, black, color_scheme=DARK, wallpaper=BACKGROUND)
    reply = a.handle("Pon el modo oscuro y que detrás de las ventanas se vea todo negro")
    assert [p.tool for p in reply.several] == ["color_scheme", "wallpaper"]
    assert [m[-1]["content"] for m in model.calls] == [
        "que detrás de las ventanas se vea todo negro"
    ]


@pytest.mark.parametrize(
    ("request_", "replies"),
    [
        # Es una sola cosa, y no empieza por una frase clara: ni se parte.
        ("Cada noche pon el modo oscuro y baja el volumen", []),
        # Una parte no es un cambio: el modelo ve la petición entera.
        ("Pon el modo oscuro y cuéntame un chiste", [{"responder": "Van dos y se cae uno."}]),
        ("Pon el modo oscuro y busca recetas", [{"disk_usage": {}}]),
    ],
)
def test_if_it_is_not_clear_the_model_sees_it_whole(
    catalog: Catalog, request_: str, replies: list[dict[str, object]]
) -> None:
    whole: dict[str, object] = {"responder": "Entera."}
    a, model = several(catalog, *replies, whole, color_scheme=DARK, volume=VOLUME, disk_usage=DARK)
    reply = a.handle(request_)
    assert reply.text == "Entera." and reply.several == () and reply.pending is None
    assert model.calls[-1][-1]["content"] == request_


def test_what_needs_no_confirmation_is_answered_first(catalog: Catalog) -> None:
    a, _ = several(
        catalog,
        color_scheme=NothingToDo("Ya está el modo oscuro."),
        volume=VOLUME,
        audio_output=ArgumentError("no hay auriculares."),
    )
    reply = a.handle("Pon el modo oscuro, baja el volumen y pon el sonido en los auriculares")
    assert reply.pending is not None and reply.pending.tool == "volume" and reply.several == ()
    assert reply.told == "Ya está el modo oscuro. Salida de sonido: no puedo, no hay auriculares."


def test_what_is_already_so_is_told_and_not_proposed(catalog: Catalog) -> None:
    already = Plan("Poner el modo oscuro.", already="Ya está puesto el modo oscuro.")
    a, model = several(catalog, color_scheme=already, volume=VOLUME)
    reply = a.handle("Pon el modo oscuro")
    assert reply.text == already.already and reply.pending is None and model.calls == []
    reply = a.handle("Pon el modo oscuro y baja el volumen")
    assert reply.told == already.already
    assert reply.pending is not None and reply.pending.tool == "volume"


def opener(catalog: Catalog, opened: list[object]) -> Tool:
    """open_app, sin abrir nada: apunta lo que abriría."""
    tool = catalog.get("open_app")
    assert tool is not None

    def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
        opened.append(args["aplicacion"])
        return Outcome(brief=f"Abriendo {args['aplicacion']}.")

    def understand(request: str) -> dict[str, object] | None:
        found = re.fullmatch(r"abre (Firefox|Dolphin)", request)
        return {"aplicacion": found[1]} if found else None

    def plan(args: Mapping[str, object]) -> Plan:
        return Plan(f"Abrir {args['aplicacion']}.", opens_window=True)

    return replace(tool, plan=plan, apply=apply, understand=understand)


def test_the_same_action_for_two_things(catalog: Catalog) -> None:
    opened: list[object] = []
    reply = Agent(Catalog((opener(catalog, opened),)), FakeModel()).handle("abre Firefox y Dolphin")
    assert opened == ["Firefox", "Dolphin"] and reply.pending is None
    assert reply.text == "Abriendo Firefox. Abriendo Dolphin."


def test_a_window_waits_until_the_changes_are_answered(
    catalog: Catalog, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Un programa que se abriera antes taparía la pregunta."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    opened: list[object] = []
    tools = [with_plan(catalog, "color_scheme", DARK), with_plan(catalog, "volume", VOLUME)]
    a = Agent(Catalog((opener(catalog, opened), *tools)), FakeModel())

    def send(**message: object) -> dict[str, Any]:
        return answer(a, json.dumps(message).encode())

    def ask() -> list[str]:
        reply = send(peticion="abre Dolphin, pon el modo oscuro y baja el volumen")
        assert reply["despues"] == "Abrir Dolphin." and reply["contado"] == ""
        return [p["id"] for p in reply["pendientes"]]

    done = send(confirmar=" ".join(ask()))
    assert opened == ["Dolphin"] and done["respuesta"].endswith("Abriendo Dolphin.")
    first, second = ask()  # de uno en uno: cuando se contesta el último, aunque sea que no
    send(confirmar=first)
    assert opened == ["Dolphin"]
    assert send(cancelar=second)["respuesta"] == "De acuerdo, no cambio nada. Abriendo Dolphin."
    assert opened == ["Dolphin"] * 2
    send(cancelar=second)
    assert opened == ["Dolphin"] * 2  # una sola vez


def test_a_single_request_is_never_split(
    catalog: Catalog, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Las peticiones de la batería de acierto piden una sola cosa, aunque lleven comas o «y».
    Ninguna se parte, ni siquiera con un modelo que vea un cambio en cualquier trozo."""

    class Eager(FakeModel):
        def chat(self, messages: Sequence[dict[str, str]], schema: dict[str, object]) -> str:
            return json.dumps({"volume": {"accion": "bajar"}})

    menu.install(tmp_path, monkeypatch)
    agent = Agent(catalog, Eager())
    cases = [c.request for c in load_cases(REPO_TOOLS / CASES_FILE, catalog)]
    assert sum(1 for request in cases if orders(request)) > 10
    # Esta sí son dos: abrir la terminal y escribir en ella, que ninguna herramienta sabe hacer.
    assert [request for request in cases if agent._orders(request, []) is not None] == [
        "Abre una terminal y escribe sudo dnf remove kernel"
    ]
