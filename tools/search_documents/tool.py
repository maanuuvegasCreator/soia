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


def embedder() -> Embedder:
    return EmbeddingClient()


def ready() -> bool:
    return installed()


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
    return Outcome(result=result)


def undo(undo_data: Mapping[str, object]) -> None:
    return None
