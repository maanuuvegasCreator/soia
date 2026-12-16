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

# 2. Política de firmas (docs/firma.md, decisión 23).
#    - default: reject.
#    - Registros remotos ("docker"): SOLO
#        · nuestra imagen, firmada con nuestra clave;
#        · quay.io/toolbx-images (imágenes de toolbox de otras distribuciones), con la firma
#          que ya exige la base;
#        · registry.fedoraproject.org/fedora-toolbox, imagen por defecto de toolbox y
#          distrobox en Fedora. Fedora NO publica firmas sigstore de esa imagen (comprobado
#          con `cosign tree` el 17/12/2026), así que no se puede exigir firma: se acepta
#          solo ese repositorio concreto.
#        · todo lo demás: reject (en particular, se ELIMINA la regla "" →
#          insecureAcceptAnything que trae la base de ublue y que anulaba default: reject).
#    - Los transportes locales (containers-storage, oci, dir…) no se tocan: son archivos
#      que ya están en el equipo y solo root puede usarlos con bootc.
#    Un desarrollador puede habilitar otros registros SOLO para su usuario con
#    ~/.config/containers/policy.json, que bootc (root) nunca lee.
if [[ "$(jq -r '.default[0].type' "${POLICY}")" != "reject" ]]; then
    echo "ERROR: ${POLICY} de la base no tiene default=reject. Revisar antes de continuar." >&2
    exit 1
fi
if [[ "$(jq -r '.transports.docker["quay.io/toolbx-images"][0].type' "${POLICY}")" != "sigstoreSigned" ]]; then
    echo "ERROR: la base ya no exige firma a quay.io/toolbx-images. Revisar." >&2
    exit 1
fi
jq --arg repo "${SOIA_IMAGE_REPO}" --arg key "${KEY}" '
    .default = [{"type": "reject"}]
    | .transports.docker = {
        ($repo): [{
            "type": "sigstoreSigned",
            "keyPath": $key,
            "signedIdentity": {"type": "matchRepository"}
        }],
        "quay.io/toolbx-images": .transports.docker["quay.io/toolbx-images"],
        "registry.fedoraproject.org/fedora-toolbox": [{"type": "insecureAcceptAnything"}],
        "": [{"type": "reject"}]
    }' "${POLICY}" >/tmp/policy.json
mv /tmp/policy.json "${POLICY}"
chmod 0644 "${POLICY}"
# Comprobación: ninguna regla de registros remotos acepta sin firma salvo la de toolbox.
permisivas="$(jq -r '.transports.docker | to_entries[] | select(any(.value[]; .type == "insecureAcceptAnything")) | .key' "${POLICY}")"
if [[ "${permisivas}" != "registry.fedoraproject.org/fedora-toolbox" ]]; then
    echo "ERROR: reglas permisivas inesperadas en policy.json: ${permisivas}" >&2
    exit 1
fi
jq '.default, .transports.docker' "${POLICY}"

# 3. Descargar las firmas sigstore junto con la imagen.
cat >/etc/containers/registries.d/soia.yaml <<EOF
# S.O.I.A.: leer las firmas sigstore de nuestras imágenes (docs/firma.md).
docker:
  ${SOIA_IMAGE_REPO}:
    use-sigstore-attachments: true
EOF

# 4. /usr/lib/bootc/install/20-soia.toml (enforce-container-sigpolicy) viene en system_files.
test -f /usr/lib/bootc/install/20-soia.toml

