#!/usr/bin/env bash
# Prueba de arranque: instala la imagen en un disco virtual, la enciende con QEMU y comprueba
# que llega a la pantalla de inicio de sesión sin ningún servicio fallido. La prueba de humo
# (smoke.sh) mira la imagen como contenedor; esta, como sistema encendido.
#
# Uso: sudo bash image/tests/arranque.sh <imagen> [carpeta de resultados]
#   La imagen tiene que estar en el almacén de podman de root.
set -euo pipefail

IMAGE="${1:?Uso: arranque.sh <imagen> [carpeta de resultados]}"
OUT="$(realpath -m "${2:-output/arranque}")"
mkdir -p "${OUT}"
# shellcheck source-path=SCRIPTDIR source=vm.sh
source "$(dirname "$0")/vm.sh"

step "Instalar la imagen en un disco virtual"
install_image "${IMAGE}"
step "Encender ($(sed -n 's/^model name.*: //p' /proc/cpuinfo | head -1))"
# shellcheck disable=SC2119  # sin opciones extra
start_vm
wait_vm
step "Comprobar"
check_system "$(image_version "${IMAGE}")"
check_open
# La VM tiene cable, pero nadie le da salida a internet: tiene que decir justo eso.
# shellcheck disable=SC2016  # las comillas simples son intencionadas: es para jq
check_tool "El asistente sabe que el cable está bien y no hay internet" network_status '.conexion == "cable" and (.estado == "router" or .estado == "dns") and .texto'
check_centre
finish arranque
