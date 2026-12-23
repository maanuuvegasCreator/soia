#!/usr/bin/env bash
# Prueba de arranque: instala la imagen en un disco virtual, la enciende con QEMU y comprueba
# que llega a la pantalla de inicio de sesión sin ningún servicio fallido. La prueba de humo
# (smoke.sh) mira la imagen como contenedor; esta, como sistema encendido.
#
# Uso: sudo bash image/tests/arranque.sh <imagen> [carpeta de resultados]
#   La imagen tiene que estar en el almacén de podman de root. Necesita podman, QEMU, OVMF,
#   ssh y python3. Arranca sin salida a internet, para que el resultado no dependa de nadie de
#   fuera ni se descargue el modelo; con SOIA_RED=si, con ella.
#
# Se entra por SSH con una clave que se crea aquí, vale solo para este disco y se borra al
# terminar. La imagen es la misma que se publica: sshd se enciende con un argumento del kernel.
set -euo pipefail

IMAGE="${1:?Uso: arranque.sh <imagen> [carpeta de resultados]}"
OUT="$(realpath -m "${2:-output/arranque}")"
PORT="${SOIA_PUERTO:-2222}"
[[ ${EUID} -eq 0 ]] || { echo "Hace falta root (sudo)." >&2; exit 2; }

mkdir -p "${OUT}"
WORK="$(mktemp -d /var/tmp/soia-arranque.XXXXXX)"
QEMU_PID=""
cleanup() {
    [[ -z "${QEMU_PID}" ]] || kill "${QEMU_PID}" 2>/dev/null || true
    rm -rf "${WORK:?}"
}
trap cleanup EXIT

step() { echo "== $(date +%T) $*"; }

step "Instalar la imagen en un disco virtual"
ssh-keygen -q -t ed25519 -N "" -C soia-arranque -f "${WORK}/clave"
truncate -s 30G "${WORK}/disco.raw"
podman run --rm --privileged --pid=host --security-opt label=type:unconfined_t \
    -v /dev:/dev -v /var/lib/containers:/var/lib/containers -v "${WORK}:/trabajo" \
    "${IMAGE}" \
    bootc install to-disk --via-loopback --generic-image --filesystem btrfs \
    --root-ssh-authorized-keys /trabajo/clave.pub \
    --karg console=tty0 --karg console=ttyS0 --karg systemd.wants=sshd.service \
    /trabajo/disco.raw >"${OUT}/instalar.log" 2>&1 ||
    { tail -40 "${OUT}/instalar.log"; echo "FALLO la imagen no se puede instalar"; exit 1; }

step "Encender ($(sed -n 's/^model name.*: //p' /proc/cpuinfo | head -1))"
accel=(-accel tcg -cpu max)
[[ ! -w /dev/kvm ]] || accel=(-accel kvm -cpu host)
nic="user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:${PORT}-:22"
[[ "${SOIA_RED:-no}" == si ]] || nic+=",restrict=on"
# Ubuntu trae los nombres con _4M; Fedora, también sin él.
fw=/usr/share/OVMF/OVMF
[[ -e "${fw}_CODE_4M.fd" ]] && fw_size=_4M || fw_size=""
cp "${fw}_VARS${fw_size}.fd" "${WORK}/vars.fd"
qemu-system-x86_64 -machine q35 "${accel[@]}" -smp "$(nproc)" -m 6G \
    -drive "if=pflash,format=raw,readonly=on,file=${fw}_CODE${fw_size}.fd" \
    -drive "if=pflash,format=raw,file=${WORK}/vars.fd" \
    -drive "file=${WORK}/disco.raw,if=virtio,format=raw,cache=unsafe" \
    -nic "${nic}" -device virtio-vga -display none \
    -serial "file:${OUT}/consola.log" -qmp "unix:${WORK}/qmp,server=on,wait=off" &
QEMU_PID=$!

vm() {
    ssh -i "${WORK}/clave" -p "${PORT}" -o IdentitiesOnly=yes -o BatchMode=yes \
        -o ConnectTimeout=5 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
        -o LogLevel=ERROR root@127.0.0.1 "$@"
}
photo() {
    python3 - "${WORK}/qmp" "${OUT}/pantalla.png" <<'PY' || echo "(sin captura de pantalla)"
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

ready=no
for _ in $(seq 1 60); do
    kill -0 "${QEMU_PID}" 2>/dev/null || break
    if vm true 2>/dev/null; then ready=si; break; fi
    sleep 3
done
if [[ "${ready}" != si ]]; then
    photo
    tail -60 "${OUT}/consola.log" || true
    echo "FALLO el sistema no ha arrancado en 3 minutos"
    exit 1
fi

step "Comprobar"
# shellcheck disable=SC2016  # las comillas simples son intencionadas: se evalúa en la VM
{
    fail=0
    check() {
        if vm "$2" >/dev/null 2>&1; then echo "OK    $1"; else echo "FALLO $1"; fail=1; fi
    }
    state="$(vm 'timeout 150 systemctl is-system-running --wait' || true)"
    expected="$(podman run --rm --entrypoint /usr/bin/bash "${IMAGE}" -c '. /usr/lib/os-release; echo "${IMAGE_VERSION}"')"
    check "Arranca la versión construida (${expected})" ". /usr/lib/os-release && [ \"\${IMAGE_VERSION}\" = '${expected}' ]"
    check "Pantalla de inicio de sesión" 'for _ in $(seq 1 30); do loginctl list-sessions --no-legend | grep -q greeter && exit 0; sleep 1; done; exit 1'
    check "Sistema en marcha del todo (${state})" '[ "$(systemctl is-system-running)" = running ]'
    check "Ningún servicio fallido" '[ -z "$(systemctl --failed --no-legend)" ]'
    # Recién instalado aún no hay modelo: lo que tiene que estar en marcha es lo que lo trae.
    check "La IA está encendida y descargará su modelo" 'for u in soia-ia.target soia-modelos.timer soia-perfil.service soia-instalador.socket; do systemctl is-active "$u" || exit 1; done'
    check "Sistema de solo lectura" '! touch /usr/prueba'
    sleep 5
    photo

    vm 'systemd-analyze; systemctl --failed --no-legend --plain; systemctl list-jobs --no-legend; loginctl list-sessions --no-legend; bootc status --format=json' >"${OUT}/estado.txt" 2>&1 || true
    vm 'journalctl -b -p warning --no-pager' >"${OUT}/avisos.log" 2>&1 || true
    if [[ ${fail} -ne 0 ]]; then
        head -30 "${OUT}/estado.txt"
        vm 'for u in $(systemctl --failed --no-legend --plain | cut -d" " -f1); do journalctl -b -u "$u" --no-pager | tail -15; done' || true
        echo "La imagen NO supera la prueba de arranque."
        exit 1
    fi
}
step "La imagen arranca bien"
