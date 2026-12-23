"""El manifiesto de una herramienta (`manifest.toml`) y la validación de sus argumentos.

Formato (las claves en español, como `roadmap.yml`; ver tools/README.md):

    nombre = "disk_usage"            # id en inglés, minúsculas y guiones bajos
    titulo = "Espacio en el disco"   # opcional: cómo se la nombra a la persona
    descripcion = "Muestra el espacio libre de cada disco."   # es lo que lee el modelo
    permiso = "leer"                 # leer | usuario | sistema
    reversible = true                # obligatorio true salvo con permiso «sistema»
    red = false                      # si necesita red (la usa el ejecutor, nunca el agente)
    deshacer = "No cambia nada."     # cómo se deshace, en palabras
    aviso = "…"                      # solo si reversible = false: qué se pierde

    [argumentos.ruta]
    tipo = "texto"                   # texto | entero | numero | booleano | herramienta | argumentos
    descripcion = "Carpeta a medir."
    obligatorio = false
    opciones = ["a", "b"]            # opcional: valores permitidos
    minimo = 0                       # opcional (entero/numero)
    maximo = 100                     # opcional (entero/numero)
    max_longitud = 200               # opcional (texto)
    solo_si = { cada = "mes" }       # opcional: obligatorio si otro argumento (con
                                     # `opciones`) tiene ese valor, y prohibido si no
    de = "herramienta"               # solo tipo «argumentos»: de qué herramienta son

    [[atajos]]                       # opcional: frases claras que no hace falta preguntarle al
    frases = ["cuanto ocupa {ruta}"] # modelo (phrases.py), y los argumentos que quieren decir
    argumentos = { }                 # además de los que lleva la frase entre llaves

Dos tipos para una herramienta que repite otra (`create_routine`):
- `herramienta`: el nombre de una herramienta que se puede repetir (`catalog.repeatable`).
- `argumentos`: un objeto con los argumentos de esa herramienta, con SU propio esquema.

Niveles de permiso (decisión 38):
- `leer`: solo consulta, sin confirmación.
- `usuario`: cambia la configuración del usuario; reversible y con confirmación.
- `sistema`: cambia el sistema; confirmación explícita y punto de restauración antes.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .phrases import INTEGER, TEXT, Phrase, PhraseError, Slot, Words, compile_phrase, one_of

NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,47}$")
ARG_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,47}$")
MANIFEST_KEYS = {"nombre", "descripcion", "permiso", "reversible", "red", "deshacer", "aviso"}
MANIFEST_KEYS |= {"argumentos", "titulo", "nivel_minimo", "atajos"}
ARG_KEYS = {"tipo", "descripcion", "obligatorio", "opciones", "minimo", "maximo", "max_longitud"}
ARG_KEYS |= {"solo_si", "de"}
# Los niveles de modelos.toml, del modelo más pequeño al más grande.
LEVELS = ("basico", "medio", "alto", "maximo")
MAX_TEXT = 2000  # ningún argumento de texto puede ser más largo, aunque no lo limite el manifiesto


class ManifestError(Exception):
    """El manifiesto no es válido. `errors` tiene un mensaje por problema."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("\n".join(errors))
        self.errors = errors


class Permission(Enum):
    READ = "leer"
    USER = "usuario"
    SYSTEM = "sistema"

    @property
    def needs_confirmation(self) -> bool:
        return self is not Permission.READ

    @property
    def needs_restore_point(self) -> bool:
        return self is Permission.SYSTEM


class ArgType(Enum):
    TEXT = "texto"
    INTEGER = "entero"
    NUMBER = "numero"
    BOOLEAN = "booleano"
    TOOL = "herramienta"  # el nombre de una herramienta que se puede repetir
    TOOL_ARGUMENTS = "argumentos"  # los argumentos de esa herramienta (un objeto)


@dataclass(frozen=True)
class ArgSpec:
    name: str
    type: ArgType
    description: str
    required: bool = False
    options: tuple[str | int | float, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    max_length: int | None = None
    only_if: tuple[str, str] | None = None  # (argumento, valor) con el que es obligatorio
    of: str | None = None  # TOOL_ARGUMENTS: el argumento que dice de qué herramienta son


@dataclass(frozen=True)
class Shortcut:
    """Frases que piden la herramienta sin duda, y con qué argumentos (decisión 72)."""

    phrases: tuple[Phrase, ...]
    arguments: tuple[tuple[str, object], ...] = ()

    def match(self, words: Words, free: bool) -> dict[str, object] | None:
        for phrase in self.phrases:
            if phrase.free == free and (found := phrase.match(words)) is not None:
                return {**dict(self.arguments), **found}
        return None


@dataclass(frozen=True)
class Manifest:
    name: str
    description: str
    permission: Permission
    reversible: bool
    network: bool
    undo_text: str
    warning: str | None
    arguments: tuple[ArgSpec, ...]
    title: str = ""  # su nombre para la persona; el modelo no lo lee
    min_level: str = LEVELS[0]  # el modelo más pequeño al que se le ofrece (decisión 67)
    shortcuts: tuple[Shortcut, ...] = ()  # el modelo no los lee

    def argument(self, name: str) -> ArgSpec | None:
        return next((a for a in self.arguments if a.name == name), None)

    def understand(self, words: Words, free: bool) -> dict[str, object] | None:
        """Los argumentos de la petición si es una de las frases de la herramienta: de las que
        llevan un texto cualquiera (`free`) o de las demás."""
        matches = (shortcut.match(words, free) for shortcut in self.shortcuts)
        return next((found for found in matches if found is not None), None)


# --- Carga -------------------------------------------------------------------------------


def _text(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _parse_arg(name: str, raw: object, errors: list[str]) -> ArgSpec | None:
    where = f"argumentos.{name}"
    if not ARG_NAME_PATTERN.match(name):
        errors.append(f"{where}: el nombre debe ir en minúsculas, cifras y guiones bajos.")
    if not isinstance(raw, dict):
        errors.append(f"{where}: debe ser una tabla.")
        return None
    unknown = set(raw) - ARG_KEYS
    if unknown:
        errors.append(f"{where}: claves desconocidas {sorted(unknown)}.")
    try:
        arg_type = ArgType(raw.get("tipo"))
    except ValueError:
        tipos = ", ".join(t.value for t in ArgType)
        errors.append(f"{where}.tipo: «{raw.get('tipo')}» no es válido ({tipos}).")
        return None
    if not _text(raw.get("descripcion")):
        errors.append(f"{where}.descripcion: obligatoria (la lee el modelo).")
    required = raw.get("obligatorio", False)
    if not isinstance(required, bool):
        errors.append(f"{where}.obligatorio: debe ser true o false.")
        required = False
    options = raw.get("opciones", [])
    if not isinstance(options, list) or not all(isinstance(o, str | int | float) for o in options):
        errors.append(f"{where}.opciones: debe ser una lista de valores.")
        options = []
    bounds: dict[str, float | None] = {}
    for key in ("minimo", "maximo"):
        value = raw.get(key)
        if value is not None and (
            arg_type not in (ArgType.INTEGER, ArgType.NUMBER) or not _number(value)
        ):
            errors.append(f"{where}.{key}: solo para entero/numero, y debe ser un número.")
            value = None
        bounds[key] = float(value) if isinstance(value, int | float) else None
    max_length = raw.get("max_longitud")
    if max_length is not None and (
        arg_type is not ArgType.TEXT or not isinstance(max_length, int) or max_length <= 0
    ):
        errors.append(f"{where}.max_longitud: solo para texto, entero positivo.")
        max_length = None
    if options and arg_type in (ArgType.TOOL, ArgType.TOOL_ARGUMENTS):
        errors.append(f"{where}.opciones: no se usa con el tipo «{arg_type.value}».")
    only_if = raw.get("solo_si")
    condition: tuple[str, str] | None = None
    if only_if is not None:
        pairs = list(only_if.items()) if isinstance(only_if, dict) else []
        if len(pairs) == 1 and isinstance(pairs[0][1], str) and not required:
            condition = (str(pairs[0][0]), pairs[0][1])
        else:
            errors.append(
                f"{where}.solo_si: una tabla con un argumento y su valor, sin «obligatorio» "
                "(ya lo es con ese valor)."
            )
    of = raw.get("de")
    if (arg_type is ArgType.TOOL_ARGUMENTS) != isinstance(of, str):
        errors.append(f"{where}.de: obligatorio con el tipo «argumentos» y solo con él.")
    return ArgSpec(
        name=name,
        type=arg_type,
        description=str(raw.get("descripcion", "")),
        required=required,
        options=tuple(options),
        minimum=bounds["minimo"],
        maximum=bounds["maximo"],
        max_length=max_length if isinstance(max_length, int) else None,
        only_if=condition,
        of=of if isinstance(of, str) else None,
    )


def _check_references(args: list[ArgSpec], where: str) -> list[str]:
    """`solo_si` y `de` tienen que apuntar a otro argumento que sirva para eso."""
    by_name = {a.name: a for a in args}
    errors = []
    for arg in args:
        if arg.only_if is not None:
            other = by_name.get(arg.only_if[0])
            if other is None or not other.required or arg.only_if[1] not in other.options:
                errors.append(
                    f"{where}.argumentos.{arg.name}.solo_si: «{arg.only_if[0]}» tiene que ser un "
                    f"argumento obligatorio con la opción «{arg.only_if[1]}»."
                )
        if arg.of is not None:
            other = by_name.get(arg.of)
            if other is None or other.type is not ArgType.TOOL or not other.required:
                errors.append(
                    f"{where}.argumentos.{arg.name}.de: «{arg.of}» tiene que ser un argumento "
                    "obligatorio de tipo «herramienta»."
                )
    return errors


def _parse_shortcut(raw: object, args: list[ArgSpec], where: str) -> tuple[Shortcut, list[str]]:
    """Un `[[atajos]]`. Cada frase tiene que dar, con lo que lleva, una llamada completa."""
    raw = raw if isinstance(raw, dict) else {}
    errors = []
    if unknown := set(raw) - {"frases", "argumentos"}:
        errors.append(f"{where}: claves desconocidas {sorted(unknown)}.")
    texts = raw.get("frases")
    if not isinstance(texts, list) or not texts or not all(map(_text, texts)):
        errors.append(f"{where}.frases: una lista con al menos una frase.")
        texts = []
    fixed = raw.get("argumentos", {})
    if not isinstance(fixed, dict):
        errors.append(f"{where}.argumentos: debe ser una tabla.")
        fixed = {}
    by_name = {a.name: a for a in args}

    def slot(name: str) -> Slot:
        spec = by_name.get(name)
        if spec is None or name in fixed:
            raise PhraseError(f"{{{name}}} no es un argumento que falte por saber.")
        if spec.type is ArgType.TEXT:
            return one_of([str(o) for o in spec.options]) if spec.options else TEXT
        if spec.type is ArgType.INTEGER and not spec.options:
            return INTEGER
        raise PhraseError(f"{{{name}}} tiene que ser un entero o un texto.")

    phrases = []
    for text in texts:
        try:
            phrase = compile_phrase(text, slot)
        except PhraseError as exc:
            errors.append(f"{where}, «{text}»: {exc}")
            continue
        phrases.append(phrase)
        example = {**fixed}
        for name, _ in phrase.captures:
            spec = by_name[name]
            whole = spec.type is ArgType.INTEGER
            example[name] = int(spec.minimum or 0) if whole else [*spec.options, "x"][0]
        errors += [f"{where}, «{text}»: {e}" for e in _argument_errors(args, example)]
    return Shortcut(tuple(phrases), tuple(fixed.items())), errors


def parse_manifest(data: dict[str, object], where: str = "manifest.toml") -> Manifest:
    errors: list[str] = []
    unknown = set(data) - MANIFEST_KEYS
    if unknown:
        errors.append(f"{where}: claves desconocidas {sorted(unknown)}.")
    name = data.get("nombre")
    if not isinstance(name, str) or not NAME_PATTERN.match(name):
        errors.append(f"{where}.nombre: obligatorio, en minúsculas, cifras y guiones bajos.")
    if not _text(data.get("descripcion")):
        errors.append(f"{where}.descripcion: obligatoria (es lo que lee el modelo).")
    title = data.get("titulo", str(name).replace("_", " "))
    if not _text(title):
        errors.append(f"{where}.titulo: debe ser texto.")
    try:
        permission = Permission(data.get("permiso"))
    except ValueError:
        errors.append(
            f"{where}.permiso: «{data.get('permiso')}» no es válido (leer, usuario, sistema)."
        )
        permission = Permission.SYSTEM
    reversible = data.get("reversible")
    if not isinstance(reversible, bool):
        errors.append(f"{where}.reversible: obligatorio, true o false.")
        reversible = False
    network = data.get("red", False)
    if not isinstance(network, bool):
        errors.append(f"{where}.red: debe ser true o false.")
        network = False
    if not _text(data.get("deshacer")):
        errors.append(f"{where}.deshacer: obligatorio: cómo se deshace (o «No cambia nada.»).")
    warning = data.get("aviso")
    # Principio 4: todo cambio es reversible. Lo irreversible solo con permiso «sistema» y
    # avisando de qué se pierde.
    if not reversible:
        if permission is not Permission.SYSTEM:
            errors.append(f"{where}: una herramienta no reversible exige permiso «sistema».")
        if not _text(warning):
            errors.append(f"{where}.aviso: obligatorio si no es reversible (qué se pierde).")
    elif warning is not None and not _text(warning):
        errors.append(f"{where}.aviso: debe ser texto.")
    min_level = data.get("nivel_minimo", LEVELS[0])
    if min_level not in LEVELS:
        errors.append(f"{where}.nivel_minimo: debe ser uno de {list(LEVELS)}.")
    args_raw = data.get("argumentos", {})
    args: list[ArgSpec] = []
    if not isinstance(args_raw, dict):
        errors.append(f"{where}.argumentos: debe ser una tabla.")
    else:
        for arg_name, raw in args_raw.items():
            spec = _parse_arg(str(arg_name), raw, errors)
            if spec is not None:
                args.append(spec)
        errors += _check_references(args, where)
    raw_shortcuts = data.get("atajos", [])
    shortcuts = []
    if not isinstance(raw_shortcuts, list):
        errors.append(f"{where}.atajos: debe ser una lista de tablas ([[atajos]]).")
        raw_shortcuts = []
    for n, raw in enumerate(raw_shortcuts, 1):
        shortcut, problems = _parse_shortcut(raw, args, f"{where}, atajo {n}")
        shortcuts.append(shortcut)
        errors += problems
    if errors:
        raise ManifestError(errors)
    assert isinstance(name, str)
    return Manifest(
        name=name,
        description=str(data["descripcion"]).strip(),
        permission=permission,
        reversible=reversible,
        network=network,
        undo_text=str(data["deshacer"]).strip(),
        warning=str(warning).strip() if _text(warning) else None,
        arguments=tuple(args),
        title=str(title).strip(),
        min_level=str(min_level),
        shortcuts=tuple(shortcuts),
    )


def load_manifest(path: Path) -> Manifest:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ManifestError([f"{path}: no se puede leer ({exc})."]) from exc
    return parse_manifest(data, str(path))


# --- Validación de argumentos ---------------------------------------------------------------


def validate_arguments(manifest: Manifest, args: object) -> list[str]:
    """Errores de unos argumentos frente al manifiesto (vacío si son válidos).

    Los argumentos vienen del modelo: se tratan como datos no confiables.
    """
    if not isinstance(args, dict):
        return ["los argumentos deben ser un objeto."]
    return _argument_errors(manifest.arguments, args)


def _argument_errors(specs: Sequence[ArgSpec], args: Mapping[str, object]) -> list[str]:
    names = {spec.name for spec in specs}
    errors = [f"argumento desconocido «{key}»." for key in args if str(key) not in names]
    for spec in specs:
        if spec.only_if is not None:
            other, value = spec.only_if
            if args.get(other) != value:
                if spec.name in args:
                    errors.append(f"«{spec.name}» solo va con {other} = «{value}».")
                continue
            if spec.name not in args:
                errors.append(
                    f"falta el argumento obligatorio «{spec.name}» (con {other} = «{value}»)."
                )
                continue
        if spec.name not in args:
            if spec.required:
                errors.append(f"falta el argumento obligatorio «{spec.name}».")
            continue
        errors += [f"«{spec.name}»: {e}" for e in _check_value(spec, args[spec.name])]
    return errors


def _check_value(spec: ArgSpec, value: object) -> list[str]:
    if spec.type is ArgType.TOOL_ARGUMENTS:
        # Lo de dentro lo valida quien conoce el catálogo (catalog.call_errors).
        return [] if isinstance(value, dict) else ["debe ser un objeto."]
    if spec.type in (ArgType.TEXT, ArgType.TOOL):
        if not isinstance(value, str):
            return ["debe ser texto."]
        limit = min(spec.max_length or MAX_TEXT, MAX_TEXT)
        if len(value) > limit:
            return [f"demasiado largo (máximo {limit} caracteres)."]
    elif spec.type is ArgType.BOOLEAN:
        if not isinstance(value, bool):
            return ["debe ser true o false."]
    else:
        if not _number(value) or (spec.type is ArgType.INTEGER and not isinstance(value, int)):
            return [
                "debe ser un número entero."
                if spec.type is ArgType.INTEGER
                else "debe ser un número."
            ]
        assert isinstance(value, int | float)
        if spec.minimum is not None and value < spec.minimum:
            return [f"debe ser como mínimo {spec.minimum:g}."]
        if spec.maximum is not None and value > spec.maximum:
            return [f"debe ser como máximo {spec.maximum:g}."]
    if spec.options and value not in spec.options:
        return [f"debe ser uno de {list(spec.options)}."]
    return []


def json_schema_for(
    manifest: Manifest, fixed: Mapping[str, object] | None = None
) -> dict[str, object]:
    """JSON Schema de los argumentos (para restringir la salida del modelo).

    `fixed`: argumentos cuyo esquema ya viene decidido. Los que tienen `solo_si` solo entran,
    y entonces son obligatorios, si `fixed` fija el otro argumento al valor que piden.
    """
    types = {
        ArgType.TEXT: "string",
        ArgType.INTEGER: "integer",
        ArgType.NUMBER: "number",
        ArgType.BOOLEAN: "boolean",
        ArgType.TOOL: "string",
        ArgType.TOOL_ARGUMENTS: "object",
    }
    fixed = fixed or {}
    properties: dict[str, object] = {}
    required: list[str] = []
    for spec in manifest.arguments:
        if spec.only_if is not None:
            if fixed.get(spec.only_if[0]) != {"const": spec.only_if[1]}:
                continue
            required.append(spec.name)
        elif spec.required:
            required.append(spec.name)
        if spec.name in fixed:
            properties[spec.name] = fixed[spec.name]
            continue
        prop: dict[str, object] = {"type": types[spec.type], "description": spec.description}
        if spec.options:
            prop["enum"] = list(spec.options)
        if spec.minimum is not None:
            prop["minimum"] = spec.minimum
        if spec.maximum is not None:
            prop["maximum"] = spec.maximum
        if spec.type is ArgType.TEXT:
            prop["maxLength"] = min(spec.max_length or MAX_TEXT, MAX_TEXT)
        properties[spec.name] = prop
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }
