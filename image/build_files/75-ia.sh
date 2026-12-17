#!/usr/bin/env bash
# IA local: motor llama.cpp compilado en la etapa «llama» del Containerfile (decisión 34)
# y su servicio sin red (soia-ia-llama.service, principio 2); y el agente (core/) con su
# catálogo cerrado de herramientas (tools/), como servicio de usuario sin red.
# El modelo no va en la imagen: lo instala el descargador de modelos (decisión 35).
set -euxo pipefail

# Bibliotecas de ejecución: cargador de Vulkan (aceleración con GPU) y OpenMP (CPU).
rpm -q vulkan-loader libgomp || dnf5 install -y vulkan-loader libgomp

install -d /usr/lib/soia
cp -a /ctx/llama /usr/lib/soia/llama
chmod 0755 /usr/lib/soia/llama/bin/llama-server

# Todas las bibliotecas que necesita están en la imagen (también los backends dinámicos).
if ldd /usr/lib/soia/llama/bin/llama-server /usr/lib/soia/llama/lib/*.so | grep "not found"; then
    echo "ERROR: a llama.cpp le faltan bibliotecas en la imagen." >&2
    exit 1
fi
/usr/lib/soia/llama/bin/llama-server --version

# Dónde vive el modelo elegido (lo rellena el descargador; vacío hasta entonces).
install -d -m 0755 /usr/lib/tmpfiles.d
printf 'd /var/lib/soia/modelos 0755 root root -\n' > /usr/lib/tmpfiles.d/soia-ia.conf

systemctl enable soia-ia-llama.service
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
