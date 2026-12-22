"""search_documents: buscar en los documentos por lo que dicen (f6-busqueda-semantica).

Nivel `leer`: no cambia nada. Antes de buscar pone al día el índice durante unos segundos
(lo nuevo o cambiado); lo que no dé tiempo lo sigue leyendo el agente en segundo plano.
Sin el modelo de búsqueda (se descarga solo si la persona la activa) dice cómo activarla.
"""

from __future__ import annotations

import time
from collections.abc import Mapping

from soia_core.llm import EmbeddingClient, LlmError
from soia_core.search import Embedder, Index, SearchError, shown
from soia_core.search_model import HOW_TO_ENABLE, installed
from soia_core.tool import Outcome, Plan

REFRESH_SECONDS = 20.0
TOP = 5
# Al modelo se le cuenta el texto de los que se acercan al mejor y, de los demás, solo el nombre
# (la app los recibe todos): leer documentos que no vienen a cuento tardaba más que contestar.
TOLD = 3
CLOSE = 0.7  # parte de la nota del mejor


def embedder() -> Embedder:
    return EmbeddingClient()


def ready() -> bool:
    return installed()


def brief(folders: list[str], hits: list[tuple[str, str, float]], pending: int) -> str:
    """Lo mismo, como se le cuenta al modelo: el texto, solo de los que más se parecen."""
    if not hits:
        text = f"No hay ningún documento parecido en {', '.join(folders)}."
    else:
        enough = hits[0][2] * CLOSE
        close = [h for place, h in enumerate(hits[:TOLD]) if place == 0 or h[2] >= enough]
        text = "Documentos encontrados, del más al menos parecido:\n" + "\n".join(
            f"- «{name}»: {snippet}" for name, snippet, _ in close
        )
        others = [f"«{name}»" for name, _, _ in hits[len(close) : TOLD]]
        if others:
            text += f"\nSe parecen menos: {', '.join(others)}."
    if pending:
        text += f"\nFaltan {pending} documentos por leer: puede haber más."
    return text


def plan(args: Mapping[str, object]) -> Plan:
    return Plan(summary=f"Buscar en tus documentos: «{args['consulta']}».")


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    query = str(args["consulta"])
    if not ready():
        return Outcome(result={"aviso": HOW_TO_ENABLE})
    index = Index()
    try:
        folders = index.folders()
        if not folders:
            return Outcome(
                result={
                    "carpetas": [],
                    "aviso": "Todavía no hay ninguna carpeta en la búsqueda. La persona puede "
                    "pedir que se añada una, p. ej. «busca también en Documentos».",
                }
            )
        model = embedder()
        pending = index.refresh(model, deadline=time.monotonic() + REFRESH_SECONDS)
        hits = index.search(model, query, TOP)
    except SearchError as exc:
        raise ValueError(str(exc)) from exc
    except LlmError as exc:
        raise ValueError(f"la búsqueda no está lista: {exc}") from exc
    result: dict[str, object] = {
        "carpetas": [shown(f) for f in folders],
        "resultados": [{"archivo": shown(h.path), "fragmento": h.snippet} for h in hits],
    }
    if pending:
        result["aviso"] = f"Faltan {pending} documentos por leer: los resultados pueden cambiar."
    found = [(shown(h.path), h.snippet, h.score) for h in hits]
    return Outcome(result=result, brief=brief([shown(f) for f in folders], found, pending))


def undo(undo_data: Mapping[str, object]) -> None:
    return None
