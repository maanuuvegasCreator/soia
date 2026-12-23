#!/usr/bin/env bash
# Prepara la ISO pública para una versión de GitHub, que no admite archivos de 2 GiB o más: la parte
# en trozos .001, .002… y comprueba que, unidos, dan exactamente la misma ISO.
# Uso: partir-iso.sh <carpeta con la ISO y su SHA256SUMS> <carpeta de salida> [tamaño del trozo]
# Deja en la salida los trozos y un SHA256SUMS con la suma de la ISO y la de cada trozo.
set -euo pipefail

ORIGEN="${1:?carpeta de la ISO}" SALIDA="${2:?carpeta de salida}" TROZO="${3:-1900M}"

shopt -s nullglob
isos=("${ORIGEN}"/soia-*-x86_64.iso)
if [ "${#isos[@]}" -ne 1 ]; then
    echo "Tiene que haber una sola ISO en ${ORIGEN} (hay ${#isos[@]})." >&2
    exit 1
fi
nombre="$(basename "${isos[0]}")"

(cd "${ORIGEN}" && sha256sum -c SHA256SUMS)
suma="$(sha256sum < "${isos[0]}" | cut -d' ' -f1)"

mkdir "${SALIDA}"
split --bytes="${TROZO}" --numeric-suffixes=1 --suffix-length=3 "${isos[0]}" "${SALIDA}/${nombre}."

cd "${SALIDA}"
unida="$(cat "${nombre}".[0-9][0-9][0-9] | sha256sum | cut -d' ' -f1)"
if [ "${unida}" != "${suma}" ]; then
    echo "Los trozos unidos no dan la misma ISO (${unida} en vez de ${suma})." >&2
    exit 1
fi
{ echo "${suma}  ${nombre}"; sha256sum "${nombre}".[0-9][0-9][0-9]; } > SHA256SUMS
cat SHA256SUMS
