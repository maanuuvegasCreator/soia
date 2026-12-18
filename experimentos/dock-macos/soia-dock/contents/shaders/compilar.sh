#!/usr/bin/env bash
# Compila los sombreadores del Dock al formato de Qt 6 (.qsb), que es lo que carga
# ShaderEffect. Hace falta la herramienta qsb de Qt 6 (en Fedora: paquete
# qt6-qtshadertools; en S.O.I.A. ya viene como /usr/lib64/qt6/bin/qsb).
#
# Uso: ./compilar.sh   (desde esta carpeta). El .qsb resultante se sube al repositorio
# junto con su fuente, para que el applet funcione sin compilar nada al instalarlo.
set -euo pipefail

cd "$(dirname "$0")"
QSB=${QSB:-$(command -v qsb-qt6 || command -v qsb || echo /usr/lib64/qt6/bin/qsb)}

for shader in *.frag; do
    "$QSB" --glsl "100 es,120,150" --hlsl 50 --msl 12 -o "$shader.qsb" "$shader"
    echo "compilado: $shader.qsb"
done
