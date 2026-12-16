#!/usr/bin/env bash
# Aplicaciones básicas. La base no trae LibreOffice ni la aplicación VLC (solo las
# bibliotecas vlc-libs/vlc-plugin-*), así que se instalan como Flatpak de Flathub
# en el primer arranque, una sola vez (ver docs/apps.md).
set -euxo pipefail

chmod 0755 /usr/libexec/soia/soia-flatpak-primer-arranque
systemctl enable soia-flatpak-primer-arranque.timer
