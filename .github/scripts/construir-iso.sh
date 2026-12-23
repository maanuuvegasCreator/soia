#!/usr/bin/env bash
# Construye la ISO pública con image-builder (decisión 27).
#
# Uso: construir-iso.sh <archivo.iso>
#   Variables: SOIA_IMAGE_REPO (ghcr.io/<propietario>/soia) e IB_IMAGE (image-builder).
#   La imagen que se instala tiene que estar ya, verificada, en el almacén de podman de root.
set -euo pipefail

ISO="${1:?Uso: construir-iso.sh <archivo.iso>}"
: "${SOIA_IMAGE_REPO:?}" "${IB_IMAGE:?}"
WORK="$(mktemp -d -p "${PWD}" .iso.XXXXXX)"
trap 'sudo rm -rf "${WORK:?}"' EXIT

# Para meterla en la ISO hay que copiarla de almacén, y skopeo se niega a recomprimir capas de
# una imagen con firmas adjuntas ("Would invalidate signatures"). Se guarda una copia sin las
# firmas adjuntas; el sistema instalado vuelve a exigir nuestra firma al actualizar.
sudo skopeo copy --remove-signatures "containers-storage:${SOIA_IMAGE_REPO}:latest" "dir:${WORK}/imagen"
sudo podman rmi -f "${SOIA_IMAGE_REPO}:latest"
sudo skopeo copy "dir:${WORK}/imagen" "containers-storage:${SOIA_IMAGE_REPO}:latest"
sudo rm -rf "${WORK}/imagen"

sudo podman build --pull=newer --build-arg SOIA_IMAGE_REPO="${SOIA_IMAGE_REPO}" \
    -t localhost/soia-instalador:latest image/installer

mkdir "${WORK}/salida"
sudo podman run --rm --privileged --pull=newer \
    --security-opt label=type:unconfined_t \
    -v /var/lib/containers/storage:/var/lib/containers/storage \
    -v "${WORK}/salida:/output" \
    "${IB_IMAGE}" \
    build --output-dir /output \
    --bootc-ref localhost/soia-instalador:latest \
    --bootc-installer-payload-ref "${SOIA_IMAGE_REPO}:latest" \
    --bootc-default-fs btrfs \
    generic-iso
sudo chown -R "$(id -u):$(id -g)" "${WORK}/salida"
mkdir -p "$(dirname "${ISO}")"
mv "$(find "${WORK}/salida" -type f -name '*.iso' | head -1)" "${ISO}"
ls -l "${ISO}"
