"""Formato de herramientas, catálogo cerrado y validación de lo que dice el modelo."""

from __future__ import annotations

import json
import re
import shutil
import textwrap
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from soia_core.__main__ import main
from soia_core.catalog import (
    CallError,
    Catalog,
    CatalogError,
    argument_schemas,
    load_catalog,
    parse_call,
    repeatable,
    response_schema,
)
from soia_core.manifest import (
    ManifestError,
    Permission,
    parse_manifest,
    validate_arguments,
)
from soia_core.tool import Outcome, Plan, ToolError, check_outcome

FIXTURES = Path(__file__).parent / "fixtures"
GOOD = FIXTURES / "buenas"
REPO_TOOLS = Path(__file__).resolve().parents[2] / "tools"

BASE = {
    "nombre": "demo",
    "descripcion": "Demo.",
    "permiso": "leer",
    "reversible": True,
    "deshacer": "No cambia nada.",
}


# --- Manifiesto -----------------------------------------------------------------------------


def test_manifest_loads_with_arguments() -> None:
    manifest = parse_manifest(
        BASE | {"argumentos": {"n": {"tipo": "entero", "descripcion": "N.", "minimo": 1}}}
    )
    assert manifest.permission is Permission.READ and not manifest.permission.needs_confirmation
    assert manifest.argument("n") is not None


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"nombre": "Con Espacios"}, ".nombre"),
        ({"permiso": "root"}, ".permiso"),
        ({"descripcion": ""}, ".descripcion"),
        ({"deshacer": ""}, ".deshacer"),
        ({"extra": 1}, "claves desconocidas"),
        ({"reversible": False, "permiso": "usuario", "aviso": "Se pierde."}, "exige permiso"),
        ({"reversible": False, "permiso": "sistema"}, ".aviso"),
        ({"argumentos": {"x": {"tipo": "fecha", "descripcion": "X."}}}, ".tipo"),
        ({"argumentos": {"x": {"tipo": "texto"}}}, ".descripcion"),
        ({"argumentos": {"x": {"tipo": "texto", "descripcion": "X.", "minimo": 1}}}, ".minimo"),
        ({"argumentos": {"x": {"tipo": "argumentos", "descripcion": "X."}}}, ".de"),
        ({"argumentos": {"x": {"tipo": "texto", "descripcion": "X.", "de": "y"}}}, ".de"),
        (
            {"argumentos": {"x": {"tipo": "argumentos", "descripcion": "X.", "de": "y"}}},
            "obligatorio de tipo «herramienta»",
        ),
        (
            {"argumentos": {"x": {"tipo": "texto", "descripcion": "X.", "solo_si": "y"}}},
            ".solo_si",
        ),
        (
            {"argumentos": {"x": {"tipo": "texto", "descripcion": "X.", "solo_si": {"y": "a"}}}},
            "argumento obligatorio con la opción «a»",
        ),
        (
            {
                "argumentos": {
                    "x": {"tipo": "herramienta", "descripcion": "X.", "opciones": ["disk_usage"]}
                }
            },
            ".opciones",
        ),
    ],
)
def test_invalid_manifests_are_rejected(changes: dict[str, object], message: str) -> None:
    with pytest.raises(ManifestError) as exc:
        parse_manifest(BASE | changes)
    assert any(message in e for e in exc.value.errors)


def test_irreversible_needs_system_permission_and_warning() -> None:
    manifest = parse_manifest(
        BASE | {"permiso": "sistema", "reversible": False, "aviso": "Se borran los datos."}
    )
    assert manifest.permission.needs_restore_point and manifest.warning


def test_argument_validation() -> None:
    catalog = load_catalog(GOOD)
    echo = catalog.get("echo_text")
    assert echo is not None
    assert validate_arguments(echo.manifest, {"texto": "hola", "veces": 2}) == []
    assert validate_arguments(echo.manifest, {}) == ["falta el argumento obligatorio «texto»."]
    assert "desconocido" in validate_arguments(echo.manifest, {"texto": "a", "rm": "-rf"})[0]
    assert "máximo" in validate_arguments(echo.manifest, {"texto": "a", "veces": 9})[0]
    assert "entero" in validate_arguments(echo.manifest, {"texto": "a", "veces": 1.5})[0]
    assert "entero" in validate_arguments(echo.manifest, {"texto": "a", "veces": True})[0]
    assert "largo" in validate_arguments(echo.manifest, {"texto": "a" * 101})[0]


# --- Catálogo ----------------------------------------------------------------------------------


def test_catalog_loads_good_tools() -> None:
    catalog = load_catalog(GOOD)
    assert catalog.names == ["echo_text", "set_greeting"]


def test_repo_catalog_is_valid() -> None:
    """El catálogo real de tools/ (vacío o no) siempre tiene que cargar."""
    for tool in load_catalog(REPO_TOOLS).tools:
        # Sin `titulo`, la persona vería el id en inglés.
        assert tool.manifest.title != tool.name.replace("_", " "), tool.name


def _bad_tool(tmp_path: Path, tool_py: str, manifest_extra: str = "") -> Path:
    tool = tmp_path / "tools" / "bad"
    tool.mkdir(parents=True)
    (tool / "manifest.toml").write_text(
        'nombre = "bad"\ndescripcion = "Mala."\npermiso = "usuario"\nreversible = true\n'
        'deshacer = "Nada."\n' + manifest_extra,
        encoding="utf-8",
    )
    (tool / "tool.py").write_text(textwrap.dedent(tool_py), encoding="utf-8")
    return tmp_path / "tools"


@pytest.mark.parametrize(
    ("code", "what"),
    [
        ('import subprocess\nsubprocess.run(["bootc", "switch", "x"])\n', "origen del sistema"),
        ('PATH = "/etc/containers/policy.json"\n', "confianza en firmas"),
        ('import subprocess\nsubprocess.run("ls", shell=True)\n', "shell"),
        ("import os\nos.system('ls')\n", "shell"),
        ("eval('1+1')\n", "como código"),
    ],
)
def test_forbidden_tools_are_rejected(tmp_path: Path, code: str, what: str) -> None:
    with pytest.raises(CatalogError) as exc:
        load_catalog(_bad_tool(tmp_path, code))
    assert any(what in e for e in exc.value.errors)


def test_tool_without_functions_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(CatalogError) as exc:
        load_catalog(_bad_tool(tmp_path, "def plan(args):\n    return None\n"))
    assert any("apply()" in e for e in exc.value.errors)


def test_reserved_and_duplicated_names(tmp_path: Path) -> None:
    root = _bad_tool(tmp_path, "", "").parent / "tools"
    shutil.copytree(GOOD / "echo_text", root / "a")
    shutil.copytree(GOOD / "echo_text", root / "b")
    with pytest.raises(CatalogError) as exc:
        load_catalog(root)
    assert any("repetida" in e for e in exc.value.errors)


# --- Respuesta del modelo -----------------------------------------------------------------------


def test_response_schema_only_allows_catalog_tools() -> None:
    schema = response_schema(load_catalog(GOOD))
    options = schema["oneOf"]
    assert isinstance(options, list)
    names = [name for o in options for name in o["properties"]]
    assert names == ["responder", "echo_text", "set_greeting"]
    set_greeting = options[2]["properties"]["set_greeting"]
    assert set_greeting["additionalProperties"] is False
    assert set_greeting["properties"]["saludo"]["enum"] == ["Hola", "Buenas", "Qué tal"]
    json.dumps(schema)  # serializable para pasárselo a llama.cpp


def _routine_options() -> list[dict[str, Any]]:
    """El esquema de los argumentos de cada forma de llamar a create_routine."""
    options = response_schema(load_catalog(REPO_TOOLS))["oneOf"]
    assert isinstance(options, list)
    return [
        o["properties"]["create_routine"] for o in options if "create_routine" in o["properties"]
    ]


def test_routine_schema_has_the_arguments_of_the_repeated_tool() -> None:
    """Cada herramienta repetible va con SU esquema. Otro nombre cabe, pero sin argumentos: es
    como el modelo dice que falta una herramienta, y `plan()` lo rechaza."""
    catalog = load_catalog(REPO_TOOLS)
    seen = set()
    for option in _routine_options():
        properties = option["properties"]
        name = properties["herramienta"].get("const")
        if name is None:
            assert properties["herramienta"] == {"type": "string", "maxLength": 48}
            assert properties["argumentos"]["properties"] == {}
            assert properties["argumentos"]["additionalProperties"] is False
            continue
        tool = catalog.get(name)
        assert tool is not None
        assert properties["argumentos"] in argument_schemas(tool.manifest, catalog)
        assert "argumentos" in option["required"]
        seen.add(name)
    # Calculado, para que añadir una herramienta no obligue a tocar esta prueba.
    assert seen == {tool.name for tool in catalog.tools if repeatable(tool)}
    assert {"clean_downloads", "volume"} <= seen
    assert not {"create_routine", "disk_usage"} & seen


def test_routine_schema_keeps_the_conditional_arguments() -> None:
    """«Cada mañana, pon el volumen al 20»: el porcentaje va con «poner», y solo con él."""
    volume = [
        option["properties"]["argumentos"]
        for option in _routine_options()
        if option["properties"]["herramienta"].get("const") == "volume"
    ]
    by_action = {json.dumps(v["properties"]["accion"]): set(v["required"]) for v in volume}
    assert by_action.pop('{"const": "poner"}') == {"accion", "porcentaje"}
    assert list(by_action.values()) == [{"accion"}]


def test_routine_schema_requires_the_day_of_the_month_only_every_month() -> None:
    catalog = load_catalog(REPO_TOOLS)
    routine = catalog.get("create_routine")
    assert routine is not None
    every = routine.manifest.argument("cada")
    assert every is not None
    allowed: dict[object, set[object]] = {}
    for option in _routine_options():
        properties = option["properties"]
        values = properties["cada"].get("enum") or [properties["cada"]["const"]]
        assert ("dia_mes" in properties) == (values == ["mes"])
        assert set(option["required"]) == set(properties)  # nada se puede omitir
        allowed.setdefault(properties["herramienta"].get("const"), set()).update(values)
    # Cada herramienta se puede repetir con todas las opciones: no se pierde ninguna.
    assert all(values == set(every.options) for values in allowed.values())


def _routine(**changes: object) -> str:
    arguments: dict[str, object] = {
        "nombre": "Ahorro",
        "herramienta": "power_profile",
        "argumentos": {"perfil": "ahorro"},
        "cada": "sábado",
        "hora": "10:00",
    }
    arguments = {k: v for k, v in (arguments | changes).items() if v is not None}
    return json.dumps({"create_routine": arguments})


def test_parse_call_checks_the_repeated_tool() -> None:
    catalog = load_catalog(REPO_TOOLS)
    call = parse_call(_routine(), catalog)
    assert call.arguments["argumentos"] == {"perfil": "ahorro"}
    for changes, error in (
        ({"argumentos": {}}, "falta el argumento obligatorio «perfil»"),
        ({"argumentos": {"perfil": "turbo"}}, "debe ser uno de"),
        ({"argumentos": {"modo": "oscuro"}}, "desconocido «modo»"),
        ({"argumentos": '{"perfil": "ahorro"}'}, "debe ser un objeto"),
        ({"argumentos": None}, "falta el argumento obligatorio «argumentos»"),
        ({"cada": "mes"}, "falta el argumento obligatorio «dia_mes»"),
        ({"cada": "mes", "dia_mes": 31}, "como máximo 28"),
        ({"dia_mes": 3}, "solo va con cada = «mes»"),
        ({"cada": "semana"}, "debe ser uno de"),
    ):
        with pytest.raises(CallError, match=re.escape(error)):
            parse_call(_routine(**changes), catalog)


def test_parse_call_valid_and_text() -> None:
    catalog = load_catalog(GOOD)
    call = parse_call('{"echo_text": {"texto": "hola"}}', catalog)
    assert call.tool is not None and call.tool.name == "echo_text"
    text = parse_call('{"responder": "Hola"}', catalog)
    assert text.tool is None and text.text == "Hola"


@pytest.mark.parametrize(
    "response",
    [
        "rm -rf /",  # texto libre: jamás se ejecuta, simplemente no es una llamada
        '{"shell": {"cmd": "ls"}}',
        '{"echo_text": {"texto": "a", "extra": 1}}',
        '{"echo_text": "texto"}',
        '{"herramienta": "echo_text", "argumentos": {"texto": "a"}}',
        '{"echo_text": {"texto": "a"}, "luego": "x"}',
        '{"echo_text": {"texto": "a", "veces": NaN}}',
        '{"echo_text": {"texto": "}}</think>   {"}}',  # restos de la plantilla de chat
        '{"responder": 1}',
        "{}",
        "[]",
    ],
)
def test_parse_call_rejects_anything_else(response: str) -> None:
    with pytest.raises(CallError):
        parse_call(response, load_catalog(GOOD))


# --- Plan / apply / undo -----------------------------------------------------------------------


def test_reversible_tool_round_trip(tmp_path: Path) -> None:
    catalog = load_catalog(GOOD)
    config = tmp_path / "saludo.txt"
    config.write_text("Hola", encoding="utf-8")
    call = parse_call(
        json.dumps(
            {
                "set_greeting": {"saludo": "Buenas", "archivo": str(config)},
            }
        ),
        catalog,
    )
    assert call.tool is not None and call.tool.manifest.permission.needs_confirmation
    plan = call.tool.plan(call.arguments)
    assert config.read_text(encoding="utf-8") == "Hola"  # plan() no toca nada
    assert plan.undo_data is not None  # instantánea del estado anterior
    check_outcome(call.tool, call.tool.apply(call.arguments, plan), plan)
    assert config.read_text(encoding="utf-8") == "Buenas"
    call.tool.undo(plan.undo_data)
    assert config.read_text(encoding="utf-8") == "Hola"


def test_reversible_tool_must_return_undo_data() -> None:
    tool = load_catalog(GOOD).get("set_greeting")
    assert tool is not None
    with pytest.raises(ToolError):
        check_outcome(tool, Outcome(result={}))
    with pytest.raises(ToolError):
        check_outcome(tool, Outcome(result={}), Plan(summary="sin instantánea"))


# --- Línea de órdenes ---------------------------------------------------------------------------


def test_cli_check_and_schema(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["comprobar", "--herramientas", str(GOOD)]) == 0
    assert "2 herramientas" in capsys.readouterr().out
    assert main(["esquema", "--herramientas", str(GOOD)]) == 0
    assert '"oneOf"' in capsys.readouterr().out


def test_cli_check_fails_on_bad_catalog(tmp_path: Path) -> None:
    assert main(["comprobar", "--herramientas", str(_bad_tool(tmp_path, "eval('x')\n"))]) == 1


# --- Principio 2 ------------------------------------------------------------------------------


def test_core_does_not_import_network_libraries() -> None:
    """Sin librerías de red; los sockets solo en llm.py, daemon.py, installer.py y voice.py, y
    solo AF_UNIX. (El instalador usa la red a través de `flatpak`, en otro proceso y servicio.)"""
    banned = ("requests", "httpx", "aiohttp", "urllib3", "urllib.request")
    socket_allowed = {"llm.py", "daemon.py", "installer.py", "voice.py"}
    package = Path(__file__).resolve().parents[1] / "soia_core"
    for source in package.rglob("*.py"):
        text = source.read_text(encoding="utf-8")
        for name in banned:
            assert f"import {name}" not in text and f"from {name} " not in text, (source, name)
        assert "AF_INET" not in text, source  # nunca TCP/UDP
        if source.name not in socket_allowed:
            for name in ("socket", "http.client", "socketserver"):
                assert f"import {name}" not in text, (source, name)


# --- Herramientas según el modelo (decisión 67) ------------------------------------------------


def test_a_small_model_is_offered_fewer_tools() -> None:
    small, large = load_catalog(GOOD).tools
    large = replace(large, manifest=replace(large.manifest, min_level="medio"))
    catalog = Catalog((small, large))
    assert catalog.for_level("basico").names == [small.name]
    for level in ("medio", "maximo", None, "otro"):  # sin saber cuál es, todas
        assert catalog.for_level(level).names == [small.name, large.name]


def test_the_minimum_level_has_to_exist() -> None:
    assert parse_manifest(BASE).min_level == "basico"
    assert parse_manifest(BASE | {"nivel_minimo": "medio"}).min_level == "medio"
    with pytest.raises(ManifestError, match="nivel_minimo"):
        parse_manifest(BASE | {"nivel_minimo": "enorme"})
