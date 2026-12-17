"""Formato de herramientas, catálogo cerrado y validación de lo que dice el modelo."""

from __future__ import annotations

import json
import shutil
import textwrap
from pathlib import Path

import pytest

from soia_core.__main__ import main
from soia_core.catalog import (
    CallError,
    CatalogError,
    load_catalog,
    parse_call,
    response_schema,
)
from soia_core.manifest import ManifestError, Permission, parse_manifest, validate_arguments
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
    load_catalog(REPO_TOOLS)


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
    names = [o["properties"]["herramienta"]["const"] for o in options]
    assert names == ["responder", "echo_text", "set_greeting"]
    set_greeting = options[2]["properties"]["argumentos"]
    assert set_greeting["additionalProperties"] is False
    assert set_greeting["properties"]["saludo"]["enum"] == ["Hola", "Buenas", "Qué tal"]
    json.dumps(schema)  # serializable para pasárselo a llama.cpp


def test_parse_call_valid_and_text() -> None:
    catalog = load_catalog(GOOD)
    call = parse_call('{"herramienta": "echo_text", "argumentos": {"texto": "hola"}}', catalog)
    assert call.tool is not None and call.tool.name == "echo_text"
    text = parse_call('{"herramienta": "responder", "argumentos": {"texto": "Hola"}}', catalog)
    assert text.tool is None and text.text == "Hola"


@pytest.mark.parametrize(
    "response",
    [
        "rm -rf /",  # texto libre: jamás se ejecuta, simplemente no es una llamada
        '{"herramienta": "shell", "argumentos": {"cmd": "ls"}}',
        '{"herramienta": "echo_text", "argumentos": {"texto": "a", "extra": 1}}',
        '{"herramienta": "echo_text", "argumentos": "texto"}',
        '{"herramienta": "echo_text"}',
        '{"herramienta": "echo_text", "argumentos": {"texto": "a"}, "luego": "x"}',
        '{"herramienta": "echo_text", "argumentos": {"texto": "a", "veces": NaN}}',
        '{"herramienta": "responder", "argumentos": {"texto": 1}}',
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
                "herramienta": "set_greeting",
                "argumentos": {"saludo": "Buenas", "archivo": str(config)},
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
