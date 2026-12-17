#!/usr/bin/env bash
# El Asistente SOIA no habla con la red (principio 2): solo con el agente, por un socket
# Unix (QLocalSocket). Esta prueba falla si el código usa sockets TCP/UDP, peticiones HTTP
# o algo parecido, en C++ o en QML.
set -euo pipefail

cd "$(dirname "$0")/.."
prohibido='QTcpSocket|QUdpSocket|QSslSocket|QTcpServer|QNetworkAccessManager|QNetworkRequest|QWebSocket|QHostAddress|QDnsLookup|XMLHttpRequest|QtWebEngine|QtWebView|WebEngineView|WebView'
if grep -rnE "${prohibido}" src CMakeLists.txt; then
    echo "ERROR: el asistente no puede usar la red (ver arriba)." >&2
    exit 1
fi
# QtNetwork solo para QLocalSocket.
grep -q 'QLocalSocket' src/agentclient.h
echo "OK: el asistente solo usa un socket Unix local."
