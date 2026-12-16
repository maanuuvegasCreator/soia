#!/usr/bin/env bash
# Verificación de firmas: el sistema solo acepta imágenes de ${SOIA_IMAGE_REPO}
# firmadas con nuestra clave cosign. Detalles: docs/firma.md.
set -euxo pipefail

POLICY=/etc/containers/policy.json
KEY=/etc/pki/containers/soia.pub

# 1. Clave pública.
if ! grep -q "BEGIN PUBLIC KEY" /ctx/keys/cosign.pub; then
    echo "ERROR: cosign.pub no parece una clave pública cosign. Ver docs/firma.md." >&2
    exit 1
fi
install -D -m 0644 /ctx/keys/cosign.pub "${KEY}"

# 2. Política. ublue ya instala una con "default": reject; AÑADIMOS nuestra entrada
#    sin sustituir el archivo. Si la base cambiara a una política permisiva, fallamos:
#    enforce-container-sigpolicy dejaría de tener sentido.
if [[ "$(jq -r '.default[0].type' "${POLICY}")" != "reject" ]]; then
    echo "ERROR: ${POLICY} de la base no tiene default=reject. Revisar antes de continuar." >&2
    exit 1
fi
jq --arg repo "${SOIA_IMAGE_REPO}" --arg key "${KEY}" \
    '.transports.docker[$repo] = [{
        "type": "sigstoreSigned",
        "keyPath": $key,
        "signedIdentity": {"type": "matchRepository"}
    }]' "${POLICY}" >/tmp/policy.json
mv /tmp/policy.json "${POLICY}"
chmod 0644 "${POLICY}"

# 3. Descargar las firmas sigstore junto con la imagen.
cat >/etc/containers/registries.d/soia.yaml <<EOF
# S.O.I.A.: leer las firmas sigstore de nuestras imágenes (docs/firma.md).
docker:
  ${SOIA_IMAGE_REPO}:
    use-sigstore-attachments: true
EOF

# 4. /usr/lib/bootc/install/20-soia.toml (enforce-container-sigpolicy) viene en system_files.
test -f /usr/lib/bootc/install/20-soia.toml

jq ".transports.docker[\"${SOIA_IMAGE_REPO}\"]" "${POLICY}"
