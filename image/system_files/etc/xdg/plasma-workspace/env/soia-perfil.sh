# shellcheck shell=sh
# S.O.I.A.: valores por defecto de KDE según el perfil del equipo (decisión 42).
# soia-perfil.service los deja en /run/soia-perfil/xdg solo en el perfil «ligero». Van
# detrás de ~/.config (lo que elige el usuario siempre gana) y delante de /etc/xdg.
if [ -d /run/soia-perfil/xdg ]; then
    XDG_CONFIG_DIRS="/run/soia-perfil/xdg:${XDG_CONFIG_DIRS:-/etc/xdg}"
    export XDG_CONFIG_DIRS
fi
