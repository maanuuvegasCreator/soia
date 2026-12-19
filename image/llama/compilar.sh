#!/usr/bin/env bash
# Compila llama.cpp para S.O.I.A. (decisión 34): versión FIJADA y verificada por SHA256,
# backend Vulkan (AMD, Intel y NVIDIA) y todas las variantes de CPU, elegidas al arrancar
# según el procesador (GGML_BACKEND_DL + GGML_CPU_ALL_VARIANTS): funciona también en PCs
# antiguos sin AVX2. Sin OpenSSL: el servidor no sabe descargar nada (y además va sin red).
#
# Se ejecuta en la etapa «llama» del Containerfile (sobre la imagen base del sistema, sin sus
# personalizaciones) y deja el resultado en /out/usr/lib/soia/llama, que la etapa final copia a la imagen.
# Para cambiar de versión: LLAMA_VERSION y LLAMA_SHA256 en el Containerfile.
set -euxo pipefail

: "${LLAMA_VERSION:?falta LLAMA_VERSION}"
: "${LLAMA_SHA256:?falta LLAMA_SHA256}"
PREFIX=/usr/lib/soia/llama

dnf5 install -y --setopt=install_weak_deps=False \
    cmake ninja-build gcc-c++ libgomp vulkan-headers vulkan-loader-devel glslc

curl -fsSL --retry 3 -o /tmp/llama.tar.gz \
    "https://github.com/ggml-org/llama.cpp/archive/refs/tags/v${LLAMA_VERSION}.tar.gz"
echo "${LLAMA_SHA256}  /tmp/llama.tar.gz" | sha256sum -c -
mkdir -p /tmp/src
tar -xzf /tmp/llama.tar.gz -C /tmp/src --strip-components=1

cmake -S /tmp/src -B /tmp/build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="${PREFIX}" \
    -DCMAKE_INSTALL_LIBDIR=lib \
    -DCMAKE_INSTALL_RPATH="${PREFIX}/lib" \
    -DBUILD_SHARED_LIBS=ON \
    -DGGML_NATIVE=OFF \
    -DGGML_BACKEND_DL=ON \
    -DGGML_CPU_ALL_VARIANTS=ON \
    -DGGML_BACKEND_DIR="${PREFIX}/lib" \
    -DGGML_VULKAN=ON \
    -DLLAMA_OPENSSL=OFF \
    -DLLAMA_BUILD_TESTS=OFF \
    -DLLAMA_BUILD_EXAMPLES=OFF \
    -DLLAMA_BUILD_APP=OFF \
    -DLLAMA_BUILD_UI=OFF \
    -DLLAMA_BUILD_TOOLS=ON \
    -DLLAMA_BUILD_SERVER=ON
cmake --build /tmp/build -j "$(nproc)"
DESTDIR=/out cmake --install /tmp/build

# Solo se queda el servidor y sus bibliotecas (los backends van en lib/).
find "/out${PREFIX}/bin" -mindepth 1 ! -name llama-server -delete
rm -rf "/out${PREFIX}/include" "/out${PREFIX}/lib/cmake" "/out${PREFIX}/lib/pkgconfig"
printf 'llama.cpp v%s\nsha256 %s\n' "${LLAMA_VERSION}" "${LLAMA_SHA256}" > "/out${PREFIX}/VERSION"
ls -lR "/out${PREFIX}"
