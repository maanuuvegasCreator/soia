#!/usr/bin/env bash
# Asistente SOIA (f2-app-chat, decisión 36): la app de chat, compilada en la etapa
# «asistente» del Containerfile. Se abre desde el menú, con Meta+I o, en pequeño y
# encima de cualquier ventana, con Meta+Espacio (decisión 76), y habla solo con el
# agente, por su socket Unix: no tiene red ni ejecuta nada.
set -euxo pipefail

cp -a /ctx/asistente/. /usr/
test -x /usr/bin/soia-asistente
if ldd /usr/bin/soia-asistente | grep "not found"; then
    echo "ERROR: al asistente le faltan bibliotecas en la imagen." >&2
    exit 1
fi
# La interfaz tiene que cargar con los módulos QML de la imagen final.
QT_QPA_PLATFORM=offscreen /usr/bin/soia-asistente --comprobar

# Bienvenida del primer inicio de sesión (f9-bienvenida), en lugar de la de KDE.
systemctl --global enable soia-bienvenida.service
