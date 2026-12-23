# Recetas de desarrollo de S.O.I.A. Ejecuta `just` para ver la lista.
# Requisitos: podman, just; para VMs además qemu (o GNOME Boxes) y sudo.

set shell := ["bash", "-euo", "pipefail", "-c"]

image_name := env("IMAGE_NAME", "soia")
image_tag := env("IMAGE_TAG", "latest")
local_image := "localhost/" + image_name + ":" + image_tag
# Mismos digests que en .github/workflows/build.yml (BIB_IMAGE: disco de pruebas;
# IB_IMAGE: ISO pública con osbuild/image-builder).
bib_image := env("BIB_IMAGE", "quay.io/centos-bootc/bootc-image-builder@sha256:02251daf6d6f8432bed6c46b4bce14ffefc3880bbdd3265cc8f17134a450ad3f")
ib_image := env("IB_IMAGE", "ghcr.io/osbuild/image-builder-cli@sha256:e4452a7306bc65de0638982da2f00ca48e95c0359e5bcc6342b6cec9708af14c")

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

# Enciende la imagen en una VM y comprueba que arranca sin fallos (pide sudo; QEMU, OVMF, ~5 min)
test-arranque: to-root
    sudo bash image/tests/arranque.sh {{ local_image }} output/arranque

# Actualiza en una VM desde la versión publicada a la local y vuelve atrás (pide sudo; ~6 min)
test-actualizacion publicada=(image_repo + ":latest"): to-root
    sudo podman pull {{ publicada }}
    sudo bash image/tests/actualizacion.sh {{ publicada }} {{ local_image }} output/actualizacion

# Comprobaciones que no necesitan construir (lo mismo que el job "lint" de CI)
check:
    shellcheck image/build_files/*.sh image/tests/*.sh image/installer/*.sh image/llama/*.sh apps/asistente/*.sh apps/asistente/tests/*.sh image/system_files/usr/bin/soia-privacy-check image/system_files/usr/bin/soia-informe-hardware image/system_files/usr/bin/soia-ia image/system_files/usr/bin/soia-version image/system_files/usr/bin/soia-decir image/system_files/usr/bin/soia-escuchar image/system_files/usr/libexec/soia/* image/system_files/etc/xdg/plasma-workspace/env/*.sh .github/scripts/*.sh
    bash image/tests/check-conexiones.sh
    bash apps/asistente/tests/sin-red.sh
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

# Generar la ISO pública en output/ con osbuild/image-builder (pide sudo). Igual que el CI:
# contenedor instalador (image/installer) + nuestra imagen dentro (decisión 27).
build-iso: to-root
    #!/usr/bin/env bash
    set -euo pipefail
    [[ -n "{{ image_repo }}" ]] || { echo "Falta SOIA_IMAGE_REPO (ghcr.io/<propietario>/soia)"; exit 1; }
    mkdir -p output
    # El kickstart instala la imagen como {{ image_repo }}:latest (de ahí se actualizará).
    sudo podman tag {{ local_image }} "{{ image_repo }}:latest"
    sudo podman build --pull=newer --build-arg SOIA_IMAGE_REPO="{{ image_repo }}" \
        -t localhost/soia-instalador:latest image/installer
    sudo podman run --rm -it --privileged --pull=newer \
        --security-opt label=type:unconfined_t \
        -v /var/lib/containers/storage:/var/lib/containers/storage \
        -v "$(pwd)/output:/output" \
        {{ ib_image }} \
        build --output-dir /output \
        --bootc-ref localhost/soia-instalador:latest \
        --bootc-installer-payload-ref "{{ image_repo }}:latest" \
        --bootc-default-fs btrfs \
        generic-iso
    sudo chown -R "$(id -u):$(id -g)" output
    find output -name '*.iso'

# Instala sola la ISO de `just build-iso` en una VM y enciende lo instalado (pide sudo; ~10 min)
test-iso:
    #!/usr/bin/env bash
    set -euo pipefail
    version="$(podman run --rm --entrypoint /usr/bin/bash {{ local_image }} -c '. /usr/lib/os-release; echo "${IMAGE_VERSION}"')"
    sudo SOIA_IMAGE_REPO="{{ image_repo }}" bash image/tests/iso.sh \
        "$(find output -name '*.iso' -print -quit)" "${version}" output/prueba-iso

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

# Regenerar los esquemas de color SOIAClaro y SOIAOscuro (y sus colores en /etc/xdg/kdeglobals)
colores:
    python3 image/art/generar_colores.py

# Regenerar las imágenes del README (banner, demo, recorrido y galería; requiere Pillow)
readme-imagenes:
    python3 docs/readme/generar.py

# Estado de TODO el equipo (todas las ramas): lo primero que mira una persona o una IA al
# empezar (ver AGENTS.md). Ej.: `just equipo`, `just equipo Jorge`.
equipo persona="":
    git fetch --quiet --prune origin
    cd progress && python3 -m soia_progress equipo {{ if persona != "" { "--persona " + persona } else { "" } }}

# Mensajes pendientes para una persona (o su IA): issues abiertas con la etiqueta
# «para: <persona>» y sus tareas en curso. Necesita `gh` con sesión iniciada. Ej.: `just buzon jorge`.
buzon persona:
    @echo "== Mensajes para {{ persona }} (etiqueta «para: {{ lowercase(persona) }}»)"
    gh issue list --state open --label "para: {{ lowercase(persona) }}"
    @echo "== Tareas de {{ persona }} (etiqueta «persona: {{ lowercase(persona) }}»)"
    gh issue list --state open --label "persona: {{ lowercase(persona) }}"

# Agente y catálogo de herramientas: lint, tipos, pruebas y validación del catálogo de tools/
core-test:
    cd core && ruff check . ../tools && ruff format --check . ../tools && mypy && python3 -m pytest && python3 -m soia_core comprobar
    cd core && for tool in ../tools/*/tool.py; do MYPYPATH=. mypy --strict --platform linux --python-version 3.11 "$tool"; done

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
