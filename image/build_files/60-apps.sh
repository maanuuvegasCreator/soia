#!/usr/bin/env bash
# Aplicaciones que vienen con el sistema: Firefox, LibreOffice y VLC (Flatpak de Flathub).
# La base no trae navegador, ni LibreOffice, ni la aplicación VLC (ver docs/apps.md).
#
# Mecanismo: preinstalación declarativa de Flatpak (≥ 1.18), /usr/share/flatpak/preinstall.d/.
# Respeta que el usuario desinstale una aplicación y permite añadir otras en versiones futuras.
# La ejecutan soia-flatpak-preinstall.timer (tras cada arranque) y la actualización automática.
set -euxo pipefail

# La versión de Flatpak de la base debe entender `flatpak preinstall`.
flatpak --version
flatpak preinstall --help >/dev/null
test -s /usr/share/flatpak/preinstall.d/soia.preinstall

systemctl enable soia-flatpak-preinstall.timer

# Firefox: políticas de empresa (sin telemetría ni estudios), vía tmpfiles.d.
jq -e '.policies.DisableTelemetry == true and .policies.DisableFirefoxStudies == true' \
    /usr/share/soia/firefox-systemconfig/policies/policies.json
test -f /usr/lib/tmpfiles.d/soia-firefox.conf
