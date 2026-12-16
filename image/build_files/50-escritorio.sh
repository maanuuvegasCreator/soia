#!/usr/bin/env bash
# Escritorio KDE: valores por defecto para quien viene de Windows.
# Los archivos están en system_files (/etc/xdg y el script de Plasma); aquí solo se comprueba
# que existen las piezas de las que dependen.
#
# Ya son el valor por defecto de Plasma 6 y no se tocan:
#   - panel abajo (ShellCorona::addPanel prueba primero BottomEdge)
#   - lanzador (Kickoff) como primer elemento del panel, a la izquierda
#   - doble clic para abrir archivos (desde Plasma 6.0; lo fijamos igualmente en kdeglobals)
# Cambiamos: tema Breeze claro explícito (en vez del look-and-feel de Fedora), panel
# no flotante y fondo de pantalla de S.O.I.A.
set -euxo pipefail

test -d /usr/share/plasma/look-and-feel/org.kde.breeze.desktop
test -f /usr/share/wallpapers/SOIA/metadata.json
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
