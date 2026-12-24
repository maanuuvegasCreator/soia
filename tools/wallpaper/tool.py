"""wallpaper: fondo de pantalla del escritorio (f4-herramienta-fondo, decisión 55).

Nivel `usuario`: cambia solo el escritorio de la persona. Habla con su sesión de Plasma por
D-Bus (`busctl --user`, lista de argumentos fija, nunca un shell) con un script de Plasma
**fijo**, escrito aquí: los únicos valores que lleva son los del catálogo cerrado de fondos o
los que se leyeron de Plasma antes de cambiar nada, y van siempre como literales JSON. Es lo
mismo que hace `plasma-apply-wallpaperimage`, pero así también se puede leer cómo estaba.

La instantánea es, para cada escritorio, el tipo de fondo que usaba (imagen, pase de
diapositivas, color…) y la imagen elegida. Deshacer vuelve a poner las dos cosas; la
configuración de los otros tipos de fondo no se toca nunca, así que un pase de diapositivas
vuelve tal cual.

No se lee el archivo de configuración de Plasma: el fondo por defecto lo pone el tema global
(~/.config/kdedefaults y el tema), así que solo Plasma sabe cuál se ve de verdad.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Mapping
from pathlib import PurePosixPath

from soia_core.tool import Outcome, Plan

BUSCTL = "/usr/bin/busctl"
WALLPAPERS = PurePosixPath("/usr/share/wallpapers")
IMAGE_PLUGIN = "org.kde.image"

# Catálogo cerrado: nombre que ve el modelo → paquete de fondo de Plasma de la imagen.
# «soia» sigue al tema: versión clara con el tema claro y oscura con el oscuro (decisión 48).
# Los colores lisos son paquetes de la imagen (SOIA-<Color>), también elegibles a mano en
# Preferencias del sistema.
BACKGROUNDS = {
    "soia": "SOIA",
    "negro": "SOIA-Negro",
    "gris oscuro": "SOIA-GrisOscuro",
    "gris claro": "SOIA-GrisClaro",
    "azul": "SOIA-Azul",
    "verde": "SOIA-Verde",
    "morado": "SOIA-Morado",
}

# Lo que se acepta al deshacer (viene del historial, que es de la persona: se valida igual).
PLUGIN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
MAX_IMAGE = 4096
MAX_DESKTOPS = 64
TIMEOUT = 30

# Para cada escritorio: id, tipo de fondo y la imagen elegida ("" = la del tema).
READ_SCRIPT = """
var out = [];
desktops().forEach(function (d) {
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    var image = String(d.readConfig("Image", ""));
    out.push({id: d.id, plugin: String(d.wallpaperPlugin), image: image});
});
print(JSON.stringify(out));
"""

# Pone la misma imagen en todos los escritorios (como plasma-apply-wallpaperimage).
SET_SCRIPT = """
var image = %s;
desktops().forEach(function (d) {
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    d.writeConfig("Image", image);
});
"""

# Vuelve a poner lo que tenía cada escritorio que sigue existiendo: primero su imagen y
# después su tipo de fondo (si era un pase de diapositivas, su configuración no se tocó).
RESTORE_SCRIPT = """
var before = %s;
desktops().forEach(function (d) {
    before.forEach(function (b) {
        if (b.id !== d.id) {
            return;
        }
        d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
        d.writeConfig("Image", b.image);
        d.wallpaperPlugin = b.plugin;
    });
});
"""


def image_url(name: str) -> str:
    return f"file://{WALLPAPERS / BACKGROUNDS[name]}/"


def _js(value: object) -> str:
    """Un valor como literal de JavaScript (JSON es un subconjunto de JavaScript)."""
    return json.dumps(value, ensure_ascii=True)


def _evaluate(script: str) -> str:
    command = [
        BUSCTL,
        "--user",
        "--json=short",
        "call",
        "org.kde.plasmashell",
        "/PlasmaShell",
        "org.kde.PlasmaShell",
        "evaluateScript",
        "s",
        script,
    ]
    try:
        done = subprocess.run(command, check=True, capture_output=True, timeout=TIMEOUT, text=True)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        raise ValueError("no se puede hablar con el escritorio (Plasma no responde)") from exc
    try:
        reply = json.loads(done.stdout)
        data = reply["data"]
        return str(data[0]) if data else ""
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        raise ValueError("el escritorio ha dado una respuesta que no se entiende") from exc


def _checked(desktops: object) -> list[dict[str, object]]:
    """Valida la lista de escritorios (de Plasma o del historial) antes de usarla."""
    if not isinstance(desktops, list) or not 0 < len(desktops) <= MAX_DESKTOPS:
        raise ValueError("la lista de escritorios no es válida")
    out: list[dict[str, object]] = []
    for item in desktops:
        if not isinstance(item, dict):
            raise ValueError("la lista de escritorios no es válida")
        desktop_id, plugin, image = item.get("id"), item.get("plugin"), item.get("image")
        if (
            type(desktop_id) is not int
            or not isinstance(plugin, str)
            or not PLUGIN.match(plugin)
            or not isinstance(image, str)
            or len(image) > MAX_IMAGE
        ):
            raise ValueError("la lista de escritorios no es válida")
        out.append({"id": desktop_id, "plugin": plugin, "image": image})
    return out


def current() -> list[dict[str, object]]:
    try:
        desktops = json.loads(_evaluate(READ_SCRIPT))
    except ValueError as exc:
        raise ValueError(f"no se puede leer el fondo actual: {exc}") from exc
    return _checked(desktops)


def describe(desktops: list[dict[str, object]]) -> str:
    """Cómo se llama el fondo de ahora, para el plan."""
    names = {image_url(name): name for name in BACKGROUNDS}
    seen: list[str] = []
    for d in desktops:
        if d["plugin"] != IMAGE_PLUGIN:
            text = "otro tipo de fondo (p. ej. un pase de diapositivas)"
        else:
            image = str(d["image"])
            text = (
                names.get(image)
                or names.get(image.rstrip("/") + "/")
                or ("el del tema" if not image else "una imagen propia")
            )
        if text not in seen:
            seen.append(text)
    return ", ".join(seen)


def _shown(desktops: list[dict[str, object]], name: str) -> bool:
    """¿Se ve ya ese fondo en todas las pantallas?"""
    url = image_url(name)
    return all(d["plugin"] == IMAGE_PLUGIN and d["image"] == url for d in desktops)


def plan(args: Mapping[str, object]) -> Plan:
    name = str(args["fondo"])
    before = current()
    return Plan(
        summary=f"Poner el fondo de pantalla {name}.",
        changes=(f"Fondo de pantalla: {describe(before)} → {name}",),
        undo_data={"escritorios": before},
        already="Ese fondo de pantalla ya está puesto." if _shown(before, name) else "",
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    name = str(args["fondo"])
    if _shown(current(), name):
        return Outcome(result={"fondo": name, "ya_estaba": True})
    _evaluate(SET_SCRIPT % _js(image_url(name)))
    return Outcome(result={"fondo": name})


def undo(undo_data: Mapping[str, object]) -> None:
    before = _checked(undo_data["escritorios"])
    for d in before:
        # Sin imagen elegida se veía la del tema, que es el fondo de S.O.I.A.: se pone ese en
        # vez de escribir una imagen vacía.
        if not d["image"]:
            d["image"] = image_url("soia")
    _evaluate(RESTORE_SCRIPT % _js(before))
