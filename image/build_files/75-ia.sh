#!/usr/bin/env bash
# IA local: motor llama.cpp compilado en la etapa «llama» del Containerfile (decisión 34)
# y su servicio sin red (soia-ia-llama.service, principio 2); y el agente (core/) con su
# catálogo cerrado de herramientas (tools/), como servicio de usuario sin red.
# El modelo no va en la imagen: lo instala el descargador de modelos (decisión 35).
set -euxo pipefail

# Bibliotecas de ejecución: cargador de Vulkan (aceleración con GPU) y OpenMP (CPU).
rpm -q vulkan-loader libgomp || dnf5 install -y vulkan-loader libgomp

# Bibliotecas y backends en /usr/lib/soia/llama/lib. El ejecutable va en /usr/libexec/soia:
# ahí SELinux lo etiqueta como bin_t y el servicio pasa al dominio de servicios
# (unconfined_service_t). Desde /usr/lib (lib_t) se quedaba en init_t, que no puede mapear
# el modelo de /var/lib («denied { map }», comprobado en VM el 17/12/2026).
install -d /usr/lib/soia /usr/libexec/soia
cp -a /ctx/llama /usr/lib/soia/llama
install -m 0755 /usr/lib/soia/llama/bin/llama-server /usr/libexec/soia/llama-server
rm -rf /usr/lib/soia/llama/bin

# Todas las bibliotecas que necesita están en la imagen (también los backends dinámicos).
if ldd /usr/libexec/soia/llama-server /usr/lib/soia/llama/lib/*.so | grep "not found"; then
    echo "ERROR: a llama.cpp le faltan bibliotecas en la imagen." >&2
    exit 1
fi
/usr/libexec/soia/llama-server --version

# Dónde vive el modelo elegido (lo rellena el descargador; vacío hasta entonces).
install -d -m 0755 /usr/lib/tmpfiles.d
{
    printf 'd /var/lib/soia/modelos 0755 root root -\n'
    # Y la voz (f6-voz-salida): una carpeta por nivel y el enlace «actual» al nivel instalado.
    printf 'd /var/lib/soia/voz 0755 root root -\n'
    # Y la escucha (f6-voz-entrada), igual.
    printf 'd /var/lib/soia/escucha 0755 root root -\n'
    # Y la búsqueda de documentos (f6-busqueda-semantica, decisión 56): un solo modelo.
    printf 'd /var/lib/soia/busqueda 0755 root root -\n'
} > /usr/lib/tmpfiles.d/soia-ia.conf

# Carga bajo demanda (f2-carga-bajo-demanda, decisión 39): con el sistema solo se abre el
# socket; el motor arranca con la primera petición y se para tras 10 minutos sin uso.
# El puente es systemd-socket-proxyd copiado a /usr/libexec/soia por lo mismo que el motor:
# desde su ruta original, con NoNewPrivileges se queda en init_t y SELinux le impide
# conectar con el socket del motor (sin aviso: es un «dontaudit»; comprobado en VM).
install -m 0755 /usr/lib/systemd/systemd-socket-proxyd /usr/libexec/soia/soia-ia-proxyd

chmod 0755 /usr/libexec/soia/soia-modelos /usr/libexec/soia/soia-voz \
    /usr/libexec/soia/soia-busqueda /usr/bin/soia-ia
command -v skopeo jq curl
# El instalador de aplicaciones del asistente (f4-flatpak, decisión 43), la voz (decisión 46) y
# la escucha (decisión 47) también arrancan solo con la primera petición: con el sistema solo
# se abren sus sockets.
systemctl enable soia-ia-llama.socket soia-ia-voz.socket soia-ia-escucha.socket \
    soia-ia-busqueda.socket \
    soia-modelos.timer soia-instalador.socket
# La IA arranca con el sistema (multi-user) y se puede apagar entera con soia-ia.target.
systemctl add-wants multi-user.target soia-ia.target

# --- Agente ---
install -d /usr/share/soia/core
cp -a /ctx/core/soia_core /usr/share/soia/core/soia_core
cp -a /ctx/tools /usr/share/soia/tools
find /usr/share/soia/core /usr/share/soia/tools -name '__pycache__' -prune -exec rm -rf {} +
# El catálogo tiene que cargar con el Python de la imagen; si no, no se construye.
PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core comprobar
systemctl --global enable soia-agente.service

# --- Voz de salida (f6-voz-salida, decisión 46) ---
# El catálogo de voces tiene que cargar y el reproductor (PipeWire) tiene que estar.
chmod 0755 /usr/bin/soia-decir
command -v pw-play
PYTHONPATH=/usr/share/soia/core python3 -P -c 'from soia_core.voice import load_voice_tiers; load_voice_tiers()'
test "$(soia-decir --texto 'La CPU al 87 %')" = 'La ce pe u al ochenta y siete por ciento.'

# --- Voz de entrada (f6-voz-entrada, decisión 47) ---
# El catálogo de la escucha tiene que cargar y la grabadora (PipeWire) tiene que estar.
chmod 0755 /usr/bin/soia-escuchar
command -v pw-record
PYTHONPATH=/usr/share/soia/core python3 -P -c 'from soia_core.listen import load_listen_tiers; load_listen_tiers()'
