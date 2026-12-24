"""delete_routine: quitar una rutina (f6-automatizaciones) o un recordatorio. Deshacer lo vuelve
a poner.

La persona no tiene por qué saber el nombre exacto: «quita la rutina del perfil de ahorro»
(f6-quitar-rutina). Si no hay una con ese nombre o id, se busca por palabras, sin modelo:
en el nombre, en qué hace y en cuándo. Solo se elige si **una** encaja mejor que las demás.
Si hay empate o no encaja ninguna, `plan()` lo rechaza con los nombres que hay, para que el
modelo pregunte o corrija (`ArgumentError`). En cualquier caso, la persona ve qué rutina se
quita antes de confirmar.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import asdict

from soia_core import reminders
from soia_core.reminders import Reminder, ReminderError, Reminders
from soia_core.routines import Routine, RoutineError, Routines, from_dict
from soia_core.tool import ArgumentError, Outcome, Plan

# Palabras con las que la persona puede referirse a lo que hace cada herramienta.
TOPICS = {
    "clean_downloads": "limpiar borrar vaciar carpeta descargas",
    "color_scheme": "tema modo colores",
    "power_profile": "perfil energia bateria",
    "device_mode": "modo",
    "wallpaper": "fondo pantalla escritorio",
}
# Lo que no distingue una rutina de otra.
IGNORED_WORDS = (
    "rutina rutinas recordatorio recordatorios recuerdes recuerda avises alarma lo "
    "quita quitar quitame borra borrar borrame elimina eliminar eliminame "
    "cancela cancelar anula anular deja dejar dejes de del la las el los lo le les que "
    "una uno un al por para con sin mi mis me ya no quiero quieres hagas haga hace hacer "
    "pon pongas ponga poner esa ese esta este eso solo sola cada todos todas dia dias"
)
IGNORED = frozenset(IGNORED_WORDS.split())
MAX_LISTED = 5

Item = Routine | Reminder


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", _plain(text)) if w not in IGNORED}


def _same(a: str, b: str) -> bool:
    """La misma palabra, o una empieza por la otra («sábados» y «sábado»)."""
    short, long = sorted((a, b), key=len)
    return short == long or (len(short) >= 4 and long.startswith(short))


def _name(item: Item) -> str:
    return item.nombre if isinstance(item, Routine) else item.texto


def _about(routine: Item) -> set[str]:
    if isinstance(routine, Reminder):
        return _words(f"{routine.texto} {routine.when()}")
    values = " ".join(str(v) for v in routine.argumentos.values())
    topic = TOPICS.get(routine.herramienta, "")
    return _words(f"{routine.nombre} {topic} {values} {routine.when()}")


def _score(asked: set[str], routine: Item) -> int:
    about = _about(routine)
    return sum(1 for word in asked if any(_same(word, other) for other in about))


def _names(routines: list[Item]) -> str:
    shown = ", ".join(f"«{_name(r)}»" for r in routines[:MAX_LISTED])
    return shown + (" y otras" if len(routines) > MAX_LISTED else "")


def choose(text: str, routines: list[Item]) -> Item:
    """La rutina o el recordatorio a los que se refiere `text`, o `ArgumentError` con lo que hay."""
    wanted = " ".join(text.split()).casefold()
    for routine in routines:
        if routine.id == text or _name(routine).casefold() == wanted:
            return routine
    if not routines:
        raise ArgumentError("la persona no tiene ninguna rutina ni ningún recordatorio")
    asked = _words(text)
    scored = sorted(((_score(asked, r), r) for r in routines), key=lambda s: -s[0])
    best = scored[0][0]
    if best == 0:
        raise ArgumentError(
            f"no hay ninguna rutina ni recordatorio «{text}». Lo que hay: {_names(routines)}. "
            "Si no está claro cuál quiere quitar, pregúntaselo"
        )
    tied = [r for score, r in scored if score == best]
    if len(tied) > 1:
        raise ArgumentError(
            f"«{text}» puede ser cualquiera de estas: {_names(tied)}. Pregunta cuál quiere "
            "quitar, o usa su nombre exacto"
        )
    return tied[0]


def plan(args: Mapping[str, object]) -> Plan:
    try:
        found: list[Item] = [*Routines().items(), *Reminders().items()]
    except (RoutineError, ReminderError) as exc:
        raise ValueError(str(exc)) from exc
    routine = choose(str(args["rutina"]), found)
    if isinstance(routine, Reminder):
        return Plan(
            summary=f"Quitar el recordatorio «{routine.texto}» ({routine.when()}).",
            changes=("Ya no te avisará.",),
            undo_data=asdict(routine),
        )
    return Plan(
        summary=f"Quitar la rutina «{routine.nombre}» ({routine.when()}).",
        changes=("Deja de hacerse sola. Lo que ya hizo sigue en el historial.",),
        undo_data=asdict(routine),  # tal como está, para poder volver a ponerla
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    assert plan.undo_data is not None
    wanted = str(plan.undo_data["id"])
    removed: Item | None
    removed = Reminders().remove(wanted) if _is_reminder(plan.undo_data) else None
    removed = removed or Routines().remove(wanted)
    if removed is None:
        raise ValueError("ya no existía")
    return Outcome(result={"quitada": _name(removed)})


def _is_reminder(saved: Mapping[str, object]) -> bool:
    return "texto" in saved


def undo(undo_data: Mapping[str, object]) -> None:
    try:
        if _is_reminder(undo_data):
            Reminders().add(reminders.from_dict(undo_data))
        else:
            Routines().add(from_dict(undo_data))
    except (RoutineError, ReminderError) as exc:
        raise ValueError(str(exc)) from exc
