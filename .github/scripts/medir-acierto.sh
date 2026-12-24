#!/usr/bin/env bash
# ¿Elige peor el asistente con este cambio? (f8-acierto-ci, decisión 64)
#
# Uso: medir-acierto.sh <nivel> <árbol de antes> <árbol de después> <carpeta de resultados>
#   nivel: el de modelos.toml (basico, medio). Los árboles son dos copias del repositorio.
#
# Pasa tools/evaluacion.toml de cada árbol, con su propio core/, por el motor y el modelo que ya
# reciben los usuarios (los publicados), en la misma máquina y sin ejecutar ninguna herramienta.
# Lo que el modelo ve exactamente igual en los dos no se le vuelve a preguntar (decisión 64).
# Deja el resumen en <carpeta>/resumen.md y termina con error si el cambio empeora al asistente.
set -euo pipefail

LEVEL="${1:?falta el nivel}"
BEFORE="$(realpath "${2:?falta el árbol de antes}")"
AFTER="$(realpath "${3:?falta el árbol de después}")"
OUT="$(realpath -m "${4:?falta la carpeta de resultados}")"
REPO="${SOIA_IMAGE_REPO:-ghcr.io/maanuuvegascreator/soia}"
WORK="$(mktemp -d)"
NAME="soia-acierto-$$"
# shellcheck disable=SC2329  # la llama trap
cleanup() {
    podman rm -f "${NAME}" >/dev/null 2>&1 || true
    rm -rf "${WORK:?}"
}
trap cleanup EXIT
mkdir -p "${OUT}" "${WORK}/motor"

# El modelo del catálogo de «después»: nombre y SHA256.
read -r title sha < <(python3 - "${AFTER}/image/system_files/usr/share/soia/modelos.toml" "${LEVEL}" <<'PY'
import sys, tomllib
levels = tomllib.load(open(sys.argv[1], "rb"))["nivel"]
level = next(n for n in levels if n["id"] == sys.argv[2])
print(level["nombre"].replace(" ", "_"), level["sha256"])
PY
)

echo "== $(date +%T) Descargar el motor y el modelo (${title//_/ })"
podman pull -q "${REPO}:latest" >/dev/null &
skopeo copy -q "docker://${REPO}:modelo-${LEVEL}" "dir:${WORK}/modelo"
wait $!
# skopeo ya comprueba el contenido; aquí, que sea el del catálogo.
[[ -f "${WORK}/modelo/${sha}" ]] || { echo "El modelo publicado no es el del catálogo." >&2; exit 1; }

# El contexto y el formato de la memoria, los del servicio de «después».
UNIT="${AFTER}/image/system_files/usr/lib/systemd/system/soia-ia-llama.service"
read -ra ENGINE <<<"$(grep -oE '^ +--(ctx-size|cache-type-[kv]) [a-z0-9_]+' "${UNIT}" | tr -s '\n ' ' ')"
[[ "${ENGINE[*]}" == *--ctx-size* ]] || { echo "No encuentro las opciones del motor en ${UNIT}." >&2; exit 1; }

echo "== $(date +%T) Arrancar el motor, sin red (${ENGINE[*]})"
podman run -d --name "${NAME}" --network none --security-opt label=disable \
    -v "${WORK}/modelo/${sha}:/modelo.gguf:ro" -v "${WORK}/motor:/motor" \
    --entrypoint /usr/libexec/soia/llama-server "${REPO}:latest" \
    --host /motor/llama.sock --model /modelo.gguf --no-webui --parallel 1 \
    "${ENGINE[@]}" --threads "$(nproc)" >/dev/null
# Hasta que el modelo está cargado no hay a quién preguntar.
for _ in $(seq 1 120); do
    curl -sf --unix-socket "${WORK}/motor/llama.sock" http://localhost/health >/dev/null && break
    sleep 1
done

evaluate() { # <árbol> <resultado> [opciones de evaluar]
    local -a level=()
    # Las versiones anteriores a la decisión 67 ofrecían todo a todos los modelos.
    if grep -q '"--nivel"' "$1/core/soia_core/__main__.py"; then level=(--nivel "${LEVEL}"); fi
    PYTHONPATH="$1/core" python3 -P -m soia_core evaluar --json \
        --motor "${WORK}/motor/llama.sock" --herramientas "$1/tools" "${level[@]}" "${@:3}" >"$2" ||
        { podman logs --tail 30 "${NAME}"; exit 1; }
}
echo "== $(date +%T) Antes del cambio"
evaluate "${BEFORE}" "${OUT}/${LEVEL}-antes.json"
echo "== $(date +%T) Después del cambio"
evaluate "${AFTER}" "${OUT}/${LEVEL}-despues.json" --anterior "${OUT}/${LEVEL}-antes.json"
echo "== $(date +%T) Comparar"

rc=0
PYTHONPATH="${AFTER}/core" python3 -P -m soia_core comparar --titulo "${title//_/ }" \
    "${OUT}/${LEVEL}-antes.json" "${OUT}/${LEVEL}-despues.json" >"${OUT}/${LEVEL}.md" || rc=$?
cat "${OUT}/${LEVEL}.md"
exit "${rc}"
