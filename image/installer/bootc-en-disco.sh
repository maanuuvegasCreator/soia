#!/usr/bin/bash
# Sustituye a /usr/bin/bootc en el entorno del instalador (no en el sistema instalado).
#
# Al instalar, cada capa de la imagen pasa entera por un archivo de /var/tmp, que en el
# instalador está en memoria y mide el 20 % de la del equipo: con 6 GB, la instalación se cortaba
# con «no space left on device» (23/12/2026, image/tests/iso.sh). Aquí se monta en su lugar una
# carpeta del disco donde se instala. Va dentro de «lost+found» porque bootc exige que la raíz
# esté vacía y es la única carpeta que no cuenta. (skopeo no hace caso de TMPDIR.)
set -euo pipefail

REAL=/usr/libexec/soia/bootc
[[ "${1:-} ${2:-}" == "install to-filesystem" ]] || exec "${REAL}" "$@"
target=""
for arg in "$@"; do
    [[ "${arg}" != /* ]] || ! mountpoint -q "${arg}" || target="${arg}"
done
[[ -n "${target}" ]] || exec "${REAL}" "$@"

keep="${target}/lost+found"
[[ -d "${keep}" ]] && created=no || created=si
mkdir -p "${keep}/soia-instalador"
mount --bind "${keep}/soia-instalador" /var/tmp
echo "Archivos temporales de la instalación en ${keep}/soia-instalador" >&2
rc=0
"${REAL}" "$@" || rc=$?
umount /var/tmp || true
# bootc deja el disco en solo lectura al acabar.
rm -rf "${keep}/soia-instalador" 2>/dev/null ||
    { mount -o remount,rw "${target}" && rm -rf "${keep}/soia-instalador"; } || true
[[ "${created}" == no ]] || rmdir "${keep}" 2>/dev/null || true
exit "${rc}"
