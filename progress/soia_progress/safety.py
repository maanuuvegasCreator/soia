"""Protecciones para no publicar nunca datos que no deben ser públicos.

- `clean_text` quita los trailers de los commits (Co-Authored-By, Signed-off-by…), que
  llevan direcciones de correo, y sustituye cualquier correo que quede por «[correo]».
- `find_secrets` busca en la página generada cosas con forma de token o de clave privada.
  Si encuentra alguna, el generador se niega a escribir la página (y el CI falla).
"""

from __future__ import annotations

import re

TRAILER = re.compile(r"^[A-Za-z][A-Za-z-]*-by:\s", re.IGNORECASE)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")

SECRET_PATTERNS: dict[str, re.Pattern[str]] = {
    "token de GitHub": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    "clave privada": re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    "clave de AWS": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "token de Slack": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "clave de API genérica": re.compile(r"\bsk-[A-Za-z0-9]{32,}"),
}


def clean_text(text: str) -> str:
    """Texto de un commit apto para publicar: sin trailers y sin correos."""
    lines = [line for line in text.splitlines() if not TRAILER.match(line.strip())]
    return EMAIL.sub("[correo]", "\n".join(lines)).strip()


def find_secrets(text: str, extra: list[str] | None = None) -> list[str]:
    """Nombres de lo que parece un secreto dentro de `text` (vacío si no hay nada).

    `extra`: valores concretos que nunca deben aparecer (p. ej. el GITHUB_TOKEN del build).
    """
    found = [name for name, pattern in SECRET_PATTERNS.items() if pattern.search(text)]
    for value in extra or []:
        if len(value) >= 8 and value in text:
            found.append("un valor secreto del entorno de build")
    return found
