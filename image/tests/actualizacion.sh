#!/usr/bin/env bash
# Prueba de actualización: instala la versión publicada, la actualiza a la imagen nueva, comprueba
# que arranca bien y conserva lo de la persona, y vuelve a la versión anterior con `soia-version`, lo
# mismo que hace el botón del Asistente (decisión 66).
#
# Uso: sudo bash image/tests/actualizacion.sh <imagen publicada> <imagen nueva> [carpeta de resultados]
#   Las dos tienen que estar en el almacén de podman de root.
#
# La imagen nueva aún no está publicada ni firmada, así que la VM la recibe en un segundo disco
# (transporte `oci`). La descarga firmada desde GHCR es lo único que esta prueba no recorre.
set -euo pipefail

OLD="${1:?Uso: actualizacion.sh <publicada> <nueva> [carpeta de resultados]}"
NEW="${2:?Uso: actualizacion.sh <publicada> <nueva> [carpeta de resultados]}"
OUT="$(realpath -m "${3:-output/actualizacion}")"
mkdir -p "${OUT}"
# shellcheck source-path=SCRIPTDIR source=vm.sh
source "$(dirname "$0")/vm.sh"

booted() { vm bootc status --format=json | python3 -c 'import json, sys; print(json.load(sys.stdin)["status"]["booted"]["ostree"]["checksum"])'; }

step "Preparar la imagen nueva en un segundo disco"
truncate -s 30G "${WORK}/nueva.raw"
mkfs.ext4 -q -L soia-nueva "${WORK}/nueva.raw"
mkdir "${WORK}/montado"
mount -o loop "${WORK}/nueva.raw" "${WORK}/montado"
skopeo copy -q --dest-oci-accept-uncompressed-layers "containers-storage:${NEW}" "oci:${WORK}/montado/soia:nueva"
umount "${WORK}/montado"

step "Instalar la versión publicada"
install_image "${OLD}"
step "Encender ($(sed -n 's/^model name.*: //p' /proc/cpuinfo | head -1))"
start_vm -drive "file=${WORK}/nueva.raw,if=virtio,format=raw,readonly=on"
wait_vm
old_boot="$(booted)"
# Lo que una actualización no puede perder: los archivos de la persona y sus ajustes del sistema.
vm 'mkdir -p /var/home/prueba && echo carta >/var/home/prueba/carta.txt && echo ajuste >/etc/soia-prueba.conf'

step "Actualizar"
vm 'mkdir -p /run/nueva && mount -o ro LABEL=soia-nueva /run/nueva && bootc switch --transport oci /run/nueva/soia:nueva' \
    >"${OUT}/actualizar.log" 2>&1 || { tail -40 "${OUT}/actualizar.log"; echo "FALLO no se puede actualizar"; exit 1; }
reboot_vm

step "Comprobar la versión nueva"
new_boot="$(booted)"
if [[ "${new_boot}" != "${old_boot}" ]]; then echo "OK    Ha arrancado otra versión"; else echo "FALLO Sigue en la versión anterior"; fail=1; fi
check_system "$(image_version "${NEW}")"
check "Conserva los archivos de la persona" 'grep -qx carta /var/home/prueba/carta.txt'
check "Conserva los ajustes del sistema" 'grep -qx ajuste /etc/soia-prueba.conf'
check_tool "El asistente sabe qué ha cambiado" system_updates '(.falta_reiniciar | not) and .anterior and .cambios and .texto'
[[ ${fail} -eq 0 ]] || finish actualización

step "Volver a la versión anterior"
check "Cualquier persona puede ver las versiones" 'runuser -u nobody -- soia-version estado | jq -e ".otra != null and (.cambia | not) and .pausa_hasta == 0"'
check "Se elige la versión anterior" 'soia-version volver && soia-version estado | jq -e .cambia'
check "Se puede cancelar" 'soia-version quedarse && soia-version estado | jq -e "(.cambia | not) and .pausa_hasta == 0"'
check_tool "El asistente no se confunde al volver atrás" system_updates '(.falta_reiniciar | not) and (.en_pausa_hasta == null)'
check "Se vuelve a elegir" 'soia-version volver && soia-version estado | jq -e ".cambia and .pausa_hasta > 0"'
check_tool "El asistente sabe que falta reiniciar" system_updates '.falta_reiniciar and .elegida and .en_pausa_hasta'
# Sin la pausa, la actualización automática de esa noche desharía la elección.
# shellcheck disable=SC2016  # se evalúa en la VM
check "La actualización automática se salta" 'systemctl start rpm-ostreed-automatic.service; [ "$(systemctl show -P Result rpm-ostreed-automatic.service)" = exec-condition ] && soia-version estado | jq -e .cambia'
# shellcheck disable=SC2016  # se evalúa en la VM
check "Las aplicaciones se siguen actualizando" 'for _ in $(seq 1 15); do journalctl -b -q -u soia-flatpak-actualizar.service | grep -q . && exit 0; sleep 1; done; exit 1'
reboot_vm
if [[ "$(booted)" == "${old_boot}" ]]; then echo "OK    Ha vuelto a la versión anterior"; else echo "FALLO No ha vuelto a la versión anterior"; fail=1; fi
check "Pantalla de inicio de sesión tras volver" "for _ in \$(seq 1 60); do loginctl list-sessions --no-legend | grep -q greeter && exit 0; sleep 1; done; exit 1"
check "Los archivos de la persona siguen ahí" 'grep -qx carta /var/home/prueba/carta.txt'
finish actualización
