"""open_app: abrir un programa instalado (f10-programas).

Nivel `leer`: no cambia nada del equipo, así que no pide confirmación. Solo abre programas del menú
de la persona, sin argumentos, y no lo hace el agente, que no tiene red: se lo pide a systemd
(`soia_core.apps.launch`, decisión 73).
"""

from __future__ import annotations

from collections.abc import Mapping

from soia_core import apps, phrases
from soia_core.tool import Outcome, Plan

ASKING = phrases.compile_phrase(
    "(abre|abreme|abrir|abrirme|abras|ejecuta|ejecutar|lanza|lanzar|inicia|iniciar) {aplicacion}",
    lambda _: phrases.TEXT,
)


def understand(request: str) -> dict[str, object] | None:
    """«Abre Firefox», sin el modelo. Solo si un programa se llama justo así: «abre mis documentos»
    no es para esta herramienta."""
    words = phrases.split(request)
    found = ASKING.match(words) if words else None
    if found is None or len(called := apps.exact(str(found["aplicacion"]))) != 1:
        return None
    return {"aplicacion": called[0].id}


def plan(args: Mapping[str, object]) -> Plan:
    app = apps.one(str(args["aplicacion"]))
    return Plan(summary=f"Abrir {app.name}.", opens_window=True)


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    app = apps.one(str(args["aplicacion"]))
    apps.launch(app)
    return Outcome(result={"abierto": app.name, "id": app.id}, brief=f"Abriendo {app.name}.")


def undo(undo_data: Mapping[str, object]) -> None:
    """No cambia nada: no hay nada que deshacer."""
