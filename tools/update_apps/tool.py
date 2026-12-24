"""update_apps: actualizar ya las aplicaciones de Flathub (f10-programas).

Nivel `sistema`, por `soia-instalador`. Las aplicaciones ya se actualizan solas cada día; esto es
para no esperar. `plan()` guarda la versión exacta que hay de cada una, y deshacer vuelve a ella
(pide la contraseña: una versión antigua no lleva los arreglos de seguridad de la nueva).
"""

from __future__ import annotations

from collections.abc import Mapping

from soia_core import apps, phrases
from soia_core.installer import INSTALL_TIMEOUT, InstallerError, request
from soia_core.tool import NothingToDo, Outcome, Plan

MAX_LISTED = 8  # aplicaciones que se enumeran al pedir confirmación
ASKING = phrases.compile_phrase(
    "(actualiza|actualizame|actualizar|actualices) {aplicacion}", lambda _: phrases.TEXT
)


def understand(request: str) -> dict[str, object] | None:
    """«Actualiza Firefox», sin el modelo. «Actualiza el sistema» no es para esta herramienta."""
    words = phrases.split(request)
    found = ASKING.match(words) if words else None
    called = apps.exact(str(found["aplicacion"])) if found else []
    return {"aplicacion": called[0].id} if len(called) == 1 and called[0].flatpak else None


def plan(args: Mapping[str, object]) -> Plan:
    said = str(args.get("aplicacion", "")).strip()
    app = apps.one(said) if said else None
    wanted = apps.from_flathub(app) if app else None
    found = _ask({"accion": "pendientes"}).get("pendientes")
    pending = [p for p in found if isinstance(p, dict)] if isinstance(found, list) else []
    if wanted is not None:
        pending = [p for p in pending if p.get("id") == wanted]
    if not pending:
        raise NothingToDo(
            f"{app.name} ya está al día." if app else "Todos los programas están al día."
        )
    lines = [f"{p['nombre']} {p.get('version', '')}".strip() for p in pending]
    if len(lines) > MAX_LISTED:
        lines = [*lines[:MAX_LISTED], f"y {len(lines) - MAX_LISTED} más"]
    one = pending[0]["nombre"] if len(pending) == 1 else None
    return Plan(
        summary=f"Actualizar {one}." if one else f"Actualizar {len(pending)} programas.",
        changes=(*lines, "Los que estén abiertos cambian al volver a abrirlos."),
        undo_data={
            "aplicaciones": [
                {"id": p["id"], "nombre": p["nombre"], "commit": p["commit"]} for p in pending
            ]
        },
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    assert plan.undo_data is not None
    done = _each("actualizar", plan.undo_data)
    return Outcome(result={"actualizados": done})


def undo(undo_data: Mapping[str, object]) -> None:
    _each("volver", undo_data)


def _ask(message: dict[str, object], timeout: float = 120) -> dict[str, object]:
    try:
        return request(message, timeout=timeout)
    except InstallerError as exc:
        raise ValueError(str(exc)) from exc


def _each(action: str, data: Mapping[str, object]) -> list[str]:
    """Una a una; si alguna falla se sigue con las demás y se dice cuáles."""
    done, failed = [], []
    listed = data["aplicaciones"]
    assert isinstance(listed, list)
    for app in listed:
        try:
            _ask(
                {"accion": action, "id": app["id"], "commit": app["commit"]},
                timeout=INSTALL_TIMEOUT + 60,
            )
            done.append(str(app["nombre"]))
        except ValueError as exc:
            failed.append(f"{app['nombre']} ({str(exc).rstrip('.')})")
    if failed:
        rest = "; los demás, sí" if done else ""
        raise ValueError(f"no se ha podido con {', '.join(failed)}{rest}")
    return done
