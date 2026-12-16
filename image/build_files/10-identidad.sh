#!/usr/bin/env bash
# Identidad del sistema: nombre y versión de S.O.I.A. en os-release.
#
# NO se tocan ID, ID_LIKE ni VERSION_ID: dnf ($releasever), bootc, flatpak y los repos
# dependen de ellos. Desde el 14/12/2026 la base trae ID="fedora-remix" e ID_LIKE="fedora".
set -euxo pipefail

OS_RELEASE=/usr/lib/os-release

SOIA_VERSION="$(tr -d '[:space:]' </ctx/VERSION)"
# shellcheck disable=SC1090
FEDORA_VERSION="$(. "${OS_RELEASE}" && echo "${VERSION_ID}")"
IMAGE_VERSION="${SOIA_VERSION}${SOIA_BUILD_ID:+.${SOIA_BUILD_ID}}"

# Fija CLAVE="valor" en os-release (la base usa valores entre comillas; se reemplaza
# la línea entera, así que da igual cómo viniera).
set_os_release() {
    local key="$1" value="$2"
    if grep -q "^${key}=" "${OS_RELEASE}"; then
        sed -i "s|^${key}=.*|${key}=\"${value}\"|" "${OS_RELEASE}"
    else
        echo "${key}=\"${value}\"" >>"${OS_RELEASE}"
    fi
}

set_os_release NAME "SOIA"
set_os_release VERSION "${SOIA_VERSION} (Fedora ${FEDORA_VERSION} KDE)"
set_os_release PRETTY_NAME "SOIA ${SOIA_VERSION} (Fedora ${FEDORA_VERSION} KDE)"
set_os_release DEFAULT_HOSTNAME "soia"
# Campos de os-release pensados para sistemas basados en imagen (os-release(5)).
set_os_release IMAGE_ID "soia"
set_os_release IMAGE_VERSION "${IMAGE_VERSION}"

if [[ -n "${SOIA_REPO_URL}" ]]; then
    set_os_release HOME_URL "${SOIA_REPO_URL}"
    set_os_release DOCUMENTATION_URL "${SOIA_REPO_URL}/tree/main/docs"
    set_os_release SUPPORT_URL "${SOIA_REPO_URL}/issues"
    set_os_release BUG_REPORT_URL "${SOIA_REPO_URL}/issues"
fi

# Datos propios para herramientas y pruebas.
mkdir -p /usr/share/soia
echo "${SOIA_IMAGE_REPO}" >/usr/share/soia/image-repo
echo "${IMAGE_VERSION}" >/usr/share/soia/version

cat "${OS_RELEASE}"
