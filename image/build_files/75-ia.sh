#!/usr/bin/env bash
# IA local (fase 2): motor llama.cpp compilado en la etapa «llama» del Containerfile
# (decisión 34) y su servicio sin red (soia-ia-llama.service, principio 2).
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
