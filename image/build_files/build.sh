#!/usr/bin/env bash
# Personalización de la imagen S.O.I.A.
# Se ejecuta DENTRO de la construcción del contenedor (ver image/Containerfile).
# Cada área está en su propio script numerado (image/build_files/NN-*.sh) y se ejecuta en orden.
set -euxo pipefail

if [[ -z "${SOIA_IMAGE_REPO:-}" ]]; then
    echo "ERROR: falta --build-arg SOIA_IMAGE_REPO (p. ej. ghcr.io/<propietario>/soia)." >&2
    echo "       Es el ámbito de la política de firmas. Ver docs/firma.md." >&2
    exit 1
fi
export SOIA_IMAGE_REPO SOIA_REPO_URL="${SOIA_REPO_URL:-}" SOIA_BUILD_ID="${SOIA_BUILD_ID:-}"

# Archivos estáticos (system_files/ se copia tal cual sobre /).
cp -avf /ctx/system_files/. /

for paso in /ctx/[0-9][0-9]-*.sh; do
    echo "::group::${paso##*/}"
    bash "${paso}"
    echo "::endgroup::"
done
