"""Lo que ha fallado y los avisos corrientes, con las respuestas de `journalctl` y `systemctl`."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest

from soia_core import problems
from tests import fake_menu

NOW = 1_800_000_000.0
MINUTE = 60.0
ME = "1000"


class Usage(NamedTuple):
    total: int
    used: int
    free: int


def crash(minutes: float, command: str, unit: str = "session-2.scope", uid: str = ME) -> str:
    return json.dumps(
        {
            "MESSAGE_ID": problems.CRASH,
            "__REALTIME_TIMESTAMP": str(int((NOW - minutes * MINUTE) * 1e6)),
            "COREDUMP_UID": uid,
            "COREDUMP_COMM": command,
            "COREDUMP_CGROUP": f"/user.slice/user-{uid}.slice/app.slice/{unit}",
            "MESSAGE": None,  # los muy largos no los da
        }
    )


def no_memory(minutes: float, unit: str) -> str:
    when = str(int((NOW - minutes * MINUTE) * 1e6))
    entry = {"MESSAGE_ID": problems.NO_MEMORY, "__REALTIME_TIMESTAMP": when, "USER_UNIT": unit}
    return json.dumps(entry)


FIREFOX = "app-flatpak-org.mozilla.firefox-4321.scope"
DOLPHIN = "app-org.kde.dolphin@1455b0868f7444f6a36606d3d66aaac3.service"
Look = Callable[..., list[str]]


@pytest.fixture
def look(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Look:
    """Mira un equipo con esos registros, servicios caídos y GB libres de 500."""
    fake_menu.install(tmp_path, monkeypatch)
    monkeypatch.setattr("os.getuid", lambda: int(ME), raising=False)

    def see(*log: str, failed: tuple[str, ...] = (), free: float = 200) -> list[str]:
        def run(*order: str) -> str:
            if order[0] == problems.JOURNALCTL:
                assert f"--since=@{int(NOW) - 24 * 3600}" in order
                return "\n".join([*log, "esto no es JSON"])
            units = failed if "--user" not in order else ()
            return json.dumps([{"unit": u, "active": "failed"} for u in units])

        monkeypatch.setattr(problems, "_run", run)
        usage = Usage(500 * 10**9, 0, int(free * 10**9))
        monkeypatch.setattr(shutil, "disk_usage", lambda _: usage)
        return [p.text for p in problems.recent(NOW)]

    return see


def test_a_healthy_computer_has_nothing_to_tell(look: Look) -> None:
    noise = ("drkonqi-coredump-processor@0-8257-1985_8599-0.service", "grub-boot-success.service")
    inner = [crash(5, "kstart"), crash(9, "tuned", "tuned.service", uid="0")]
    assert look() == look(*inner, failed=noise) == []


def test_a_program_that_closed(look: Look) -> None:
    assert look(crash(5, "firefox-bin", FIREFOX)) == [
        "Firefox se cerró por un fallo hace 5 minutos. Suele ser algo puntual: ábrelo otra vez."
    ]
    # Sin saber cómo se arrancó, por el nombre de su orden.
    assert look(crash(0.2, "dolphin"))[0].startswith("Dolphin se cerró por un fallo ahora mismo.")
    assert "Ya debería haber vuelto solo." in look(crash(1, "plasmashell"))[0]


def test_a_program_that_keeps_closing(look: Look) -> None:
    [text] = look(*(crash(m, "firefox-bin", FIREFOX) for m in (300, 130, 61)))
    assert text.startswith("Firefox se ha cerrado por un fallo 3 veces en un día; la última, hace")
    assert "hace una hora" in text and "«actualiza Firefox»" in text
    [text] = look(*(crash(m, "dolphin", DOLPHIN) for m in (300, 130, 125)))
    assert "hace 2 horas" in text and "actualización del sistema" in text
    [text] = look(*(crash(m, "plasmashell") for m in (3, 2, 1)))
    assert "Reiniciar" in text and "hace un minuto" in text


def test_running_out_of_memory(look: Look) -> None:
    [text] = look(no_memory(10, FIREFOX), no_memory(9, "soia-agente.service"))
    assert "sin memoria hace 10 minutos" in text and "cerrar Firefox" in text


def test_services_that_matter(look: Look) -> None:
    failed = ("cups.service", "tuned.service", "tuned-ppd.service", "cups.socket")
    assert look(failed=failed) == [
        "No está funcionando la impresión. Reiniciar el ordenador suele arreglarlo.",
        "No están funcionando los modos de energía. Reiniciar el ordenador suele arreglarlo.",
    ]
    assert "Se volverá a intentar" in look(failed=("rpm-ostreed-automatic.service",))[0]


@pytest.mark.parametrize(("free", "low"), [(200, False), (21, False), (19, True), (0.5, True)])
def test_a_full_disk(look: Look, free: float, low: bool) -> None:
    assert bool(look(free=free)) is low


def test_what_was_closed_goes_before_what_does_not_work(look: Look) -> None:
    told = look(crash(1, "firefox-bin", FIREFOX), failed=("cups.service",), free=1)
    assert [t.split()[0] for t in told] == ["El", "Firefox", "No"]


def test_only_the_most_important_is_told(look: Look) -> None:
    look(*(crash(m, "dolphin", DOLPHIN) for m in (3, 2)), crash(1, "firefox-bin", FIREFOX))
    found = problems.recent(NOW)
    assert [p.app for p in found] == ["org.mozilla.firefox", "org.kde.dolphin"]  # lo último, antes
    assert problems.told([*found, *found]).endswith(" Y otro fallo más.")
    assert problems.told([*found, *found, *found]).endswith(" Y otros 3 fallos más.")
    assert problems.told([]) == ""


def test_without_a_journal_there_is_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(problems, "JOURNALCTL", "/no/existe")
    monkeypatch.setattr(problems, "SYSTEMCTL", "/no/existe")
    assert problems._closed(NOW) == problems._failed_services() == []


@pytest.mark.parametrize(
    ("unit", "app"),
    [
        (FIREFOX, "org.mozilla.firefox"),
        (DOLPHIN, "org.kde.dolphin"),
        ("app-org.kde.discover.notifier@autostart.service", "org.kde.discover.notifier"),
        (r"app-geoclue\x2ddemo\x2dagent@autostart.service", "geoclue-demo-agent"),
        ("app-systemsettings.scope", "systemsettings"),
        ("session-2.scope", ""),
        ("tuned.service", ""),
    ],
)
def test_the_program_of_a_unit(unit: str, app: str) -> None:
    assert problems._app_id(unit) == app


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("No queda espacio en el dispositivo", "lleno"),
        ("cp: error writing 'x': No space left on device", "lleno"),
        ("Queda poco espacio en disco", "lleno"),
        ("El dispositivo de almacenamiento va a fallar", "romperse"),
        ("The storage device sda is likely to fail soon!", "romperse"),
        ("Read-only file system", "no se puede escribir"),
        ("soia is not in the sudoers file", "administrador"),
        ("Lo siento, pruebe otra vez.", "contraseña"),
        ("Contraseña incorrecta", "contraseña"),
        ("Permiso denegado", "permiso"),
        ("umount: /run/media/x: target is busy", "usando ese dispositivo"),
        ("No se puede expulsar: el dispositivo está ocupado", "usando ese dispositivo"),
        ("DNS_PROBE_FINISHED_NXDOMAIN", "dirección"),
        ("Could not resolve host: github.com", "dirección"),
        ("net::ERR_CERT_DATE_INVALID", "quien dice ser"),
        ("Su conexión no es privada", "quien dice ser"),
        ("502 Bad Gateway", "de la web"),
        ("Error 404", "ya no existe"),
        ("HTTP 403", "no te deja"),
        ("La conexión ha sido rechazada", "no contesta"),
        ("ERR_CONNECTION_TIMED_OUT", "no contesta"),
        ("Out of memory", "memoria"),
        ("La firma GPG no es válida", "firma"),
        ("El archivo está dañado y no se puede abrir", "estropeado"),
        ("Formato de vídeo no compatible", "formato"),
        ("bash: vim: orden no encontrada", "no conoce esa orden"),
        ("Violación de segmento (`core' generado)", "fallo suyo"),
        ("Firefox se ha cerrado inesperadamente", "fallo suyo"),
    ],
)
def test_common_notices(text: str, said: str) -> None:
    notice = problems.known(text)
    assert notice is not None and said in notice.text


@pytest.mark.parametrize(
    "text",
    [
        "",
        "hola",
        "Tengo 404 fotos",
        "El código postal es 28500",
        "Mi contraseña",
        "El disco duro externo",
        "Error desconocido 0x80070057",
        "Quiero más memoria para el ordenador",
        "¿Cuánto espacio queda?",
        "Se cerró la tienda",
    ],
)
def test_other_things_are_not_a_known_notice(text: str) -> None:
    assert problems.known(text) is None
