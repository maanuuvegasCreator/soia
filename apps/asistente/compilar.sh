#!/usr/bin/env bash
# Compila el Asistente SOIA (f2-app-chat). Se ejecuta en la etapa «asistente» del
# Containerfile, que parte de la MISMA imagen base que el sistema: así las versiones de
# Qt y KDE Frameworks con las que se compila son exactamente las que tendrá el sistema.
# Deja el resultado en /out/usr y comprueba que la interfaz carga (sin pantalla).
# También lo usa el CI (.github/workflows/asistente.yml).
set -euxo pipefail

SRC="${1:-/src}"

dnf5 install -y --setopt=install_weak_deps=False \
    cmake ninja-build gcc-c++ \
    qt6-qtbase-devel qt6-qtdeclarative-devel \
    kf6-kcoreaddons-devel kf6-ki18n-devel kf6-kdbusaddons-devel kf6-kwindowsystem-devel

cmake -S "${SRC}" -B /tmp/asistente -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/usr
cmake --build /tmp/asistente
ctest --test-dir /tmp/asistente --output-on-failure
DESTDIR=/out cmake --install /tmp/asistente

# La interfaz QML tiene que cargar con los módulos del sistema (Kirigami, estilo de KDE), y todas
# sus páginas, con datos, poder usarse con el teclado y con un lector de pantalla. El sistema de
# mentira se queda en esta etapa: a la imagen solo va /out/usr.
install -m 755 "${SRC}"/tests/sistema-falso/soia-* /usr/bin/
python3 "${SRC}/tests/sistema-falso/agente.py" /tmp/agente.sock &
timeout 10 bash -c 'until [[ -S /tmp/agente.sock ]]; do sleep 0.1; done'
QT_QPA_PLATFORM=offscreen SOIA_AGENTE_SOCKET=/tmp/agente.sock /out/usr/bin/soia-asistente --comprobar
kill %1
