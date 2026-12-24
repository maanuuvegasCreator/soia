"""Qué programa es el que dice la persona, y cómo se abre."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from soia_core import apps
from soia_core.tool import ArgumentError
from tests import fake_menu as menu

UNIT = (
    Path(__file__).parents[2] / "image/system_files/usr/lib/systemd/user/soia-abrir@.service"
).read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    return menu.install(tmp_path, monkeypatch)


def _ids(text: str) -> list[str]:
    return [app.id for app in apps.exact(text)]


@pytest.mark.parametrize(
    ("said", "app_id"),
    [
        ("Firefox", "org.mozilla.firefox"),
        ("el firefox", "org.mozilla.firefox"),
        ("org.kde.dolphin", "org.kde.dolphin"),
        ("VLC", "org.videolan.VLC"),
        ("vlc media player", "org.videolan.VLC"),
        ("las preferencias del sistema", "systemsettings"),
        ("System Settings", "systemsettings"),
        ("los ajustes", "systemsettings"),
        ("Word", "org.libreoffice.LibreOffice.writer"),
        ("el gestor de archivos", "org.kde.dolphin"),
        ("el terminal", "org.kde.konsole"),
        ("mi juego", "juego"),
    ],
)
def test_the_name_people_use(said: str, app_id: str) -> None:
    assert _ids(said) == [app_id]


@pytest.mark.parametrize("said", ["", "documentos", "mis documentos", "oculto", "solo gnome", "x"])
def test_anything_else_is_not_an_app(said: str) -> None:
    assert _ids(said) == []


def test_the_browser_is_the_one_the_person_chose(home: Path, tmp_path: Path) -> None:
    assert [a.id for a in apps.exact("el navegador")] == []
    assert apps.one("el navegador").name == "Firefox"  # solo hay uno
    menu.add(tmp_path / menu.SYSTEM_FLATPAK, "org.otro.Web", "Otro", "GenericName=Navegador web")
    with pytest.raises(ArgumentError, match="Firefox, Otro"):
        apps.one("el navegador")
    (home / ".config").mkdir()
    (home / ".config/mimeapps.list").write_text(
        "[Added Associations]\nx-scheme-handler/https=nada.desktop;\n"
        "[Default Applications]\nx-scheme-handler/https=org.otro.Web.desktop;\n",
        encoding="utf-8",
    )
    assert [a.name for a in apps.exact("internet")] == ["Otro"]


def test_part_of_the_name_is_enough_without_doubts() -> None:
    assert apps.one("writer").name == "LibreOffice Writer"
    assert apps.one("visor de documentos").name == "Okular"
    with pytest.raises(ArgumentError, match="varios programas así: Kate, KWrite"):
        apps.one("editor")
    with pytest.raises(ArgumentError, match="no hay ningún programa «Spotify»"):
        apps.one("Spotify")
    with pytest.raises(ArgumentError):
        apps.one("¿?")


def test_what_the_person_hides_is_hidden(home: Path) -> None:
    menu.add(home / ".local/share", "org.kde.dolphin", "Dolphin", "Hidden=true")
    assert "org.kde.dolphin" not in {a.id for a in apps.installed()}


def test_only_flathub_apps_can_be_changed() -> None:
    assert apps.from_flathub(apps.one("vlc")) == "org.videolan.VLC"
    with pytest.raises(ArgumentError, match=r"Dolphin es parte de S\.O\.I\.A\."):
        apps.from_flathub(apps.one("dolphin"))
    with pytest.raises(ArgumentError, match="no viene de Flathub"):
        apps.from_flathub(apps.one("mi juego"))
    whole = {a.name for a in apps.same_flatpak(menu.LIBREOFFICE)}
    assert whole == {"LibreOffice", "LibreOffice Writer", "LibreOffice Calc"}


def test_systemd_opens_it_and_nothing_else_fits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    orders: list[list[str]] = []
    code = 0

    def run(order: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        orders.append(order)
        return subprocess.CompletedProcess(order, code, "", "no hay pantalla\n")

    monkeypatch.setattr(subprocess, "run", run)
    menu.add(tmp_path / "usr/share", "raro; reboot", "Raro")  # no cabe en la unidad: no se ofrece
    assert "Raro" not in {a.name for a in apps.installed()}
    firefox = apps.one("Firefox")
    apps.launch(firefox)
    assert orders == [[apps.SYSTEMCTL, "--user", "start", "soia-abrir@org.mozilla.firefox.service"]]
    code = 1
    with pytest.raises(ValueError, match="no se ha podido abrir Firefox: no hay pantalla"):
        apps.launch(firefox)


def test_the_unit_takes_only_the_name_of_the_app() -> None:
    assert [line for line in UNIT.splitlines() if line.startswith("Exec")] == [
        "ExecStart=/usr/bin/kstart --application %i"
    ]
    assert "ConditionPathExists=!/etc/soia/ia-desactivada" in UNIT
    stop = next(line for line in UNIT.splitlines() if line.startswith("TimeoutStartSec="))
    assert int(stop.removeprefix("TimeoutStartSec=").removesuffix("s")) < apps.LAUNCH_TIMEOUT
