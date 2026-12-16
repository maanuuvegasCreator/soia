#!/usr/bin/env bash
# Descarga en el almacén de root la imagen publicada EXIGIENDO nuestra firma (misma regla que
# 20-firma.sh pone en el sistema instalado) y la etiqueta como :latest para bootc-image-builder.
# Si la firma no es válida, falla. Uso: descargar-imagen-firmada.sh <repo> <digest> <usuario>
# (GITHUB_TOKEN en el entorno, para leer GHCR).
set -euo pipefail

REPO="${1:?repo}" DIGEST="${2:?digest}" USUARIO="${3:?usuario}"

echo "${GITHUB_TOKEN:?}" | sudo podman login ghcr.io -u "${USUARIO}" --password-stdin
sudo mkdir -p /etc/containers/registries.d
printf 'docker:\n  %s:\n    use-sigstore-attachments: true\n' "${REPO}" \
    | sudo tee /etc/containers/registries.d/soia.yaml
jq -n --arg repo "${REPO}" --arg key "${PWD}/cosign.pub" '{
  default: [{type: "reject"}],
  transports: {docker: {($repo): [{
    type: "sigstoreSigned", keyPath: $key, signedIdentity: {type: "matchRepository"}
  }]}}
}' >/tmp/policy-soia.json
sudo podman pull --signature-policy /tmp/policy-soia.json "${REPO}@${DIGEST}"
sudo podman tag "${REPO}@${DIGEST}" "${REPO}:latest"
