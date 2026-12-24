"""Las conversaciones en curso: una por ventana (f11-barra-rapida, decisión 76).

La ventana del Asistente y la barra rápida preguntan al mismo agente. Cada una lleva la suya, para
que una duda suelta en la barra no cambie de qué se estaba hablando en la ventana. Lo que se ha
visto en una se puede seguir en la otra: por eso se guarda también lo que enseñó, no solo lo que
necesita el modelo.

Solo en memoria: se pierde al cerrar la sesión y nunca llega al disco.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field

MAX_TALKS = 4  # las que se recuerdan a la vez; sobra la que lleva más tiempo sin usarse
MAX_SEEN = 20  # preguntas y respuestas de cada una

NAME = re.compile(r"[\w-]{1,64}")


@dataclass
class Talk:
    turns: list[list[dict[str, str]]] = field(default_factory=list)  # lo que ve el modelo
    seen: list[dict[str, object]] = field(default_factory=list)  # lo que ve la persona

    def note(self, request: str | None, reply: Mapping[str, object]) -> None:
        """Apunta una respuesta (y la pregunta, si la hubo). De lo consultado basta con el qué."""
        actions = reply.get("acciones")
        brief = [{"resumen": a["resumen"]} for a in actions] if isinstance(actions, list) else []
        self.seen.append(copy.deepcopy({"peticion": request, **reply, "acciones": brief}))
        del self.seen[:-MAX_SEEN]

    def settle(self, ids: Collection[str]) -> bool:
        """Estos cambios ya están contestados o deshechos: no se pueden volver a ofrecer.
        Devuelve si eran de esta conversación."""
        found = False
        for item in self.seen:
            offered = [item["pendiente"]] if item.get("pendiente") else item.get("pendientes")
            waiting = [p for p in _dicts(offered) if p["id"] not in ids]
            settled = [p for p in _dicts(offered) if p["id"] in ids]
            if settled:
                found = True
                item["pendiente"], item["pendientes"] = None, waiting
                item["contestados"] = [*_dicts(item.get("contestados")), *settled]
            if [p for p in _dicts([item.get("recordar")]) if p["id"] in ids]:
                found, item["recordar"] = True, None
            done = [item["hecho"]] if item.get("hecho") else item.get("hechos")
            for entry in _dicts(done):
                if entry["id"] in ids:
                    found = True
                    entry["se_puede_deshacer"] = False
        return found


def _dicts(value: object) -> list[dict[str, object]]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


class Talks:
    """Las conversaciones por su nombre, que lo pone cada ventana («» es la de siempre)."""

    def __init__(self) -> None:
        self._by_name: dict[str, Talk] = {}

    def open(self, name: str, follow: bool) -> Talk:
        """La conversación con ese nombre; vacía si no se sigue o si ya no se recuerda."""
        old = self._by_name.pop(name, None)  # al volver a ponerla queda la última
        talk = old if follow and old is not None else Talk()
        self._by_name[name] = talk
        while len(self._by_name) > MAX_TALKS:
            del self._by_name[next(iter(self._by_name))]
        return talk

    def seen(self, name: str) -> list[dict[str, object]]:
        talk = self._by_name.get(name)
        return copy.deepcopy(talk.seen) if talk else []

    def answered(self, ids: Collection[str], reply: Mapping[str, object]) -> None:
        """Lo que ha pasado al confirmar, descartar o deshacer, en la conversación de donde salió
        (si se hizo desde el Historial de algo antiguo, en ninguna)."""
        for talk in self._by_name.values():
            if talk.settle(ids):
                talk.note(None, reply)
                return

    def clear(self) -> None:
        self._by_name.clear()
