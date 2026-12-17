#!/usr/bin/env bash
# Optimización según el hardware (fase 5, ver docs/hardware.md):
# - zram con zstd y ajustes de memoria para intercambio comprimido (f5-zram);
# - perfil del equipo (ligero, equilibrado, potente) decidido en cada arranque (f5-perfiles).
# Los archivos están en system_files/; aquí se comprueban y se habilita el servicio.
set -euxo pipefail

# zram: lo crea zram-generator (viene en la base); nuestro ajuste es un archivo de .conf.d.
rpm -q zram-generator
test -s /usr/lib/systemd/zram-generator.conf.d/50-soia.conf
test -s /usr/lib/sysctl.d/60-soia-zram.conf

# Perfil: el programa es parte de soia_core (75-ia.sh lo copia a /usr/share/soia/core).
PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core perfil >/dev/null
install -d -m 0755 /etc/soia
systemctl enable soia-perfil.service
