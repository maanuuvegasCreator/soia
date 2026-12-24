set -euxo pipefail
# La buena y una con dos fallos puestos a propósito, que tiene que ver. Comparten la compilación.
r=0; bash /r/apps/asistente/compilar.sh /r/apps/asistente >/r/salida/compilar.log 2>&1 || r=$?
echo "SALIDA $r" | tee -a /r/salida/compilar.log
tar -C /out -czf /r/salida/asistente.tgz usr || true
cp -a /r/apps/asistente /tmp/mal; cd /tmp/mal/src/qml
sed -i '/text: i18n("Olvidar")/d' Memoria.qml
sed -i '0,/focusPolicy: Qt.StrongFocus/s//focusPolicy: Qt.NoFocus/' Ejemplos.qml Centro.qml
diff -r /r/apps/asistente /tmp/mal && exit 1
cd /; pkill -f sistema-falso/agente.py || true; rm -rf /tmp/agente.sock /out
sed -i '/^dnf5 install/,/kwindowsystem-devel$/d; s#/tmp/asistente#/tmp/asistente-mal#' /tmp/mal/compilar.sh
r=0; bash /tmp/mal/compilar.sh /tmp/mal >/r/salida/mal.log 2>&1 || r=$?
echo "SALIDA $r" | tee -a /r/salida/mal.log
