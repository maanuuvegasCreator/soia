#!/usr/bin/bash
# Mide un modelo con visión dentro de una VM (o un equipo) con SOIA, como root:
#
#     en-vm.sh NOMBRE CARPETA MODELO MMPROJ [opciones de medir.py…]
#
# Corre sin red y en soia.slice, como el motor de la imagen, y apunta además cómo queda el equipo
# entero. CARPETA lleva las capturas. En r/NOMBRE.txt queda el resultado y en r/NOMBRE.traza, cada
# medio segundo: hora (ms), memoria libre de verdad (MiB), intercambio (MiB) y milisegundos que el
# equipo lleva parado por falta de memoria. Con CALIENTE=1 no se vacía antes la caché del disco.
#
# «Hueco mayor» es lo más que se ha tardado entre dos apuntes. Si pasa de unos 2 segundos sin que
# falte memoria, la VM se ha congelado (VirtualBox lo hace encima de Hyper-V): esos tiempos no valen.
set -euo pipefail
name=$1 images=$2 model=$3 mmproj=$4
shift 4
here=$(dirname "$(realpath "$0")")
mkdir -p "$here/r"

mem() { awk -v k="$1:" '$1 == k { print int($2 / 1024) }' /proc/meminfo; }
# «MemAvailable» cuenta como disponible la parte de los modelos que se lee del disco (RssFile),
# pero el motor la necesita entera para contestar: se resta.
really_free() {
    local pid mapped=0 kib
    for pid in $(pgrep -x llama-server || true); do
        kib=$(awk '$1 == "RssFile:" { print $2 }' "/proc/$pid/status" 2>/dev/null || true)
        mapped=$((mapped + ${kib:-0} / 1024))
    done
    echo $(($(mem MemAvailable) - mapped))
}
swap_used() { echo $(($(mem SwapTotal) - $(mem SwapFree))); }
stalled() { awk -F'total=' '/^full/ { print int($2 / 1000) }' /proc/pressure/memory; }

if [[ -z ${CALIENTE:-} ]]; then
    sync
    echo 3 >/proc/sys/vm/drop_caches # el modelo se lee del disco, como la primera vez
fi
before=$(really_free) swap_before=$(swap_used) full=$(stalled) unit=soia-medir-vision
trap 'systemctl stop "$unit" 2>/dev/null || true' EXIT INT TERM

# Con «cat» porque SELinux no deja a systemd escribir directamente en ese archivo.
systemd-run --quiet --unit="$unit" --wait --pipe --collect --same-dir --slice=soia.slice \
    -p PrivateNetwork=yes \
    python3 "$here/medir.py" modelo "$images" --servidor /usr/libexec/soia/llama-server \
    --modelo "$model" --mmproj "$mmproj" --registro "$here/r/$name.log" "$@" \
    2>&1 | cat >"$here/r/$name.txt" &
job=$!
while kill -0 "$job" 2>/dev/null; do
    free=$(really_free)
    echo "$((${EPOCHREALTIME//[.,]/} / 1000)) $free $(swap_used) $(($(stalled) - full))"
    sleep 0.5
done >"$here/r/$name.traza"
wait "$job" || echo "FALLA: mira r/$name.log" >>"$here/r/$name.txt"
lowest=$(awk 'NR == 1 || $2 < m { m = $2 } END { print m }' "$here/r/$name.traza")
highest=$(awk '$3 > m { m = $3 } END { print m + 0 }' "$here/r/$name.traza")
gap=$(awk 'NR > 1 && $1 - t > g { g = $1 - t } { t = $1 } END { printf "%.1f", g / 1000 }' "$here/r/$name.traza")
echo "EQUIPO libre antes $before MiB, mínimo $lowest MiB · intercambio antes $swap_before MiB," \
    "máximo $highest MiB · parado por memoria $(($(stalled) - full)) ms · hueco mayor $gap s" >>"$here/r/$name.txt"
tail -n 2 "$here/r/$name.txt"
