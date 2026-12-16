"""Comprueba que la ISO PÚBLICA no lleva nada de la imagen de pruebas.

Falla si image/disk_config/iso.toml define usuarios, grupos, claves SSH o activa sshd (por
blueprint, argumentos de kernel o kickstart). Se ejecuta en CI (job Lint) y en `just check`.
Uso: python3 image/tests/check_iso_publica.py   (desde la raíz del repo)
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

ISO = Path("image/disk_config/iso.toml")


def problems(config: dict[str, object]) -> list[str]:
    found: list[str] = []
    custom = config.get("customizations", {})
    if not isinstance(custom, dict):
        return ["customizations no es una tabla"]
    for key in ("user", "group", "sshkey"):
        if key in custom:
            found.append(f"define customizations.{key}")
    services = custom.get("services", {})
    if isinstance(services, dict) and any("ssh" in str(s) for s in services.get("enabled", [])):
        found.append("activa sshd en customizations.services")
    kernel = custom.get("kernel", {})
    if isinstance(kernel, dict) and "ssh" in str(kernel.get("append", "")):
        found.append("activa sshd en los argumentos del kernel")
    installer = custom.get("installer", {})
    kickstart = installer.get("kickstart", {}) if isinstance(installer, dict) else {}
    contents = str(kickstart.get("contents", "")) if isinstance(kickstart, dict) else ""
    patterns = {
        r"^\s*user\s": "el kickstart crea usuarios",
        r"^\s*rootpw\s": "el kickstart fija la contraseña de root",
        r"^\s*sshkey\s": "el kickstart instala claves SSH",
        r"sshd": "el kickstart menciona sshd",
        r"^\s*services\s.*--enabled": "el kickstart activa servicios",
    }
    for pattern, message in patterns.items():
        if re.search(pattern, contents, re.MULTILINE):
            found.append(message)
    return found


def main() -> int:
    config = tomllib.loads(ISO.read_text(encoding="utf-8"))
    errors = problems(config)
    for error in errors:
        print(f"FALLO {ISO}: {error} (la ISO pública no puede llevar nada de pruebas)")
    if not errors:
        print(f"OK    {ISO}: sin usuarios, claves SSH ni sshd")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
