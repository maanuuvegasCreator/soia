"""Privacidad del Centro (f9-centro): la IA aislada y quién usa la red ahora."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from soia_core.privacy import (
    AI_PIECES,
    USER_PIECES,
    app_id,
    desktop_name,
    documented,
    report,
    sockets,
)

ROOT = Path(__file__).resolve().parents[2]
SYSTEMD = ROOT / "image/system_files/usr/lib/systemd"
LIST = ROOT / "image/system_files/usr/share/soia/conexiones.list"

PERSON = "/user.slice/user-1000.slice/user@1000.service/app.slice"
FIREFOX = f"{PERSON}/app-flatpak-org.mozilla.firefox-4321.scope"
KDECONNECT = f"{PERSON}/app-org.kde.kdeconnect.daemon@autostart.service"


def line(state: str, local: str, peer: str, process: str = "", cgroup: str = "") -> str:
    users = f'users:(("{process}",pid=9,fd=4))' if process else ""
    return f"tcp {state} 0 0 {local} {peer} {users} {f'cgroup:{cgroup}' if cgroup else ''}"


WEB = "93.184.216.34:443"
SS = "\n".join(
    [
        line("ESTAB", "192.168.1.5:43210", WEB, "firefox", FIREFOX),
        line("ESTAB", "192.168.1.5:43211", WEB, "Socket Process", FIREFOX),
        line(
            "ESTAB", "192.168.1.5:50000", "162.159.200.1:123", "", "/system.slice/chronyd.service"
        ),
        line("UNCONN", "0.0.0.0:5353", "0.0.0.0:*", "", "/system.slice/avahi-daemon.service"),
        line("LISTEN", "127.0.0.1:631", "0.0.0.0:*", "", "/system.slice/cups.service"),
        line("LISTEN", "[::1]:631", "[::]:*", "", "/system.slice/cups.service"),
        line(
            "UNCONN", "127.0.0.53%lo:53", "0.0.0.0:*", "", "/system.slice/systemd-resolved.service"
        ),
        line("LISTEN", "*:1716", "*:*", "kdeconnectd", KDECONNECT),
        line("LISTEN", "*:22", "*:*", "", "/init.scope"),
        line("ESTAB", "192.168.1.5:41641", WEB, "", "/system.slice/tailscaled.service"),
        line("ESTAB", "192.168.1.5:41642", WEB, "", "/system.slice/rpm-ostreed.service"),
        line("TIME-WAIT", "192.168.1.5:43212", WEB),
        line("ESTAB", "192.168.1.5:43213", WEB, "", "unreachable:1a2b"),
    ]
)


def show(**changes: str) -> str:
    fields = {
        "LoadState": "loaded",
        "ActiveState": "inactive",
        "MainPID": "0",
        "PrivateNetwork": "yes",
        "RestrictAddressFamilies": "AF_UNIX",
    } | changes
    return "\n".join(f"{key}={value}" for key, value in fields.items())


class System:
    """Un equipo de mentira: contesta a `systemctl show` y a `ss`."""

    def __init__(self, ss: str = SS, **units: str) -> None:
        self.ss = ss
        self.units = units
        self.commands: list[Sequence[str]] = []

    def __call__(self, command: Sequence[str]) -> str:
        self.commands.append(command)
        if command[0] == "ss":
            return self.ss
        asked = [word for word in command if word.endswith(".service")]
        return "\n\n".join(f"Id={u}\n{self.units.get(u, show())}" for u in asked) + "\n"


def network(pid: str) -> str | None:
    """El proceso 8 vive en su propia red; el 9, en la del equipo; el resto no se puede mirar."""
    return {"self": "net:[1]", "8": "net:[2]", "9": "net:[1]"}.get(pid)


def processes_in(cgroup: str) -> frozenset[str]:
    """`rpm-ostreed.service` no está en la lista, pero su proceso sí."""
    return frozenset({"rpm-ostree"} if cgroup.endswith("/rpm-ostreed.service") else {"otro"})


def ask(system: System) -> dict[str, object]:
    environ = {"HOME": "/no-existe", "XDG_DATA_DIRS": "/no-existe"}
    return report(system, LIST, environ, network, processes_in)


def ia(system: System) -> dict[str, tuple[object, object]]:
    pieces = ask(system)["ia"]
    assert isinstance(pieces, list)
    return {p["pieza"]: (p["aislada"], p["en_marcha"]) for p in pieces}


def test_every_piece_of_the_ai_is_isolated() -> None:
    assert ia(System()) == {name: (True, False) for name, _ in AI_PIECES}


def test_a_running_piece_is_checked_for_real() -> None:
    """No basta con lo que declara la unidad: el proceso tiene que vivir en otra red."""
    agent = "soia-agente.service"
    good = System(**{agent: show(ActiveState="active", MainPID="8")})
    assert ia(good)["agente"] == (True, True)
    bad = System(**{agent: show(ActiveState="active", MainPID="9")})
    assert ia(bad)["agente"] == (False, True)
    # De otro usuario: no se puede mirar y vale lo que dice systemd.
    other = System(**{"soia-ia-llama.service": show(ActiveState="active", MainPID="7")})
    assert ia(other)["modelo"] == (True, True)


@pytest.mark.parametrize(
    ("unit", "expected"),
    [
        (show(PrivateNetwork="no"), False),
        (show(RestrictAddressFamilies="AF_UNIX AF_INET"), False),
        (show(RestrictAddressFamilies=""), False),
        (show(LoadState="not-found"), None),
        ("", None),
    ],
)
def test_a_piece_with_network_or_unknown_is_not_called_isolated(
    unit: str, expected: bool | None
) -> None:
    # Basta con que falle una de las unidades de la pieza.
    assert ia(System(**{"soia-ia-voz-proxy.service": unit}))["voz"][0] is expected


def test_nothing_is_claimed_when_systemd_does_not_answer() -> None:
    done = report(lambda command: "", LIST, {}, network)
    assert done["red"] is None
    assert [p["aislada"] for p in done["ia"]] == [None] * len(AI_PIECES)  # type: ignore[attr-defined]


def test_pieces_cover_every_ai_unit_of_the_image() -> None:
    """Un servicio nuevo de la IA tiene que salir en la página de privacidad."""
    covered = {unit for _, units in AI_PIECES for unit in units}
    system = {p.name for p in (SYSTEMD / "system").glob("soia-ia-*.service")}
    user = {unit for name, units in AI_PIECES if name in USER_PIECES for unit in units}
    assert covered == system | user
    assert all((SYSTEMD / "user" / unit).exists() for unit in user)


def test_connections_are_grouped_by_who_makes_them() -> None:
    done = ask(System())
    using = done["red"]
    assert isinstance(using, list)
    assert [(o["clase"], o["unidad"], o["nombre"]) for o in using] == [
        ("desconocida", "tailscaled.service", "tailscaled"),
        ("persona", "app-flatpak-org.mozilla.firefox-4321.scope", "firefox"),
        ("sistema", "avahi-daemon.service", "avahi-daemon"),
        ("sistema", "chronyd.service", "chronyd"),
        ("sistema", "init.scope", "init"),
        ("sistema", "app-org.kde.kdeconnect.daemon@autostart.service", "kdeconnectd"),
        ("sistema", "rpm-ostreed.service", "rpm-ostreed"),
    ]
    assert done["sin_identificar"] == 1


def test_no_address_leaves_the_report() -> None:
    assert "93.184" not in str(ask(System())) and "443" not in str(ask(System()))


def test_local_and_closing_connections_do_not_count() -> None:
    processes = [s.cgroup.rsplit("/", 1)[-1] for s in sockets(SS)]
    assert "cups.service" not in processes and "systemd-resolved.service" not in processes
    assert len(processes) == 9


def test_only_fixed_commands_run() -> None:
    system = System()
    ask(system)
    assert [c[0] for c in system.commands] == ["ss", "systemctl", "systemctl"]
    assert all("sudo" not in c and "pkexec" not in c for c in system.commands)


def test_the_list_of_the_image_is_read() -> None:
    units, processes = documented(LIST.read_text(encoding="utf-8"))
    assert "chronyd.service" in units and "kdeconnectd" in processes
    assert "soia-agente.service" not in units  # es «local»


@pytest.mark.parametrize(
    ("unit", "app"),
    [
        ("app-flatpak-org.mozilla.firefox-4321.scope", "org.mozilla.firefox"),
        ("app-org.kde.konsole-99.scope", "org.kde.konsole"),
        ("app-org.kde.kate@0f3c.service", "org.kde.kate"),
        ("app-org.kde.kdeconnect.daemon@autostart.service", "org.kde.kdeconnect.daemon"),
        (r"app-visual\x2dstudio\x2dcode-12.scope", "visual-studio-code"),
        ("chronyd.service", ""),
        ("session-2.scope", ""),
    ],
)
def test_app_id(unit: str, app: str) -> None:
    assert app_id(unit) == app


def test_desktop_name(tmp_path: Path) -> None:
    (tmp_path / "org.x.Y.desktop").write_text(
        "[Desktop Entry]\nName=Mail\nName[es]=Correo\x07\nName[fr]=Courriel\n"
        "[Desktop Action a]\nName=Otro\n",
        encoding="utf-8",
    )
    missing = tmp_path / "no"
    assert desktop_name("org.x.Y", [missing, tmp_path]) == "Correo"
    assert desktop_name("org.x.Y", [tmp_path], "de") == "Mail"
    assert desktop_name("org.x.Z", [tmp_path]) == ""
    assert desktop_name("../org.x.Y", [tmp_path]) == ""
