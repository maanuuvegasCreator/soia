#!/usr/bin/bash
# Sustituye a /usr/bin/bootc en el entorno del instalador (no en el sistema instalado).
#
# Al instalar, cada capa de la imagen pasa entera por un archivo temporal. /var/tmp está en la
# memoria del equipo, así que con 6 GB la instalación se cortaba con «no space left on device»
# (23/12/2026, image/tests/iso.sh). Aquí van al disco donde se instala, dentro de «lost+found»:
# bootc exige que la raíz esté vacía y es la única carpeta que no cuenta.
set -euo pipefail

REAL=/usr/libexec/soia/bootc
target="${*: -1}" # Anaconda: bootc install to-filesystem … /mnt/sysimage
if [[ "${1:-} ${2:-}" != "install to-filesystem" ]] || ! mountpoint -q "${target}"; then
    exec "${REAL}" "$@"
fi

keep="${target}/lost+found"
[[ -d "${keep}" ]] && created=no || created=si
export TMPDIR="${keep}/soia-instalador"
mkdir -p "${TMPDIR}"
rc=0
"${REAL}" "$@" || rc=$?
# bootc deja el disco en solo lectura al acabar; Anaconda aún tiene que escribir en él.
rm -rf "${TMPDIR}" 2>/dev/null || { mount -o remount,rw "${target}" && rm -rf "${TMPDIR}"; } || true
[[ "${created}" == no ]] || rmdir "${keep}" 2>/dev/null || true
exit "${rc}"
