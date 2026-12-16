# Recetas de desarrollo de S.O.I.A. Ejecuta `just` para ver la lista.
# Requisitos: podman, just; para VMs además qemu (o GNOME Boxes) y sudo.

set shell := ["bash", "-euo", "pipefail", "-c"]

image_name := env("IMAGE_NAME", "soia")
image_tag := env("IMAGE_TAG", "latest")
local_image := "localhost/" + image_name + ":" + image_tag
# Mismo digest que en .github/workflows/build.yml (BIB_IMAGE).
bib_image := env("BIB_IMAGE", "quay.io/centos-bootc/bootc-image-builder@sha256:02251daf6d6f8432bed6c46b4bce14ffefc3880bbdd3265cc8f17134a450ad3f")

# Repositorio publicado (ámbito de la política de firmas). Se deduce del remoto `origin`
# de GitHub; para otro valor: SOIA_IMAGE_REPO=ghcr.io/<propietario>/soia just build
image_repo := env("SOIA_IMAGE_REPO", `u="$(git remote get-url origin 2>/dev/null || true)"; o="$(sed -nE 's#.*github\.com[:/]([^/]+)/.*#\1#p' <<<"$u")"; [ -n "$o" ] && echo "ghcr.io/${o,,}/soia" || true`)

[private]
default:
    @just --list

# Construir la imagen del contenedor (necesita cosign.pub: ver docs/firma.md)
build:
    #!/usr/bin/env bash
    set -euo pipefail
    if [[ -z "{{ image_repo }}" ]]; then
        echo "No sé el repositorio de la imagen: define SOIA_IMAGE_REPO=ghcr.io/<propietario>/soia" >&2
        exit 1
    fi
    podman build --pull=newer \
        --build-arg SOIA_IMAGE_REPO="{{ image_repo }}" \
        --label org.opencontainers.image.version="$(tr -d '[:space:]' < VERSION).local" \
        --tag {{ local_image }} --file image/Containerfile .

# Prueba de humo sobre la imagen construida
test:
    bash image/tests/smoke.sh {{ local_image }}

# Comprobaciones que no necesitan construir (lo mismo que el job "lint" de CI)
check:
    shellcheck image/build_files/*.sh image/tests/*.sh image/system_files/usr/bin/soia-privacy-check image/system_files/usr/bin/soia-informe-hardware image/system_files/usr/libexec/soia/* .github/scripts/*.sh
    bash image/tests/check-conexiones.sh
    python3 image/tests/check_iso_publica.py

# Abrir una shell dentro de la imagen (como contenedor, sin arrancar el sistema)
shell:
    podman run --rm -it --entrypoint /usr/bin/bash {{ local_image }}

# Copiar la imagen al almacén de podman de root (lo necesita bootc-image-builder)
[private]
to-root:
    #!/usr/bin/env bash
    set -euo pipefail
    if [[ "${UID}" -ne 0 ]]; then
        sudo podman image scp "${UID}@localhost::{{ local_image }}" "root@localhost::{{ local_image }}"
    fi

# Generar un qcow2 de PRUEBAS en output/qcow2/disk.qcow2 (usuario soia con la clave SSH de pruebas; pide sudo)
build-vm: to-root
    mkdir -p output
    sudo podman run --rm -it --privileged --pull=newer \
        --security-opt label=type:unconfined_t \
        -v "$(pwd)/image/disk_config/vm.toml:/config.toml:ro" \
        -v "$(pwd)/output:/output" \
        -v /var/lib/containers/storage:/var/lib/containers/storage \
        {{ bib_image }} \
        --type qcow2 --rootfs btrfs --use-librepo=True \
        {{ local_image }}
    sudo chown -R "$(id -u):$(id -g)" output

# Generar la ISO pública en output/bootiso/install.iso (pide sudo)
build-iso: to-root
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p output
    sed "s|@SOIA_IMAGE_REPO@|{{ image_repo }}|g" image/disk_config/iso.toml > output/iso.toml
    # Repos del instalador: ver el comentario del paso "Construir ISO" en .github/workflows/build.yml.
    fedora="$(sed -n 's/^ARG BASE_TAG=//p' image/Containerfile)"
    sudo podman run --rm -it --privileged --pull=newer \
        --security-opt label=type:unconfined_t \
        -v "$(pwd)/output/iso.toml:/config.toml:ro" \
        -v "$(pwd)/output:/output" \
        -v /var/lib/containers/storage:/var/lib/containers/storage \
        {{ bib_image }} \
        --type anaconda-iso --rootfs btrfs --use-librepo=True \
        --force-repo "https://dl.fedoraproject.org/pub/fedora/linux/releases/${fedora}/Everything/x86_64/os/" \
        --force-repo "https://dl.fedoraproject.org/pub/fedora/linux/updates/${fedora}/Everything/x86_64/" \
        {{ local_image }}
    sudo chown -R "$(id -u):$(id -g)" output

# Arrancar el qcow2 en QEMU. -snapshot: los cambios se descartan al apagar
run-vm:
    qemu-system-x86_64 -enable-kvm -machine q35 -cpu host -smp 4 -m 6G \
        -drive file=output/qcow2/disk.qcow2,if=virtio,format=qcow2 \
        -snapshot \
        -device virtio-vga -display gtk \
        -nic user,model=virtio-net-pci

# Regenerar el fondo de pantalla (requiere Pillow)
fondo:
    python3 image/art/generar_fondo.py

# Validar progress/roadmap.yml
progress-check:
    cd progress && python3 -m soia_progress check

# Pruebas, lint y tipos del generador de la página de progreso
progress-test:
    cd progress && python3 -m pytest && ruff check . && ruff format --check . && mypy soia_progress tests

# Generar la página de progreso en site/ (sin consultar la API de GitHub)
progress-site:
    cd progress && python3 -m soia_progress build --offline --out ../site

# Ver la página de progreso en http://127.0.0.1:8000 (solo en este equipo)
progress-serve: progress-site
    python3 -m http.server --bind 127.0.0.1 --directory site 8000

# Borrar artefactos locales
clean:
    rm -rf output site
