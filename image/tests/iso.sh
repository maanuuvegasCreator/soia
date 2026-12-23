#!/usr/bin/env bash
# Prueba de la ISO: arranca el instalador público en una VM sin internet, deja que instale solo
# con un kickstart y comprueba que el sistema instalado arranca bien y queda como debe.
#
# Uso: sudo bash image/tests/iso.sh <archivo.iso> <versión esperada> [carpeta de resultados]
#   Variables: SOIA_IMAGE_REPO (ghcr.io/<propietario>/soia) y SOIA_MEMORIA (la de la VM; 4G).
#
# La ISO es la que se publica, sin tocarla: Anaconda busca solo un disco con la etiqueta OEMDRV
# y usa el ks.cfg que lleve. Es el kickstart de la ISO más lo que elegiría la persona (disco y
# cuenta) y la clave SSH de esta prueba.
set -euo pipefail

ISO="$(realpath "${1:?Uso: iso.sh <archivo.iso> <versión> [carpeta de resultados]}")"
VERSION="${2:?Uso: iso.sh <archivo.iso> <versión> [carpeta de resultados]}"
OUT="$(realpath -m "${3:-output/iso-prueba}")"
REPO="${SOIA_IMAGE_REPO:?Falta SOIA_IMAGE_REPO}"
HERE="$(realpath "$(dirname "$0")")"
export SOIA_MEMORIA="${SOIA_MEMORIA:-4G}" # lo mínimo que anunciamos
mkdir -p "${OUT}"
# shellcheck source-path=SCRIPTDIR source=vm.sh
source "${HERE}/vm.sh"

FAILED="SOIA: el instalador ha fallado"
step "Preparar las respuestas del instalador"
mkdir "${WORK}/oemdrv"
{
    sed "s|@SOIA_IMAGE_REPO@|${REPO}|g" "${HERE}/../installer/interactive-defaults.ks"
    cat <<KS
ignoredisk --only-use=vda
zerombr
clearpart --all --initlabel
autopart --type=btrfs
bootloader --append="console=tty0 console=ttyS0 systemd.wants=sshd.service"
rootpw --lock
user --name=prueba --groups=wheel --lock
poweroff
%pre
# Si falla, Anaconda se queda esperando a que alguien lea el error: se copia a la consola y se
# apaga, con tiempo para la captura de pantalla.
setsid bash -c 'until grep -qs "installation failed" /tmp/anaconda.log /tmp/program.log; do sleep 5; done
sleep 20
{ echo; echo "${FAILED}"; tail -n 40 /tmp/anaconda.log /tmp/program.log; } >/dev/ttyS0
systemctl poweroff --force' </dev/null >/dev/null 2>&1 &
%end
%pre-install
{ echo; free -m; df -h /var/tmp /mnt/sysimage; } >/dev/ttyS0
%end
%post
echo 'f~ /root/.ssh/authorized_keys 600 root root - $(base64 -w0 "${WORK}/clave.pub")' >/etc/tmpfiles.d/soia-prueba.conf
restorecon -v /etc/tmpfiles.d/soia-prueba.conf
%end
KS
} >"${WORK}/oemdrv/ks.cfg"
truncate -s 16M "${WORK}/oemdrv.raw"
mkfs.ext4 -q -L OEMDRV -d "${WORK}/oemdrv" "${WORK}/oemdrv.raw"

step "Instalar desde la ISO"
start_vm -no-reboot -drive "file=${ISO},media=cdrom,readonly=on" \
    -drive "file=${WORK}/oemdrv.raw,if=virtio,format=raw,readonly=on"
for ((i = 0; i < 100; i++)); do
    sleep 15
    kill -0 "${QEMU_PID}" 2>/dev/null || break
    photo instalador
done
if kill -0 "${QEMU_PID}" 2>/dev/null; then
    echo "FALLO el instalador no ha terminado en 25 minutos (ver instalador.png)"
    exit 1
fi
QEMU_PID=""
if grep -qaF "${FAILED}" "${OUT}/consola.log"; then
    tail -n 120 "${OUT}/consola.log"
    echo "FALLO la ISO no se ha podido instalar (ver instalador.png)"
    exit 1
fi

step "Encender el sistema instalado"
start_vm
wait_vm
step "Comprobar"
check_system "${VERSION}"
# shellcheck disable=SC2016  # se evalúa en la VM
{
    check "Sigue nuestra imagen y exige su firma" "bootc status --format=json | jq -e '.spec.image | .image == \"${REPO}:latest\" and .transport == \"registry\" and .signature == \"containerPolicy\"'"
    check "La cuenta de la persona existe y tiene su carpeta" 'id -nG prueba | grep -qw wheel && [ -d /var/home/prueba ]'
    check "Idioma, teclado y hora de España" 'grep -q "^LANG=.*es_ES" /etc/locale.conf && grep -q "^KEYMAP=.*es" /etc/vconsole.conf && [ "$(readlink -f /etc/localtime)" = /usr/share/zoneinfo/Europe/Madrid ]'
}
finish "la ISO"
