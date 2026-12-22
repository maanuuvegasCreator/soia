#!/usr/bin/env bash
# Escritorio KDE: valores por defecto para quien viene de Windows.
# Los archivos están en system_files (/etc/xdg y el script de Plasma); aquí solo se comprueba
# que existen las piezas de las que dependen.
#
# Ya son el valor por defecto de Plasma 6 y no se tocan:
#   - panel abajo (ShellCorona::addPanel prueba primero BottomEdge)
#   - lanzador (Kickoff) como primer elemento del panel, a la izquierda
#   - doble clic para abrir archivos (desde Plasma 6.0; lo fijamos igualmente en kdeglobals)
# Cambiamos: tema propio de S.O.I.A. (claro y oscuro; decisión 46), letra Inter, panel no
# flotante y fondo de pantalla de S.O.I.A.
set -euxo pipefail

# Tema de S.O.I.A.: solo estilo (colores, letra, sombras); se apoya en Breeze para todo lo
# demás (estilo de controles, iconos, cursor, decoración de ventanas, pantalla de bloqueo).
test -d /usr/share/plasma/look-and-feel/org.kde.breeze.desktop
for lnf in org.soia.claro.desktop org.soia.oscuro.desktop; do
    test -s "/usr/share/plasma/look-and-feel/$lnf/metadata.json"
    test -s "/usr/share/plasma/look-and-feel/$lnf/contents/defaults"
done
test -s /usr/share/color-schemes/SOIAClaro.colors
test -s /usr/share/color-schemes/SOIAOscuro.colors

# Letra Inter (rsms-inter-fonts, de Fedora, licencia OFL-1.1): la de la interfaz en kdeglobals.
rpm -q rsms-inter-fonts || dnf5 install -y rsms-inter-fonts
test -n "$(fc-list Inter family)"
test -f /usr/share/wallpapers/SOIA/metadata.json
# Fondos lisos que ofrece la herramienta wallpaper (tools/wallpaper) y que habla con Plasma por
# D-Bus con busctl.
for color in Negro GrisOscuro GrisClaro Azul Verde Morado; do
    test -f "/usr/share/wallpapers/SOIA-$color/metadata.json"
done
test -x /usr/bin/busctl
test -f /usr/share/plasma/shells/org.kde.plasma.desktop/contents/updates/soia-valores-por-defecto.js
# Pantalla de inicio de sesión: Fedora 45 KDE usa Plasma Login Manager (no SDDM).
test -f /usr/lib/systemd/system/plasmalogin.service
test -f /usr/lib/plasmalogin/plasmalogin.conf.d/50-soia.conf

# Asistente de primer arranque (plasma-setup): desactivado. Lo lanza plasma-setup.service en
# cada arranque mientras no exista /etc/plasma-setup-done, y repite lo que el instalador ya
# ha preguntado (idioma, teclado, nombre del equipo y zona horaria); la cuenta ya existe.
# Toda instalación de S.O.I.A. pasa por el instalador (que obliga a crear el usuario), así
# que no aporta nada. Para volver a activarlo: `sudo systemctl unmask plasma-setup.service`.
test -f /usr/lib/systemd/system/plasma-setup.service
systemctl mask plasma-setup.service
