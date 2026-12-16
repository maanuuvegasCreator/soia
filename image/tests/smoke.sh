#!/usr/bin/env bash
# Prueba de humo de la imagen: la ejecuta como contenedor (no arranca el sistema) y
# comprueba lo que añade S.O.I.A. Lo que solo se puede ver arrancando (servicios en marcha,
# instalador, escritorio) está en docs/pruebas-virtualbox.md.
# Uso: bash image/tests/smoke.sh localhost/soia:latest
set -euo pipefail

IMAGE="${1:?Uso: smoke.sh <imagen>}"

run() { podman run --rm --entrypoint /usr/bin/bash "${IMAGE}" -c "$1"; }

fail=0
check() {
    local desc="$1" cmd="$2"
    if run "set -euo pipefail; ${cmd}" >/dev/null 2>&1; then
        echo "OK    ${desc}"
    else
        echo "FALLO ${desc}"
        fail=1
    fi
}

# shellcheck disable=SC2016  # las comillas simples son intencionadas: se evalúa dentro del contenedor
{
    echo "== Identidad"
    check "NAME=SOIA" '. /usr/lib/os-release && [ "$NAME" = "SOIA" ]'
    check "PRETTY_NAME empieza por SOIA" '. /usr/lib/os-release && [[ "$PRETTY_NAME" == SOIA* ]]'
    check "IMAGE_ID=soia e IMAGE_VERSION fijado" '. /usr/lib/os-release && [ "$IMAGE_ID" = "soia" ] && [ -n "$IMAGE_VERSION" ]'
    check "VERSION incluye la versión de SOIA" '. /usr/lib/os-release && [[ "$VERSION" == "$(cat /usr/share/soia/version | cut -d. -f1-3)"* ]]'
    check "ID/ID_LIKE siguen siendo Fedora" '. /usr/lib/os-release && [[ "$ID" == fedora* || "$ID_LIKE" == *fedora* ]]'
    check "VERSION_ID numérico (dnf)" '. /usr/lib/os-release && [[ "$VERSION_ID" =~ ^[0-9]+$ ]]'
    check "/etc/os-release coincide" 'cmp -s /etc/os-release /usr/lib/os-release'

    echo "== Firma"
    check "Clave pública instalada" 'grep -q "BEGIN PUBLIC KEY" /etc/pki/containers/soia.pub'
    check "policy.json: default=reject" '[ "$(jq -r ".default[0].type" /etc/containers/policy.json)" = reject ]'
    check "policy.json: sigstoreSigned para nuestra imagen" '
        repo=$(cat /usr/share/soia/image-repo)
        jq -e --arg r "$repo" ".transports.docker[\$r][0] | .type == \"sigstoreSigned\" and .keyPath == \"/etc/pki/containers/soia.pub\" and .signedIdentity.type == \"matchRepository\"" /etc/containers/policy.json'
    check "policy.json: ublue sigue intacto" 'jq -e ".transports.docker[\"ghcr.io/ublue-os\"]" /etc/containers/policy.json'
    check "registries.d: adjuntos sigstore" 'grep -qF "$(cat /usr/share/soia/image-repo):" /etc/containers/registries.d/soia.yaml && grep -q "use-sigstore-attachments: true" /etc/containers/registries.d/soia.yaml'
    check "bootc install: enforce-container-sigpolicy" 'grep -qx "enforce-container-sigpolicy = true" /usr/lib/bootc/install/20-soia.toml'

    echo "== Privacidad"
    check "rpm-ostree-countme.timer enmascarado" '[ "$(readlink /etc/systemd/system/rpm-ostree-countme.timer)" = /dev/null ]'
    check "Ningún repo con countme=1" '! grep -rs "^countme=1" /usr/share/dnf5/repos.d /etc/yum.repos.d'
    check "soia-privacy-check ejecutable" 'test -x /usr/bin/soia-privacy-check && bash -n /usr/bin/soia-privacy-check'
    check "soia-privacy-check no falla al ejecutarse" 'rc=0; /usr/bin/soia-privacy-check --sin-color >/dev/null || rc=$?; [ "$rc" -le 1 ]'
    check "conexiones.md y .list instalados" 'test -s /usr/share/doc/soia/conexiones.md && test -s /usr/share/soia/conexiones.list'

    echo "== Idioma y teclado"
    check "LANG=es_ES.UTF-8" 'grep -qx "LANG=es_ES.UTF-8" /etc/locale.conf'
    check "Locale es_ES disponible" 'grep -qix "es_ES.utf8" <<<"$(locale -a)"'
    check "Consola: KEYMAP=es" 'grep -qx "KEYMAP=es" /etc/vconsole.conf'
    check "X11/Wayland: XkbLayout es" 'grep -q "XkbLayout\" \"es\"" /etc/X11/xorg.conf.d/00-keyboard.conf'
    check "langpacks-es instalado" 'rpm -q langpacks-es'
    check "Sin LayoutList en /etc/xdg/kxkbrc" '! grep -qs LayoutList /etc/xdg/kxkbrc'

    echo "== Escritorio"
    check "kdeglobals: doble clic y Breeze" 'grep -qx "SingleClick=false" /etc/xdg/kdeglobals && grep -qx "LookAndFeelPackage=org.kde.breeze.desktop" /etc/xdg/kdeglobals'
    check "Look-and-feel Breeze presente" 'test -d /usr/share/plasma/look-and-feel/org.kde.breeze.desktop'
    check "Fondo SOIA (paquete Plasma)" 'test -s /usr/share/wallpapers/SOIA/metadata.json && ls /usr/share/wallpapers/SOIA/contents/images/*.png'
    check "Script de Plasma (panel/fondo)" 'test -s /usr/share/plasma/shells/org.kde.plasma.desktop/contents/updates/soia-valores-por-defecto.js'
    check "Plasma presente" 'command -v plasmashell'

    echo "== Aplicaciones"
    check "Timer de primer arranque habilitado" 'test -L /etc/systemd/system/timers.target.wants/soia-flatpak-primer-arranque.timer'
    check "Lista de Flatpak: LibreOffice y VLC" 'grep -qx org.libreoffice.LibreOffice /usr/share/soia/flatpak-primer-arranque.list && grep -qx org.videolan.VLC /usr/share/soia/flatpak-primer-arranque.list'
    check "Script de primer arranque ejecutable" 'test -x /usr/libexec/soia/soia-flatpak-primer-arranque'
    check "Remoto Flathub disponible (archivo)" 'test -s /etc/flatpak/remotes.d/flathub.flatpakrepo'

    echo "== Base"
    check "bootc presente" 'command -v bootc'
}

echo "---"
run 'cat /usr/lib/os-release'

exit "${fail}"
