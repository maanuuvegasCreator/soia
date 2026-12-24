"""remove_app: quitar una aplicación de Flathub de todo el equipo (f10-programas).

Nivel `sistema`, por `soia-instalador`, igual que instalarla (decisión 43). Deshacer es volver a
instalarla, así que `plan()` comprueba antes que se puede: que sigue en Flathub y que vino de ahí.
Los datos de la persona (`~/.var/app`) no se tocan.
"""

from __future__ import annotations

from collections.abc import Mapping

from soia_core import apps, phrases
from soia_core.installer import INSTALL_TIMEOUT, REMOTE, InstallerError, request
from soia_core.tool import ArgumentError, Outcome, Plan

ASKING = phrases.compile_phrase(
    "(quita|quitame|quitar|quites|desinstala|desinstalame|desinstalar|desinstales|elimina|eliminar"
    "|borra|borrar) {aplicacion}",
    lambda _: phrases.TEXT,
)


def understand(request: str) -> dict[str, object] | None:
    """«Quita Spotify», sin el modelo. Solo si un programa se llama justo así."""
    words = phrases.split(request)
    found = ASKING.match(words) if words else None
    if found is None or len(called := apps.exact(str(found["aplicacion"]))) != 1:
        return None
    return {"aplicacion": called[0].id}


def plan(args: Mapping[str, object]) -> Plan:
    app = apps.one(str(args["aplicacion"]))
    app_id = apps.from_flathub(app)
    try:
        there = request({"accion": "info", "id": app_id})
    except InstallerError as exc:
        # Sin poder reinstalarla no habría vuelta atrás.
        raise ValueError(
            f"No puedo comprobar que {app.name} se pueda volver a instalar. ¿Hay internet?"
        ) from exc
    if not there.get("instalada"):
        raise ArgumentError(f"{app.name} está instalada solo para ti: quítala desde Discover")
    if there.get("origen") != REMOTE:
        raise ArgumentError(
            f"{app.name} no vino de Flathub y no podría volver a ponerla: quítala desde Discover"
        )
    whole = apps.same_flatpak(app_id)
    name = next((a.name for a in whole if a.id == app_id), app.name)
    changes = ["Se quita para todas las personas de este equipo."]
    if others := sorted(a.name for a in whole if a.name != name):
        changes.append(f"Se quitan también: {', '.join(others)}.")
    changes.append("Tus archivos y su configuración se conservan.")
    return Plan(
        summary=f"Quitar «{name}».",
        changes=tuple(changes),
        undo_data={"id": app_id, "nombre": name},
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    assert plan.undo_data is not None
    _ask("desinstalar", plan.undo_data)
    return Outcome(result={"quitada": plan.undo_data["nombre"], "id": plan.undo_data["id"]})


def undo(undo_data: Mapping[str, object]) -> None:
    _ask("instalar", undo_data)


def _ask(action: str, app: Mapping[str, object]) -> None:
    try:
        request({"accion": action, "id": str(app["id"])}, timeout=INSTALL_TIMEOUT + 60)
    except InstallerError as exc:
        raise ValueError(str(exc)) from exc
