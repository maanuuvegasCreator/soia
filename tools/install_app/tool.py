"""install_app: instalar una aplicación de Flathub para todo el equipo (f4-flatpak).

Nivel `sistema` (decisión 43). El agente no tiene red ni privilegios: esta herramienta solo
le pide las cosas a `soia-instalador` por su socket Unix, y el instalador vuelve a comprobar
con polkit que la persona puede instalar aplicaciones antes de ejecutar `flatpak`.

- plan(): busca la aplicación en Flathub (si no es un identificador exacto, por su nombre) y
  guarda el punto de restauración: si ya estaba instalada.
- apply(): la instala. undo(): la desinstala, solo si no estaba antes (los datos de la
  persona en ~/.var/app se conservan).
"""

from __future__ import annotations

from collections.abc import Mapping

from soia_core.installer import (
    APP_ID,
    INSTALL_TIMEOUT,
    InstallerError,
    request,
)
from soia_core.tool import Outcome, Plan


def _find(text: str) -> dict[str, object]:
    """La ficha de la aplicación en Flathub, a partir de su id o de su nombre."""
    if APP_ID.match(text):
        try:
            return request({"accion": "info", "id": text})
        except InstallerError:
            text = text.rsplit(".", 1)[-1]  # p. ej. org.gimp.Gimp mal escrito → «Gimp»
    found = request({"accion": "buscar", "texto": text}).get("resultados")
    # El instalador ya los ordena (primero lo que se llama justo así). Los manuales y los
    # complementos salen en la búsqueda pero no son aplicaciones: su ficha no existe y se
    # pasa al siguiente.
    for result in found if isinstance(found, list) else []:
        if isinstance(result, dict):
            try:
                return request({"accion": "info", "id": str(result.get("id"))})
            except InstallerError:
                continue
    raise ValueError(f"no encuentro «{text}» en Flathub")


def plan(args: Mapping[str, object]) -> Plan:
    text = " ".join(str(args["aplicacion"]).split())
    try:
        app = _find(text)
    except InstallerError as exc:
        raise ValueError(str(exc)) from exc
    name = str(app.get("nombre") or app["id"])
    app_id = str(app["id"])
    installed = bool(app.get("instalada"))
    if installed:
        changes: tuple[str, ...] = (f"«{name}» ya está instalada: no cambia nada.",)
    else:
        details = [f"Aplicación: {name} ({app_id}), de Flathub, para todos los usuarios."]
        if app.get("version"):
            details.append(f"Versión: {app['version']}")
        if app.get("descarga"):
            details.append(
                f"Descarga: {app['descarga']}, más sus componentes si faltan (necesita internet)"
            )
        changes = tuple(details)
    return Plan(
        summary=f"Instalar «{name}».",
        changes=changes,
        undo_data={"id": app_id, "nombre": name, "estaba_instalada": installed},
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    assert plan.undo_data is not None
    app_id = str(plan.undo_data["id"])
    try:
        done = request({"accion": "instalar", "id": app_id}, timeout=INSTALL_TIMEOUT + 60)
    except InstallerError as exc:
        raise ValueError(str(exc)) from exc
    return Outcome(
        result={
            "instalada": plan.undo_data["nombre"],
            "id": app_id,
            "ya_estaba": done.get("ya_estaba"),
        }
    )


def undo(undo_data: Mapping[str, object]) -> None:
    if undo_data.get("estaba_instalada"):
        return  # ya estaba antes: deshacer no la quita
    try:
        request({"accion": "desinstalar", "id": str(undo_data["id"])}, timeout=INSTALL_TIMEOUT + 60)
    except InstallerError as exc:
        raise ValueError(str(exc)) from exc
