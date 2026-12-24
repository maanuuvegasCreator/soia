"""explain_error: qué significa un aviso, o qué ha fallado, y qué hacer (f11-explicar-error).

Solo lectura. Lo reconocen las reglas de `soia_core.problems`; al modelo le queda explicar los
avisos que no están entre los corrientes.
"""

from __future__ import annotations

from collections.abc import Mapping

from soia_core import apps, phrases, problems
from soia_core.tool import Outcome, Plan

NOTHING = "En las últimas 24 horas no ha fallado nada que puedas notar."
WRITE_IT = "Si te ha salido un aviso, escríbeme lo que dice y te lo explico."
CLOSES = "(cerro|cierra|ha cerrado)"
ASKING_APP = tuple(
    phrases.compile_phrase(phrase, lambda _: phrases.TEXT)
    for phrase in (
        f"[por que] se [me] {CLOSES} [solo|sola] {{aviso}}",
        f"[por que] [el|la] {{aviso}} se [me] {CLOSES} [solo|sola]",
        "[por que] (falla|ha fallado) {aviso}",
        "[que le pasa a|que ha pasado con] {aviso} [que] se [me] (cierra|cerro|ha cerrado)",
    )
)
ASKING_NOTICE = tuple(
    phrases.compile_phrase(phrase, lambda _: phrases.TEXT)
    for phrase in (
        "que (significa|quiere decir) [el|este|ese] [error|aviso|mensaje] [de] {aviso}",
        "[me] (sale|ha salido|aparece|ha aparecido|da|pone|dice) [un|el|este] "
        "[error|aviso|mensaje] [de|que dice|que pone] {aviso}",
        "[explicame|que es] [el|este|ese|un] (error|aviso|mensaje) [de] {aviso}",
    )
)


def understand(request: str) -> dict[str, object] | None:
    """«¿Por qué se ha cerrado Firefox?» y «¿qué significa “no queda espacio”?», sin el modelo. Solo
    si es un programa instalado o un aviso conocido."""
    words = phrases.split(request)
    if words is None:
        return None
    for phrase in ASKING_APP:
        found = phrase.match(words)
        if found is not None and len(called := apps.exact(str(found["aviso"]))) == 1:
            return {"aviso": called[0].name}
    if any(phrase.match(words) for phrase in ASKING_NOTICE) and problems.known(request):
        return {"aviso": request.strip()[:500]}
    return None


def plan(args: Mapping[str, object]) -> Plan:
    about = "Buscar qué significa el aviso." if args.get("aviso") else "Mirar qué ha fallado."
    return Plan(summary=about)


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    asked = str(args.get("aviso") or "").strip()
    if asked and (notice := problems.known(asked)):
        return Outcome(result={"aviso": asked, "significa": notice.text}, brief=notice.text)
    found = problems.recent()
    called = apps.exact(asked) if asked else []
    if called:
        app = called[0]
        own = [p for p in found if p.app == app.id]
        brief = problems.told(own) or (
            f"No consta que {app.name} haya fallado en las últimas 24 horas. {WRITE_IT}"
        )
        return Outcome(result={"fallos": problems.as_data(own)}, brief=brief)
    result: dict[str, object] = {"fallos": problems.as_data(found)}
    if asked:
        # Ni aviso conocido ni programa: que lo explique el modelo, con lo que se ve en el equipo.
        return Outcome(result={"aviso": asked, "conocido": False, **result})
    return Outcome(result=result, brief=problems.told(found) or f"{NOTHING} {WRITE_IT}")


def undo(undo_data: Mapping[str, object]) -> None:
    """No cambia nada: no hay nada que deshacer."""
