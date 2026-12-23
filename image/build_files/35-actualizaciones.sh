#!/usr/bin/env bash
# Actualizaciones automáticas: UN solo mecanismo para el sistema y los Flatpak.
# Justificación y cómo cambiarlo: docs/conexiones.md, sección 2.
#
# Elegido: rpm-ostreed-automatic.timer (Fedora/rpm-ostree, con el horario y la condición de
# red medida que pone ublue). Prepara la nueva versión del sistema y, al terminar bien,
# lanza soia-flatpak-actualizar.service (OnSuccess=, en system_files).
# Desactivados: los timers de Flatpak de ublue (sistema y usuario) y las actualizaciones
# desatendidas de Discover.
set -euxo pipefail

# --- El elegido -----------------------------------------------------------------------
# Preparar (stage) la actualización; se aplica al reiniciar. Lo trae ublue; se comprueba.
grep -qx 'AutomaticUpdatePolicy=stage' /etc/rpm-ostreed.conf
systemctl enable rpm-ostreed-automatic.timer
test -f /usr/lib/systemd/system/rpm-ostreed-automatic.service.d/50-soia-flatpak.conf
test -f /usr/lib/systemd/system/soia-flatpak-actualizar.service
# Incluye los Flatpak de usuario (flatpak --user), ejecutados como cada usuario.
chmod 0755 /usr/libexec/soia/soia-flatpak-actualizar
# Volver a la versión anterior (decisión 66): al hacerlo, la actualización automática se salta.
chmod 0755 /usr/bin/soia-version
test -f /usr/lib/systemd/system/rpm-ostreed-automatic.service.d/60-soia-pausa.conf

# Nunca reiniciar por su cuenta: la política "stage" solo descarga y prepara; la nueva versión
# se aplica en el siguiente arranque que haga el usuario. Se comprueba que la unidad no lleva
# nada que reinicie o aplique.
if grep -E 'reboot|--apply|apply-live' /usr/lib/systemd/system/rpm-ostreed-automatic.service \
    /usr/lib/systemd/system/rpm-ostreed-automatic.service.d/*.conf; then
    echo "ERROR: rpm-ostreed-automatic parece reiniciar o aplicar la actualización" >&2
    exit 1
fi
# bootc-fetch-apply-updates.timer descarga Y REINICIA: enmascarado (no se activa ni por error).
systemctl mask bootc-fetch-apply-updates.timer

# --- Los desactivados -----------------------------------------------------------------
# disable (no mask) para que se puedan volver a activar con `systemctl enable`.
# Los presets 05-soia.preset impiden que el primer arranque los vuelva a habilitar.
systemctl disable flatpak-system-update.timer
systemctl --global disable flatpak-user-update.timer
# Por si la base los habilitara de forma estática (enlaces en /usr/lib/.../*.wants).
rm -f /usr/lib/systemd/system/timers.target.wants/flatpak-system-update.timer \
    /usr/lib/systemd/user/timers.target.wants/flatpak-user-update.timer

# Discover: sin actualizaciones desatendidas. Sigue avisando de actualizaciones (Flatpak y
# firmware) para que el usuario decida. Clave comprobada en el código de Discover
# (notifier: archivo PlasmaDiscoverUpdates, grupo Global, UseUnattendedUpdates).
DISCOVER=/etc/xdg/PlasmaDiscoverUpdates
if [[ -f "${DISCOVER}" ]] && grep -q '^UseUnattendedUpdates=' "${DISCOVER}"; then
    sed -i 's/^UseUnattendedUpdates=.*/UseUnattendedUpdates=false/' "${DISCOVER}"
else
    printf '\n[Global]\nUseUnattendedUpdates=false\n' >>"${DISCOVER}"
fi
cat "${DISCOVER}"
if grep -q '^UseUnattendedUpdates=true' "${DISCOVER}"; then
    echo "ERROR: Discover sigue con actualizaciones desatendidas" >&2
    exit 1
fi
