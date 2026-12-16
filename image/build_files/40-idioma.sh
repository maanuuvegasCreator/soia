#!/usr/bin/env bash
# Idioma y teclado por defecto: español de España.
#
# Son solo valores por defecto: el instalador (Anaconda) y plasma-setup los reescriben
# a través de systemd-localed con lo que elija el usuario.
# No se usa /etc/xdg/kxkbrc a propósito: fijaría la distribución de teclado de Plasma
# por encima de la elegida en el instalador. KWin (Wayland) toma la del sistema
# (locale1 → XKB_DEFAULT_LAYOUT) cuando kxkbrc no define LayoutList.
set -euxo pipefail

cat >/etc/locale.conf <<'EOF'
LANG=es_ES.UTF-8
EOF

cat >/etc/vconsole.conf <<'EOF'
KEYMAP=es
EOF

mkdir -p /etc/X11/xorg.conf.d
cat >/etc/X11/xorg.conf.d/00-keyboard.conf <<'EOF'
# Escrito por S.O.I.A. (valor por defecto); localectl/Anaconda lo sobrescriben.
Section "InputClass"
        Identifier "system-keyboard"
        MatchIsKeyboard "on"
        Option "XkbLayout" "es"
EndSection
EOF

# glibc-all-langpacks ya viene en la base (es_ES.UTF-8 disponible). langpacks-es añade
# corrección ortográfica (hunspell-es), traducciones y fuentes recomendadas para español.
dnf5 install -y langpacks-es

grep -qi '^es_ES\.utf8$' <<<"$(locale -a)"
