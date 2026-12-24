"""Los programas instalados, con los nombres que usa una persona (f10-programas).

Lee los `.desktop` del menú de aplicaciones: los de la imagen, los de Flatpak y los de la persona.
Con eso, «abre Firefox», «quita el VLC» o «abre la calculadora» dan con el programa sin preguntarle
al modelo qué identificador tiene.

- `exact(texto)`: el programa que se llama justo así (o que se conoce por ese nombre: «Word» es
  LibreOffice Writer). Es lo que usan los atajos: si no hay ninguno, la petición no es para ellos.
- `one(texto)`: el que pide una herramienta. Vale también parte del nombre, si no hay dudas.
- `launch(app)`: lo abre. El agente no tiene red, y lo que arrancara él tampoco la tendría: se lo
  pide a systemd con una unidad cerrada (`soia-abrir@.service`), sin argumentos ni archivos.

Solo biblioteca estándar. No cambia nada.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from .phrases import split
from .tool import ArgumentError

SYSTEMCTL = "/usr/bin/systemctl"
LAUNCH_TIMEOUT = 40  # algo más que TimeoutStartSec de soia-abrir@.service
# Lo que puede ir en el nombre de la unidad tal cual (`%i`).
SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
ROOT = Path("/")  # las pruebas ponen aquí un sistema de mentira
MAX_CHOICES = 5  # programas que se enumeran cuando hay dudas

# Lo que se dice delante del nombre sin ser parte de él.
FILLER = {"el", "la", "los", "las", "un", "una", "mi", "mis", "programa", "aplicacion", "app"}
# Cómo llama la gente a algunos programas, sobre todo si viene de otro sistema. Vale el primero que
# esté instalado, y solo si ningún programa se llama así.
ALIASES: dict[str, tuple[str, ...]] = {
    "word": ("org.libreoffice.LibreOffice.writer",),
    "excel": ("org.libreoffice.LibreOffice.calc",),
    "powerpoint": ("org.libreoffice.LibreOffice.impress",),
    "archivos": ("org.kde.dolphin",),
    "explorador de archivos": ("org.kde.dolphin",),
    "gestor de archivos": ("org.kde.dolphin",),
    "ajustes": ("systemsettings",),
    "configuracion": ("systemsettings",),
    "preferencias": ("systemsettings",),
    "panel de control": ("systemsettings",),
    "administrador de tareas": ("org.kde.plasma-systemmonitor",),
    "monitor del sistema": ("org.kde.plasma-systemmonitor",),
    "tienda": ("org.kde.discover",),
    "tienda de aplicaciones": ("org.kde.discover",),
    "calculadora": ("org.kde.kcalc", "org.gnome.Calculator"),
    "bloc de notas": ("org.kde.kwrite", "org.kde.kate"),
    "terminal": ("org.kde.konsole",),
    "consola": ("org.kde.konsole",),
}
# Y estos son los que la persona haya elegido para eso.
WEB, MAIL = "x-scheme-handler/https", "x-scheme-handler/mailto"
DEFAULTS = {"navegador": WEB, "navegador web": WEB, "internet": WEB}
DEFAULTS |= {"correo": MAIL, "correo electronico": MAIL, "email": MAIL}


@dataclass(frozen=True)
class App:
    id: str  # el de su `.desktop`: org.mozilla.firefox
    name: str  # como sale en el menú
    names: frozenset[str]  # con los que se la conoce, simplificados
    kinds: frozenset[str]  # lo que es: «navegador web»
    flatpak: str | None  # su identificador en Flatpak, si viene de ahí
    in_image: bool  # viene con S.O.I.A.: ni se quita ni se actualiza por separado


def _simple(text: str) -> str:
    """Sin mayúsculas, tildes ni lo que sobra delante: «El VLC» → «vlc»."""
    words = split(text)
    left = words.text.split() if words else []
    while len(left) > 1 and left[0] in FILLER:
        del left[0]
    return " ".join(left)


def _group(path: Path, header: str) -> dict[str, str]:
    """Las claves de un grupo de un archivo `.desktop` o `mimeapps.list`."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {}
    found: dict[str, str] = {}
    inside = False
    for line in lines:
        if line.startswith("["):
            inside = line.strip() == header
        elif inside and "=" in line and not line.startswith("#"):
            key, _, value = line.partition("=")
            found.setdefault(key.strip(), value.strip())
    return found


def _spanish(entry: dict[str, str], key: str) -> str:
    return entry.get(f"{key}[es]") or entry.get(f"{key}[es_ES]") or entry.get(key, "")


def _in_menu(entry: dict[str, str]) -> bool:
    if entry.get("Type") != "Application" or "true" in (
        entry.get("NoDisplay"),
        entry.get("Hidden"),
    ):
        return False
    only, never = entry.get("OnlyShowIn", ""), entry.get("NotShowIn", "")
    return (not only or "KDE" in only.split(";")) and "KDE" not in never.split(";")


def _directories() -> Iterator[Path]:
    """De dónde sale el menú, por orden: lo de la persona manda sobre lo del sistema."""
    yield Path.home() / ".local/share"
    yield Path.home() / ".local/share/flatpak/exports/share"
    for path in ("var/lib/flatpak/exports/share", "usr/local/share", "usr/share"):
        yield ROOT / path


def installed() -> list[App]:
    """Los programas del menú de la persona."""
    seen: dict[str, App | None] = {}
    for share in _directories():
        base = share / "applications"
        for path in sorted(base.rglob("*.desktop")):
            app_id = "-".join(path.relative_to(base).parts).removesuffix(".desktop")
            if app_id in seen:
                continue
            entry = _group(path, "[Desktop Entry]")
            name = _spanish(entry, "Name")
            if not _in_menu(entry) or not name or not SAFE_ID.match(app_id):
                seen[app_id] = None  # oculto para la persona: tapa al del sistema
                continue
            names = {_simple(n) for n in (name, entry.get("Name", ""), app_id.rsplit(".", 1)[-1])}
            kinds = {_simple(k) for k in (_spanish(entry, "GenericName"),)}
            seen[app_id] = App(
                id=app_id,
                name=name,
                names=frozenset(names - {""}),
                kinds=frozenset(kinds - {""}),
                flatpak=entry.get("X-Flatpak") or None,
                in_image=share == ROOT / "usr/share",
            )
    return [app for app in seen.values() if app is not None]


def _default(mime: str) -> str:
    """El programa elegido para abrir eso (`mimeapps.list`), o ""."""
    for path in (
        Path.home() / ".config/mimeapps.list",
        ROOT / "etc/xdg/mimeapps.list",
        ROOT / "usr/share/applications/mimeapps.list",
    ):
        chosen = _group(path, "[Default Applications]").get(mime, "").split(";")[0]
        if chosen:
            return chosen.removesuffix(".desktop")
    return ""


def exact(text: str) -> list[App]:
    """Los programas que se llaman justo así. Más de uno solo si comparten lo que son («editor de
    texto»)."""
    wanted = _simple(text)
    if not wanted:
        return []
    apps = installed()
    by_id = {app.id: app for app in apps}
    if text.strip() in by_id:  # el identificador, si lo sabe el modelo
        return [by_id[text.strip()]]
    if called := [app for app in apps if wanted in app.names]:
        return called[:1]
    known = [*ALIASES.get(wanted, ())]
    if wanted in DEFAULTS:
        known.insert(0, _default(DEFAULTS[wanted]))
    if found := [by_id[app_id] for app_id in known if app_id in by_id]:
        return found[:1]
    return [app for app in apps if wanted in app.kinds]


def one(text: str) -> App:
    """El programa al que se refiere la persona. ArgumentError si no está o hay varios."""
    found = exact(text)
    if not found:  # con parte del nombre también vale: «writer», «editor de imágenes»
        apps = installed()
        wanted = set(_simple(text).split())
        for which in ("names", "kinds"):
            found = [
                app
                for app in apps
                if wanted and any(wanted <= set(n.split()) for n in getattr(app, which))
            ]
            if found:
                break
    if not found:
        raise ArgumentError(f"no hay ningún programa «{text}» instalado")
    if len(found) > 1:
        names = sorted({app.name for app in found}, key=str.casefold)
        some = ", ".join(names[:MAX_CHOICES]) + (" y otros" if len(names) > MAX_CHOICES else "")
        raise ArgumentError(f"hay varios programas así: {some}", hint="Pregúntale cuál")
    return found[0]


def from_flathub(app: App) -> str:
    """Su identificador en Flatpak. ArgumentError si no viene de ahí: ni se quita ni se actualiza
    por separado."""
    if app.flatpak:
        return app.flatpak
    if app.in_image:
        raise ArgumentError(
            f"{app.name} es parte de S.O.I.A.: se actualiza con el sistema y no se puede quitar"
        )
    raise ArgumentError(f"{app.name} no viene de Flathub y no sé manejarla")


def same_flatpak(flatpak: str) -> Sequence[App]:
    """Todo lo que trae una aplicación: LibreOffice son Writer, Calc, Impress…"""
    return [app for app in installed() if app.flatpak == flatpak]


def launch(app: App) -> None:
    try:
        done = subprocess.run(
            [SYSTEMCTL, "--user", "start", f"soia-abrir@{app.id}.service"],
            capture_output=True,
            text=True,
            timeout=LAUNCH_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"no se ha podido abrir {app.name} ({exc})") from exc
    if done.returncode != 0:
        raise ValueError(f"no se ha podido abrir {app.name}: {done.stderr.strip()[:200]}")
