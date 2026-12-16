#!/usr/bin/env bash
# Herramientas de S.O.I.A. para el usuario y las pruebas.
# - soia-informe-hardware: informe técnico del equipo para las pruebas en hardware real
#   (docs/pruebas/hardware-real.md). No envía nada: escribe ~/informe-hardware-soia.txt.
#   Usa smartctl (smartmontools, GPL-2.0, de Fedora) para la salud de los discos.
set -euxo pipefail

chmod 0755 /usr/bin/soia-informe-hardware
rpm -q smartmontools || dnf5 install -y smartmontools
command -v smartctl
