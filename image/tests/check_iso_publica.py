"""Comprueba que la ISO PÚBLICA no lleva nada de la imagen de pruebas ni filtra datos.

La ISO se genera con osbuild/image-builder a partir del contenedor instalador
(image/installer/, decisión 27 de docs/arquitectura.md). Falla si:

- el kickstart parcial (image/installer/interactive-defaults.ks) crea usuarios, fija la
  contraseña de root, instala claves SSH, activa sshd u otros servicios;
- algún archivo del contenedor instalador lleva una clave SSH, sudo sin contraseña o sshd;
- alguna entrada del menú de la ISO (image/installer/iso.yaml) no lleva inst.geoloc=0
  (privacidad: Anaconda no consulta geoip.fedoraproject.org);
- el contenedor instalador no exige la firma (enforce-container-sigpolicy): Anaconda ejecuta
  `bootc install` desde él y no lee la configuración de la imagen que instala;
- algún .toml de image/disk_config contiene una contraseña (regla del proyecto: nunca
  contraseñas en el repo, ni siquiera de prueba).

Se ejecuta en CI (job Lint) y en `just check`.
Uso: python3 image/tests/check_iso_publica.py   (desde la raíz del repo)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

INSTALLER = Path("image/installer")
KICKSTART = INSTALLER / "interactive-defaults.ks"
ISO_MENU = INSTALLER / "iso.yaml"
CONTAINERFILE = INSTALLER / "Containerfile"
DISK_CONFIG = Path("image/disk_config")


def kickstart_problems(contents: str) -> list[str]:
    found: list[str] = []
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


def installer_problems(files: dict[str, str]) -> list[str]:
    """Nada del disco de pruebas (vm.toml) puede acabar en el contenedor instalador."""
    patterns = {
        r"ssh-(ed25519|rsa|ecdsa)": "lleva una clave SSH",
        r"NOPASSWD": "da sudo sin contraseña",
        r"systemd\.wants=sshd|enable\s+sshd": "activa sshd",
        r"disk_config/vm\.toml": "usa la configuración del disco de pruebas",
    }
    found: list[str] = []
    for name, text in sorted(files.items()):
        for pattern, message in patterns.items():
            if re.search(pattern, text):
                found.append(f"{name}: {message}")
    return found


def geoloc_problems(menu: str) -> list[str]:
    """Cada línea `linux:` del menú debe desactivar la geolocalización de Anaconda."""
    lines = [line for line in menu.splitlines() if line.strip().startswith("linux:")]
    if not lines:
        return ["el menú no tiene ninguna entrada linux:"]
    return [
        f"entrada sin inst.geoloc=0: {line.strip()}"
        for line in lines
        if "inst.geoloc=0" not in line
    ]


def signature_problems(containerfile: str) -> list[str]:
    """El instalador debe dejar el sistema marcado para exigir nuestra firma (docs/firma.md)."""
    orders = "\n".join(
        line for line in containerfile.splitlines() if not line.lstrip().startswith("#")
    )
    wanted = r"enforce-container-sigpolicy = true.*> /usr/lib/bootc/install/\S+\.toml"
    if re.search(wanted, orders):
        return []
    return ["no escribe enforce-container-sigpolicy = true en /usr/lib/bootc/install"]


def passwords_in(folder: Path) -> list[str]:
    """Regla del proyecto: ninguna contraseña en el repo, ni siquiera de prueba."""
    found = []
    for toml_file in sorted(folder.glob("*.toml")):
        text = toml_file.read_text(encoding="utf-8")
        if re.search(r"^\s*(password|rootpw)\s*=", text, re.MULTILINE) or re.search(
            r"^\s*(rootpw|user\s.*--password)", text, re.MULTILINE
        ):
            found.append(f"{toml_file}: contiene una contraseña")
    return found


def main() -> int:
    errors = [
        f"{KICKSTART}: {e}"
        for e in kickstart_problems(KICKSTART.read_text(encoding="utf-8"))
    ]
    files = {
        str(f): f.read_text(encoding="utf-8")
        for f in sorted(INSTALLER.iterdir())
        if f.is_file()
    }
    errors += installer_problems(files)
    errors += [
        f"{ISO_MENU}: {e}"
        for e in geoloc_problems(ISO_MENU.read_text(encoding="utf-8"))
    ]
    errors += [
        f"{CONTAINERFILE}: {e}"
        for e in signature_problems(CONTAINERFILE.read_text(encoding="utf-8"))
    ]
    errors += passwords_in(DISK_CONFIG)
    for error in errors:
        print(f"FALLO ISO pública: {error}")
    if not errors:
        print(
            "OK    ISO pública: sin usuarios, claves SSH, sshd ni sudo de pruebas; sin geolocalización;"
        )
        print("      exige la firma al instalar; ningún .toml con contraseñas")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
