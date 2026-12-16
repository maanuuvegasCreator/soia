#!/usr/bin/env bash
# Comprueba que docs/conexiones.md y image/system_files/usr/share/soia/conexiones.list
# documentan exactamente lo mismo. Se ejecuta en CI (no necesita construir la imagen).
# Uso: bash image/tests/check-conexiones.sh   (desde la raíz del repo)
set -euo pipefail

DOC=docs/conexiones.md
LIST=image/system_files/usr/share/soia/conexiones.list
fallos=0

# 1. Todo nombre de la lista aparece en el documento como `nombre`.
while read -r tipo nombre _; do
    [[ -z "${tipo}" || "${tipo}" == \#* ]] && continue
    case "${tipo}" in
        red | proceso | local) ;;
        *)
            echo "FALLO tipo desconocido '${tipo}' en ${LIST}"
            fallos=1
            continue
            ;;
    esac
    if ! grep -qF "\`${nombre}\`" "${DOC}"; then
        echo "FALLO '${nombre}' (${tipo}) está en ${LIST} pero no en ${DOC}"
        fallos=1
    fi
done <"${LIST}"

# 2. Toda unidad systemd citada en el documento está en la lista.
# shellcheck disable=SC2016  # las comillas invertidas son literales (formato Markdown)
PATRON_UNIDAD='`[A-Za-z0-9@_.-]+\.(service|timer|socket|path)`'
nombres_lista="$(awk '!/^#/ && NF >= 2 {print $2}' "${LIST}")"
while read -r unidad; do
    if ! grep -qxF "${unidad}" <<<"${nombres_lista}"; then
        echo "FALLO '${unidad}' aparece en ${DOC} pero no en ${LIST}"
        fallos=1
    fi
done < <(grep -oE "${PATRON_UNIDAD}" "${DOC}" | tr -d '`' | sort -u)

if [[ "${fallos}" -eq 0 ]]; then
    echo "OK    conexiones.md y conexiones.list coinciden"
fi
exit "${fallos}"
