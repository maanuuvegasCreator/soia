"""Un menú de aplicaciones de mentira, para probar lo que abre, quita y actualiza programas."""

from __future__ import annotations

from pathlib import Path

import pytest

from soia_core import apps

SYSTEM_FLATPAK = "var/lib/flatpak/exports/share"
LIBREOFFICE = "org.libreoffice.LibreOffice"


def add(share: Path, app_id: str, name: str, *lines: str) -> None:
    folder = share / "applications"
    folder.mkdir(parents=True, exist_ok=True)
    text = "\n".join(["[Desktop Entry]", "Type=Application", f"Name={name}", *lines])
    # Con otro grupo detrás: sus claves no son las del programa.
    text += "\n\n[Desktop Action nueva]\nName=Ventana nueva\nNoDisplay=true\n"
    (folder / f"{app_id}.desktop").write_text(text, encoding="utf-8", newline="\n")


def install(root: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Pone en `root` un sistema con sus programas y devuelve la carpeta personal."""
    image, flatpak = root / "usr/share", root / SYSTEM_FLATPAK
    add(image, "org.kde.dolphin", "Dolphin", "GenericName[es]=Gestor de archivos")
    add(image, "org.kde.konsole", "Konsole", "GenericName=Terminal")
    add(image, "org.kde.kwrite", "KWrite", "GenericName[es]=Editor de texto")
    add(image, "org.kde.kate", "Kate", "GenericName[es]=Editor de texto")
    add(image, "systemsettings", "System Settings", "Name[es]=Preferencias del sistema")
    add(image, "org.kde.okular", "Okular", "GenericName[es]=Visor de documentos")
    add(image, "org.kde.oculto", "Oculto", "NoDisplay=true")
    add(image, "org.gnome.Solo", "Solo Gnome", "OnlyShowIn=GNOME;")
    add(
        flatpak,
        "org.mozilla.firefox",
        "Firefox",
        "GenericName[es]=Navegador web",
        "X-Flatpak=org.mozilla.firefox",
    )
    add(flatpak, "org.videolan.VLC", "VLC media player", "X-Flatpak=org.videolan.VLC")
    for end, name in (("", ""), (".writer", " Writer"), (".calc", " Calc")):
        add(flatpak, LIBREOFFICE + end, "LibreOffice" + name, f"X-Flatpak={LIBREOFFICE}")
    home = root / "var/home/persona"
    add(home / ".local/share", "juego", "Mi juego")
    monkeypatch.setattr(apps, "ROOT", root)
    monkeypatch.setattr(Path, "home", lambda: home)
    return home
