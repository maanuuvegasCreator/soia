#!/usr/bin/env bash
# Funciones comunes de las pruebas que encienden la imagen (arranque.sh, actualizacion.sh e iso.sh).
# No se ejecuta: se carga con `source`. Necesita root, podman, QEMU, OVMF, ssh y python3.
#
# Se entra por SSH con una clave que se crea aquí, vale solo para este disco y se borra al
# terminar. La imagen es la misma que se publica: sshd se enciende con un argumento del kernel.
# La VM arranca sin salida a internet, para que el resultado no dependa de nadie de fuera ni se
# descargue el modelo; con SOIA_RED=si, con ella.
# shellcheck shell=bash

PORT="${SOIA_PUERTO:-2222}"
[[ ${EUID} -eq 0 ]] || { echo "Hace falta root (sudo)." >&2; exit 2; }

QEMU_PID=""
WORK="$(mktemp -d /var/tmp/soia-vm.XXXXXX)"
cleanup() {
    [[ -z "${QEMU_PID}" ]] || kill "${QEMU_PID}" 2>/dev/null || true
    ! mountpoint -q "${WORK}/montado" || umount "${WORK}/montado"
    rm -rf "${WORK:?}"
}
trap cleanup EXIT

step() { echo "== $(date +%T) $*"; }

ssh-keygen -q -t ed25519 -N "" -C soia-pruebas -f "${WORK}/clave"
truncate -s 40G "${WORK}/disco.raw"

# install_image <imagen>: la instala en ${WORK}/disco.raw como lo haría el instalador.
install_image() {
    podman run --rm --privileged --pid=host --security-opt label=type:unconfined_t \
        -v /dev:/dev -v /var/lib/containers:/var/lib/containers -v "${WORK}:/trabajo" \
        "$1" \
        bootc install to-disk --via-loopback --generic-image --filesystem btrfs \
        --root-ssh-authorized-keys /trabajo/clave.pub \
        --karg console=tty0 --karg console=ttyS0 --karg systemd.wants=sshd.service \
        /trabajo/disco.raw >"${OUT}/instalar.log" 2>&1 ||
        { tail -40 "${OUT}/instalar.log"; echo "FALLO la imagen no se puede instalar"; exit 1; }
}

# start_vm [opciones de QEMU…]
start_vm() {
    local accel=(-accel tcg -cpu max) nic fw=/usr/share/OVMF/OVMF fw_size=""
    [[ ! -w /dev/kvm ]] || accel=(-accel kvm -cpu host)
    nic="user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:${PORT}-:22"
    [[ "${SOIA_RED:-no}" == si ]] || nic+=",restrict=on"
    # Ubuntu trae los nombres con _4M; Fedora, también sin él.
    [[ ! -e "${fw}_CODE_4M.fd" ]] || fw_size=_4M
    [[ -e "${WORK}/vars.fd" ]] || cp "${fw}_VARS${fw_size}.fd" "${WORK}/vars.fd"
    qemu-system-x86_64 -machine q35 "${accel[@]}" -smp "$(nproc)" -m "${SOIA_MEMORIA:-6G}" \
        -drive "if=pflash,format=raw,readonly=on,file=${fw}_CODE${fw_size}.fd" \
        -drive "if=pflash,format=raw,file=${WORK}/vars.fd" \
        -drive "file=${WORK}/disco.raw,if=virtio,format=raw,cache=unsafe" \
        -nic "${nic}" -device virtio-vga -display none \
        -chardev "file,id=consola,path=${OUT}/consola.log,append=on" -serial chardev:consola \
        -qmp "unix:${WORK}/qmp,server=on,wait=off" \
        "$@" &
    QEMU_PID=$!
}

vm() {
    ssh -n -i "${WORK}/clave" -p "${PORT}" -o IdentitiesOnly=yes -o BatchMode=yes \
        -o ConnectTimeout=5 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
        -o LogLevel=ERROR root@127.0.0.1 "$@"
}

# photo [nombre]: guarda lo que se ve en la pantalla de la VM.
photo() {
    python3 - "${WORK}/qmp" "${OUT}/${1:-pantalla}.png" <<'PY' || echo "(sin captura de pantalla)"
import json, socket, sys
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); f = s.makefile("rw")
f.readline()
for command in (
    {"execute": "qmp_capabilities"},
    {"execute": "screendump", "arguments": {"filename": sys.argv[2], "format": "png"}},
):
    f.write(json.dumps(command) + "\n"); f.flush()
    while "return" not in (reply := json.loads(f.readline())):
        if "error" in reply:
            sys.exit(str(reply["error"]))
PY
}

# wait_vm [arranque anterior]: espera a que responda (y a que sea otro arranque, si se indica).
wait_vm() {
    local boot
    for _ in $(seq 1 60); do
        kill -0 "${QEMU_PID}" 2>/dev/null || break
        boot="$(vm cat /proc/sys/kernel/random/boot_id 2>/dev/null || true)"
        [[ -z "${boot}" || "${boot}" == "${1:-}" ]] || return 0
        sleep 3
    done
    photo
    tail -60 "${OUT}/consola.log" || true
    echo "FALLO el sistema no ha arrancado en 3 minutos"
    exit 1
}

# reboot_vm: reinicia y espera al arranque siguiente.
reboot_vm() {
    local before
    before="$(vm cat /proc/sys/kernel/random/boot_id)"
    vm systemctl reboot || true
    wait_vm "${before}"
}

fail=0
# check <qué> <orden que se ejecuta en la VM>
check() {
    if vm "$2" >/dev/null 2>&1; then echo "OK    $1"; else echo "FALLO $1"; fail=1; fi
}

# check_tool <qué> <herramienta> <condición de jq>: ejecuta en la VM una herramienta de consulta del
# asistente, sin permisos y con el mismo aislamiento que el agente (soia-agente.service), y mira
# lo que contesta.
check_tool() {
    local code='import json, sys; from pathlib import Path; from soia_core.catalog import load_catalog
tool = next(t for t in load_catalog(Path("/usr/share/soia/tools")).tools if t.name == sys.argv[1])
outcome = tool.apply({}, tool.plan({})); print(json.dumps(outcome.result | {"texto": outcome.brief}))'
    local order="systemd-run --quiet --pipe --wait --uid=nobody -p PrivateNetwork=yes" answer
    order+=" -p RestrictAddressFamilies=AF_UNIX -p NoNewPrivileges=yes"
    order+=" -E PYTHONPATH=/usr/share/soia/core /usr/bin/python3 -P -c $(printf %q "${code}") $2"
    answer="$(vm "${order}" 2>&1 || true)"
    if jq -e "$3" >/dev/null 2>&1 <<<"${answer}"; then echo "OK    $1"; else echo "FALLO $1"; fail=1; fi
    echo "      ${answer}"
}

# image_version <imagen>: la versión de S.O.I.A. que lleva dentro.
image_version() {
    podman run --rm --entrypoint /usr/bin/bash "$1" -c '. /usr/lib/os-release; echo "${IMAGE_VERSION}"'
}

# check_system <versión>: lo que tiene que cumplir cualquier sistema recién encendido.
# shellcheck disable=SC2016  # las comillas simples son intencionadas: se evalúa en la VM
check_system() {
    local state
    state="$(vm 'timeout 150 systemctl is-system-running --wait' || true)"
    check "Arranca la versión esperada ($1)" ". /usr/lib/os-release && [ \"\${IMAGE_VERSION}\" = '$1' ]"
    check "Pantalla de inicio de sesión" 'for _ in $(seq 1 30); do loginctl list-sessions --no-legend | grep -q greeter && exit 0; sleep 1; done; exit 1'
    check "Sistema en marcha del todo (${state})" '[ "$(systemctl is-system-running)" = running ]'
    check "Ningún servicio fallido" '[ -z "$(systemctl --failed --no-legend)" ]'
    # Recién instalado aún no hay modelo: lo que tiene que estar en marcha es lo que lo trae.
    check "La IA está encendida y descargará su modelo" 'for u in soia-ia.target soia-modelos.timer soia-perfil.service soia-instalador.socket; do systemctl is-active "$u" || exit 1; done'
    check "Sistema de solo lectura" '! touch /usr/prueba'
    sleep 5
    photo
}

# check_open: el asistente abre un programa de verdad. El agente no tiene red y el programa sí tiene
# que tenerla: lo arranca systemd (soia-abrir@.service), no el agente. Sin pantalla (offscreen).
# shellcheck disable=SC2016  # las comillas simples son intencionadas: se evalúa en la VM
check_open() {
    vm 'useradd --create-home abre && loginctl enable-linger abre &&
        for _ in $(seq 1 20); do systemctl --user -M abre@ is-active soia-agente.service && break; sleep 1; done
        systemctl --user -M abre@ set-environment QT_QPA_PLATFORM=offscreen' >/dev/null || true
    vm 'runuser -u abre -- env XDG_RUNTIME_DIR=/run/user/$(id -u abre) PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core preguntar "abre Dolphin"' || true
    check "El asistente abre un programa" 'for _ in $(seq 1 20); do pgrep -u abre -x dolphin && exit 0; sleep 1; done; exit 1'
    check "El programa que abre no hereda el aislamiento del agente" 'p=$(pgrep -u abre -x dolphin | head -1) && [ "$(readlink "/proc/$p/ns/net")" = "$(readlink /proc/1/ns/net)" ] && ! grep -q soia-agente "/proc/$p/cgroup"'
    vm 'journalctl -b --no-pager _UID=$(id -u abre) | grep -i "soia-abrir\|kstart" | tail -5; loginctl disable-linger abre; loginctl terminate-user abre; sleep 2; userdel --force --remove abre' 2>&1 || true
}

# check_privacy <qué> <condición de jq>: lo que dice la página «Privacidad» del Centro a una persona
# sin permisos (soia-privacy-check --json).
check_privacy() {
    local answer
    # shellcheck disable=SC2016  # se evalúa en la VM
    answer="$(vm 'runuser -u persona -- env XDG_RUNTIME_DIR=/run/user/$(id -u persona) soia-privacy-check --json' 2>&1 || true)"
    if jq -e "$2" >/dev/null 2>&1 <<<"${answer}"; then
        echo "OK    $1"
    else
        echo "FALLO $1"
        fail=1
        echo "${answer}"
    fi
}

# check_centre: la página de privacidad dice la verdad, también cuando no es buena.
# shellcheck disable=SC2016  # las comillas simples son intencionadas: se evalúa en la VM
check_centre() {
    local agent='.ia[] | select(.pieza == "agente")'
    # Una persona con la sesión en marcha (sin contraseña y solo en este disco de pruebas).
    vm 'useradd --create-home persona && loginctl enable-linger persona &&
        for _ in $(seq 1 20); do systemctl --user -M persona@ is-active soia-agente.service && break; sleep 1; done' >/dev/null || true
    check_privacy "Privacidad: ninguna pieza de la IA tiene red (y el agente, en marcha, mirado de verdad)" \
        "([.ia[].aislada] | length == 5 and all(. == true)) and (${agent} | .en_marcha)"
    check_privacy "Privacidad: todo lo que usa la red está en nuestra lista" \
        '(.red | length > 0) and ([.red[].clase] | index("desconocida") == null) and .sin_identificar == 0'
    vm 'systemd-run --quiet --unit=intruso /usr/bin/python3 -c "import socket, time; s = socket.create_server((\"0.0.0.0\", 4444)); time.sleep(300)"; sleep 2' || true
    check_privacy "Privacidad: un servicio que no es nuestro sale como desconocido" \
        '[.red[] | select(.clase == "desconocida") | .unidad] == ["intruso.service"]'
    vm 'd=/etc/systemd/user/soia-agente.service.d; mkdir -p $d && printf "[Service]\nPrivateNetwork=no\n" >$d/prueba.conf &&
        systemctl --user -M persona@ daemon-reload' || true
    check_privacy "Privacidad: si a una pieza se le quita el aislamiento, lo dice" "${agent} | .aislada == false"
    vm 'systemctl stop intruso.service; rm -r /etc/systemd/user/soia-agente.service.d; userdel --force --remove persona' >/dev/null 2>&1 || true
}

# finish <nombre de la prueba>: guarda lo que sirve para entender un fallo y termina.
# shellcheck disable=SC2016
finish() {
    vm 'systemd-analyze; systemctl --failed --no-legend --plain; systemctl list-jobs --no-legend; loginctl list-sessions --no-legend; bootc status --format=json' >"${OUT}/estado.txt" 2>&1 || true
    vm 'journalctl -b -p warning --no-pager' >"${OUT}/avisos.log" 2>&1 || true
    if [[ ${fail} -ne 0 ]]; then
        head -30 "${OUT}/estado.txt"
        vm 'for u in $(systemctl --failed --no-legend --plain | cut -d" " -f1); do journalctl -b -u "$u" --no-pager | tail -15; done' || true
        echo "La imagen NO supera la prueba de $1."
        exit 1
    fi
    step "La imagen supera la prueba de $1"
}
