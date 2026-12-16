#!/usr/bin/env bash
# Privacidad del sistema base. Solo desactiva lo que envía datos sin aportar nada al
# usuario; el resto de conexiones se documenta en docs/conexiones.md.
set -euxo pipefail

# --- countme -----------------------------------------------------------------------
# Fedora cuenta sistemas activos: una vez por semana añade "countme=N" a la descarga
# de metadatos de los repos con countme=1 (https://coreos.github.io/rpm-ostree/countme/).
# a) Timer de rpm-ostree (habilitado por 90-default.preset de Fedora).
systemctl disable rpm-ostree-countme.timer || true
systemctl mask rpm-ostree-countme.timer
# b) countme en los repos. En F45 los .repo de Fedora viven en /usr/share/dnf5/repos.d
#    (countme=1 en [fedora], [updates] y [updates-testing]); /etc/yum.repos.d tiene los de
#    terceros. rpm-ostree 2026.3 (F45) lee TODAS las definiciones de ambos directorios,
#    así que un override en /etc no bastaría: se editan los originales.
#    También evita que dnf5 / rpm-ostree install añadan countme al descargar metadatos.
shopt -s nullglob
REPOS=(/usr/share/dnf5/repos.d/*.repo /etc/yum.repos.d/*.repo /etc/distro.repos.d/*.repo)
if [[ "${#REPOS[@]}" -eq 0 ]]; then
    echo "ERROR: no encuentro archivos .repo; revisar rutas" >&2
    exit 1
fi
sed -i 's/^countme=1/countme=0/' "${REPOS[@]}"
if grep -l '^countme=1' "${REPOS[@]}"; then
    echo "ERROR: queda countme=1 en algún repo" >&2
    exit 1
fi

# --- Comprobación de conectividad de NetworkManager --------------------------------
# Fedora pide cada 5 min http://fedoraproject.org/static/hotspot.txt (HTTP sin cifrar).
# La desactiva /usr/lib/NetworkManager/conf.d/99-soia-sin-conectividad.conf (system_files).
# Se comprueba con la configuración que NetworkManager calcula de verdad.
NM_CONNECTIVITY="$(/usr/sbin/NetworkManager --print-config | sed -n '/^\[connectivity\]/,/^\[/p')"
echo "${NM_CONNECTIVITY}"
grep -qx 'enabled=false' <<<"${NM_CONNECTIVITY}"

# --- LVFS (firmware): metadatos sí, informes no ------------------------------------
# Se mantiene la descarga de metadatos de firmware (actualizaciones de seguridad), pero sin
# enviar informes: ReportURI vacío hace imposible el envío, aunque alguien lo pida.
LVFS=(/etc/fwupd/remotes.d/lvfs*.conf /usr/share/fwupd/remotes.d/lvfs*.conf)
if [[ "${#LVFS[@]}" -eq 0 ]]; then
    echo "ERROR: no encuentro la configuración del remoto LVFS de fwupd" >&2
    exit 1
fi
for remoto in "${LVFS[@]}"; do
    sed -i -E 's/^ReportURI=.*/ReportURI=/; s/^AutomaticReports=.*/AutomaticReports=false/; s/^AutomaticSecurityReports=.*/AutomaticSecurityReports=false/' "${remoto}"
    for clave in AutomaticReports AutomaticSecurityReports; do
        grep -q "^${clave}=" "${remoto}" || echo "${clave}=false" >>"${remoto}"
    done
    cat "${remoto}"
done
if grep -H '^ReportURI=.' "${LVFS[@]}"; then
    echo "ERROR: queda un ReportURI en LVFS" >&2
    exit 1
fi

# --- Documentación de conexiones dentro del sistema --------------------------------
# La usa soia-privacy-check como referencia.
install -D -m 0644 /ctx/docs/conexiones.md /usr/share/doc/soia/conexiones.md
chmod 0755 /usr/bin/soia-privacy-check
