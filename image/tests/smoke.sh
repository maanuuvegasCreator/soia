#!/usr/bin/env bash
# Prueba de humo de la imagen: la ejecuta como contenedor (no arranca el sistema) y
# comprueba lo que añade S.O.I.A. Lo que solo se puede ver arrancando (servicios en marcha,
# instalador, escritorio) está en docs/pruebas-virtualbox.md.
# Uso: bash image/tests/smoke.sh localhost/soia:latest
set -euo pipefail

IMAGE="${1:?Uso: smoke.sh <imagen>}"

run() { podman run --rm --entrypoint /usr/bin/bash "${IMAGE}" -c "$1"; }

fail=0
check() {
    local desc="$1" cmd="$2"
    if run "set -euo pipefail; ${cmd}" >/dev/null 2>&1; then
        echo "OK    ${desc}"
    else
        echo "FALLO ${desc}"
        fail=1
    fi
}

# shellcheck disable=SC2016  # las comillas simples son intencionadas: se evalúa dentro del contenedor
{
    echo "== Identidad"
    check "NAME=SOIA" '. /usr/lib/os-release && [ "$NAME" = "SOIA" ]'
    check "PRETTY_NAME empieza por SOIA" '. /usr/lib/os-release && [[ "$PRETTY_NAME" == SOIA* ]]'
    check "IMAGE_ID=soia e IMAGE_VERSION fijado" '. /usr/lib/os-release && [ "$IMAGE_ID" = "soia" ] && [ -n "$IMAGE_VERSION" ]'
    check "VERSION incluye la versión de SOIA" '. /usr/lib/os-release && [[ "$VERSION" == "$(cat /usr/share/soia/version | cut -d. -f1-3)"* ]]'
    check "ID/ID_LIKE siguen siendo Fedora" '. /usr/lib/os-release && [[ "$ID" == fedora* || "$ID_LIKE" == *fedora* ]]'
    check "VERSION_ID numérico (dnf)" '. /usr/lib/os-release && [[ "$VERSION_ID" =~ ^[0-9]+$ ]]'
    check "/etc/os-release coincide" 'cmp -s /etc/os-release /usr/lib/os-release'

    echo "== Firma"
    check "Clave pública instalada" 'grep -q "BEGIN PUBLIC KEY" /etc/pki/containers/soia.pub'
    check "policy.json: default=reject" '[ "$(jq -r ".default[0].type" /etc/containers/policy.json)" = reject ]'
    check "policy.json: sigstoreSigned para nuestra imagen" '
        repo=$(cat /usr/share/soia/image-repo)
        jq -e --arg r "$repo" ".transports.docker[\$r][0] | .type == \"sigstoreSigned\" and .keyPath == \"/etc/pki/containers/soia.pub\" and .signedIdentity.type == \"matchRepository\"" /etc/containers/policy.json'
    check "policy.json: registros remotos sin regla → reject (no hay \"\" permisivo)" '[ "$(jq -r ".transports.docker[\"\"][0].type" /etc/containers/policy.json)" = reject ]'
    check "policy.json: solo nuestra imagen, toolbx-images (firmada) y fedora-toolbox" 'jq -e --arg r "$(cat /usr/share/soia/image-repo)" "(.transports.docker | keys | sort) == ([\"\", \$r, \"quay.io/toolbx-images\", \"registry.fedoraproject.org/fedora-toolbox\"] | sort)" /etc/containers/policy.json'
    check "policy.json: la única regla sin firma es fedora-toolbox" '[ "$(jq -r ".transports.docker | to_entries[] | select(any(.value[]; .type == \"insecureAcceptAnything\")) | .key" /etc/containers/policy.json)" = registry.fedoraproject.org/fedora-toolbox ]'
    check "registries.d: adjuntos sigstore" 'grep -qF "$(cat /usr/share/soia/image-repo):" /etc/containers/registries.d/soia.yaml && grep -q "use-sigstore-attachments: true" /etc/containers/registries.d/soia.yaml'
    check "systemd-remount-fs no toca la raíz composefs (fallaba en lo instalado con la ISO)" 'grep -qx "ConditionPathExists=!/run/ostree-booted" /usr/lib/systemd/system/systemd-remount-fs.service.d/10-soia.conf'
    check "mcelog no se intenta en los AMD (no los admite y quedaba fallido)" 'grep -q "^ExecCondition=.*AuthenticAMD" /usr/lib/systemd/system/mcelog.service.d/50-soia.conf'
    check "grub-boot-success no se activa con /boot de solo lectura (fallaba en cada sesión)" 'grep -qx "ConditionPathIsReadWrite=/boot" /usr/lib/systemd/user/grub-boot-success.timer.d/10-soia.conf && test -f /usr/lib/systemd/user/grub-boot-success.timer'
    check "bootc install: enforce-container-sigpolicy" 'grep -qx "enforce-container-sigpolicy = true" /usr/lib/bootc/install/20-soia.toml'

    echo "== Privacidad"
    check "rpm-ostree-countme.timer enmascarado" '[ "$(readlink /etc/systemd/system/rpm-ostree-countme.timer)" = /dev/null ]'
    check "Ningún repo con countme=1" '! grep -rs "^countme=1" /usr/share/dnf5/repos.d /etc/yum.repos.d'
    check "soia-privacy-check ejecutable" 'test -x /usr/bin/soia-privacy-check && bash -n /usr/bin/soia-privacy-check'
    check "soia-privacy-check no falla al ejecutarse" 'rc=0; /usr/bin/soia-privacy-check --sin-color >/dev/null || rc=$?; [ "$rc" -le 1 ]'
    check "conexiones.md y .list instalados" 'test -s /usr/share/doc/soia/conexiones.md && test -s /usr/share/soia/conexiones.list'
    check "NetworkManager: comprobación de conectividad desactivada" 'grep -qx "enabled=false" <<<"$(/usr/sbin/NetworkManager --print-config | sed -n "/^\[connectivity\]/,/^\[/p")"'
    check "LVFS: sin ReportURI ni informes automáticos" 'shopt -s nullglob; f=(/etc/fwupd/remotes.d/lvfs*.conf /usr/share/fwupd/remotes.d/lvfs*.conf); [ "${#f[@]}" -gt 0 ] && ! grep -q "^ReportURI=." "${f[@]}" && ! grep -q "^AutomaticReports=true" "${f[@]}"'

    echo "== Actualizaciones (un solo mecanismo)"
    check "rpm-ostreed-automatic.timer habilitado" '[ "$(systemctl is-enabled rpm-ostreed-automatic.timer 2>/dev/null)" = enabled ]'
    check "rpm-ostreed: política stage" 'grep -qx "AutomaticUpdatePolicy=stage" /etc/rpm-ostreed.conf'
    check "Nunca reinicia solo: bootc-fetch-apply-updates enmascarado" '[ "$(systemctl is-enabled bootc-fetch-apply-updates.timer 2>/dev/null)" = masked ]'
    check "Nunca reinicia solo: rpm-ostreed-automatic sin reboot/apply" '! grep -qE "reboot|--apply|apply-live" /usr/lib/systemd/system/rpm-ostreed-automatic.service /usr/lib/systemd/system/rpm-ostreed-automatic.service.d/*.conf'
    check "Flatpak encadenado (OnSuccess)" 'grep -qx "OnSuccess=soia-flatpak-actualizar.service" /usr/lib/systemd/system/rpm-ostreed-automatic.service.d/50-soia-flatpak.conf'
    check "flatpak-system-update.timer deshabilitado" '[ "$(systemctl is-enabled flatpak-system-update.timer 2>/dev/null)" = disabled ]'
    check "flatpak-user-update.timer deshabilitado (usuarios)" '[ "$(systemctl --global is-enabled flatpak-user-update.timer 2>/dev/null)" = disabled ]'
    check "Ningún enlace .wants a los timers de Flatpak de ublue" '[ -z "$(find /etc/systemd /usr/lib/systemd -path "*.wants/*" \( -name flatpak-system-update.timer -o -name flatpak-user-update.timer \))" ]'
    check "Flatpak de usuario incluidos (script ejecutable)" 'test -x /usr/libexec/soia/soia-flatpak-actualizar && bash -n /usr/libexec/soia/soia-flatpak-actualizar && grep -q "flatpak --user update" /usr/libexec/soia/soia-flatpak-actualizar && grep -qx "ExecStart=/usr/libexec/soia/soia-flatpak-actualizar" /usr/lib/systemd/system/soia-flatpak-actualizar.service'
    check "Versión anterior: soia-version instalado y sin pausa por defecto" 'test -x /usr/bin/soia-version && soia-version toca && ! soia-version cualquier-cosa 2>/dev/null'
    check "Versión anterior: siempre pide contraseña de administrador" '[ "$(grep -c ">auth_admin<" /usr/share/polkit-1/actions/org.soia.version.policy)" = 3 ] && ! grep -rqs "org.soia.version" /usr/share/polkit-1/rules.d /etc/polkit-1/rules.d'
    check "Versión anterior: la pausa detiene la actualización automática" 'grep -qx "ExecCondition=/usr/bin/soia-version toca" /usr/lib/systemd/system/rpm-ostreed-automatic.service.d/60-soia-pausa.conf'
    check "Discover sin actualizaciones desatendidas" 'grep -qx "UseUnattendedUpdates=false" /etc/xdg/PlasmaDiscoverUpdates'

    echo "== Idioma y teclado"
    check "LANG=es_ES.UTF-8" 'grep -qx "LANG=es_ES.UTF-8" /etc/locale.conf'
    check "Locale es_ES disponible" 'grep -qix "es_ES.utf8" <<<"$(locale -a)"'
    check "Consola: KEYMAP=es" 'grep -qx "KEYMAP=es" /etc/vconsole.conf'
    check "X11/Wayland: XkbLayout es" 'grep -q "XkbLayout\" \"es\"" /etc/X11/xorg.conf.d/00-keyboard.conf'
    check "langpacks-es instalado" 'rpm -q langpacks-es'
    check "Sin LayoutList en /etc/xdg/kxkbrc" '! grep -qs LayoutList /etc/xdg/kxkbrc'

    echo "== Escritorio"
    check "kdeglobals: doble clic y tema de S.O.I.A." 'grep -qx "SingleClick=false" /etc/xdg/kdeglobals && grep -qx "LookAndFeelPackage=org.soia.claro.desktop" /etc/xdg/kdeglobals && grep -qx "DefaultDarkLookAndFeel=org.soia.oscuro.desktop" /etc/xdg/kdeglobals && grep -qx "ColorScheme=SOIAClaro" /etc/xdg/kdeglobals'
    check "Luz nocturna: por horario, sin pedir la ubicación" 'grep -qx "Source=Times" /etc/xdg/knighttimerc && grep -q "<choice name=\"Times\"/>" /usr/share/config.kcfg/nighttimesettings.kcfg'
    check "Luz nocturna: órdenes que usa la herramienta" 'command -v kreadconfig6 && command -v kwriteconfig6'
    check "Sin cambio automático claro/oscuro (geolocalización)" '! grep -q "^AutomaticLookAndFeel=true" /etc/xdg/kdeglobals'
    check "Look-and-feel Breeze presente (base del tema)" 'test -d /usr/share/plasma/look-and-feel/org.kde.breeze.desktop'
    check "Temas globales S.O.I.A. claro y oscuro" 'for l in claro oscuro; do python3 -c "import json,sys; m=json.load(open(sys.argv[1])); assert m[\"KPlugin\"][\"Id\"]==sys.argv[2]" "/usr/share/plasma/look-and-feel/org.soia.$l.desktop/metadata.json" "org.soia.$l.desktop" || exit 1; done'
    check "Esquemas de color SOIAClaro y SOIAOscuro (y colores en kdeglobals)" 'grep -qx "ColorScheme=SOIAClaro" /usr/share/color-schemes/SOIAClaro.colors && grep -qx "ColorScheme=SOIAOscuro" /usr/share/color-schemes/SOIAOscuro.colors && grep -qx "BackgroundNormal=243,243,245" /etc/xdg/kdeglobals'
    check "Letra Inter instalada y por defecto" 'test -n "$(fc-list Inter family)" && grep -q "^font=Inter," /etc/xdg/kdeglobals'
    check "Ventanas: sombra amplia (breezerc)" 'grep -qx "ShadowSize=ShadowVeryLarge" /etc/xdg/breezerc'
    check "Fondo SOIA (paquete Plasma, versión clara y oscura)" 'test -s /usr/share/wallpapers/SOIA/metadata.json && ls /usr/share/wallpapers/SOIA/contents/images/*.jpg && ls /usr/share/wallpapers/SOIA/contents/images_dark/*.jpg'
    check "Fondos lisos de la herramienta wallpaper (paquetes Plasma)" 'for c in Negro GrisOscuro GrisClaro Azul Verde Morado; do test -s "/usr/share/wallpapers/SOIA-$c/metadata.json" && ls /usr/share/wallpapers/SOIA-$c/contents/images/*.png >/dev/null || exit 1; done'
    check "busctl presente (la usa la herramienta wallpaper)" 'test -x /usr/bin/busctl'
    check "Script de Plasma (panel/fondo)" 'test -s /usr/share/plasma/shells/org.kde.plasma.desktop/contents/updates/soia-valores-por-defecto.js'
    check "Plasma presente" 'command -v plasmashell'
    check "Asistente de primer arranque (plasma-setup) desactivado" '[ "$(systemctl is-enabled plasma-setup.service 2>/dev/null)" = masked ]'
    check "Inicio de sesión (Plasma Login Manager) con fondo SOIA" 'test -f /usr/lib/systemd/system/plasmalogin.service && grep -qx "Image=file:///usr/share/wallpapers/SOIA/" /usr/lib/plasmalogin/plasmalogin.conf.d/50-soia.conf'

    echo "== IA local (motor llama.cpp, sin red)"
    check "llama-server instalado y ejecutable" '/usr/libexec/soia/llama-server --version'
    check "llama-server sin bibliotecas que falten" '! ldd /usr/libexec/soia/llama-server /usr/lib/soia/llama/lib/*.so | grep -q "not found"'
    check "llama-server sin OpenSSL (no puede descargar nada)" '! ldd /usr/libexec/soia/llama-server /usr/lib/soia/llama/lib/*.so | grep -q libssl'
    check "Backend Vulkan presente" 'ls /usr/lib/soia/llama/lib/libggml-vulkan*.so'
    # f5-drivers-gpu: el backend se carga de verdad (aquí solo hay lavapipe, la CPU por Vulkan,
    # que llama.cpp descarta salvo que se le pida) y Mesa trae Vulkan para AMD, Intel y NVIDIA.
    check "Backend Vulkan: llama.cpp lo carga y ve un dispositivo Vulkan" 'GGML_VK_VISIBLE_DEVICES=0 /usr/libexec/soia/llama-server --list-devices 2>&1 | grep -q "Vulkan0"'
    check "Vulkan de Mesa para AMD (RADV), Intel (ANV, hasvk) y NVIDIA (NVK)" 'for i in radeon intel intel_hasvk nouveau; do test -s "/usr/share/vulkan/icd.d/${i}_icd.x86_64.json" || exit 1; done'
    check "Sin controladores privativos de NVIDIA (decisión 44)" '! rpm -qa | grep -q -E "^(nvidia-driver|akmod-nvidia|kmod-nvidia)"'
    check "Detector: dice por qué la IA usa o no cada gráfica" 'PYTHONPATH=/usr/share/soia/core python3 -P -c "from soia_core.hardware import ai_acceleration as a; assert a(\"AMD\", \"amdgpu\", 0x73bf)[0] and not a(\"NVIDIA\", \"nouveau\", 0x1c82)[0]"'
    check "Servicio de IA: sin red impuesto por systemd" 'u=/usr/lib/systemd/system/soia-ia-llama.service; for k in PrivateNetwork=yes IPAddressDeny=any RestrictAddressFamilies=AF_UNIX DynamicUser=yes ProtectSystem=strict ProtectHome=yes NoNewPrivileges=yes; do grep -qx "$k" "$u" || exit 1; done'
    check "Servicio de IA: solo socket Unix y sin interfaz web" 'u=/usr/lib/systemd/system/soia-ia-llama.service; grep -q -- "--host /run/soia-ia-motor/llama.sock" "$u" && grep -q -- "--no-webui" "$u"'
    check "Servicio de IA: la caché del prompt fijo solo va a su directorio privado (decisión 50)" 'u=/usr/lib/systemd/system/soia-ia-llama.service; grep -q -- "--slot-save-path /var/cache/soia-ia-motor" "$u" && grep -qx CacheDirectory=soia-ia-motor "$u" && grep -qx CacheDirectoryMode=0700 "$u"'
    check "Carga bajo demanda: solo el socket se habilita; el motor no arranca con el equipo" '[ "$(systemctl is-enabled soia-ia-llama.socket 2>/dev/null)" = enabled ] && [ "$(systemctl is-enabled soia-ia-llama.service 2>/dev/null)" = static ] && grep -qx StopWhenUnneeded=yes /usr/lib/systemd/system/soia-ia-llama.service'
    check "Carga bajo demanda: socket Unix (nunca TCP) y se descarga tras 10 min sin uso" 'grep -qx "ListenStream=/run/soia-ia/llama.sock" /usr/lib/systemd/system/soia-ia-llama.socket && grep -q -- "--exit-idle-time=10min" /usr/lib/systemd/system/soia-ia-proxy.service && test -x /usr/libexec/soia/soia-ia-proxyd'
    check "Puente del motor: sin red impuesto por systemd" 'u=/usr/lib/systemd/system/soia-ia-proxy.service; for k in PrivateNetwork=yes IPAddressDeny=any RestrictAddressFamilies=AF_UNIX DynamicUser=yes ProtectSystem=strict NoNewPrivileges=yes; do grep -qx "$k" "$u" || exit 1; done'
    # Decisión 57: todo servicio que ejecute llama-server va en soia.slice (también los que se añadan).
    check "Motores de IA: ceden la CPU al escritorio y systemd-oomd los vigila (soia.slice, decisión 57)" 'd=/usr/lib/systemd/system; grep -qx CPUWeight=20 "$d/soia.slice" || exit 1; grep -qx ManagedOOMMemoryPressure=kill "$d/soia.slice" || exit 1; n=0; for u in $(grep -l "^ExecStart=/usr/libexec/soia/llama-server" "$d"/*.service); do grep -qx Slice=soia.slice "$u" || exit 1; n=$((n+1)); done; [ "$n" -ge 3 ]'
    check "Carpeta de modelos (tmpfiles)" 'grep -q "/var/lib/soia/modelos" /usr/lib/tmpfiles.d/soia-ia.conf'
    check "Descargador de modelos instalado (skopeo y jq presentes)" 'test -x /usr/libexec/soia/soia-modelos && command -v skopeo && command -v jq'
    check "Descargador y preinstalación: sin red, reintentos cortos al principio" 'for s in soia-modelos soia-flatpak-preinstall; do u=/usr/lib/systemd/system/$s.service; grep -qx "RestartSec=30" "$u" && grep -qx "RestartSteps=5" "$u" && grep -qx "RestartMaxDelaySec=15min" "$u" || exit 1; done'
    check "Descargador: timer habilitado" '[ "$(systemctl is-enabled soia-modelos.timer 2>/dev/null)" = enabled ]'
    check "Descargador: sin red espera y reintenta" 'u=/usr/lib/systemd/system/soia-modelos.service; grep -q "^ExecStartPre=.*State.*-ge 70" "$u" && grep -q "^ExecCondition=.*-lt 70" "$u" && grep -qx "Restart=on-failure" "$u"'
    check "Descargador: verifica la firma (sin --insecure-policy) y el SHA256" 'f=/usr/libexec/soia/soia-modelos; ! grep -q -- "--insecure-policy" "$f" && grep -q "sha256sum -c" "$f"'
    check "Descargador: el selector responde con el catálogo de la imagen" 'PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core modelo | jq -e ".motivo | type == \"string\""'

    echo "== Voz de salida (sin red)"
    check "Servicio de voz: sin red impuesto por systemd" 'u=/usr/lib/systemd/system/soia-ia-voz.service; for k in PrivateNetwork=yes IPAddressDeny=any RestrictAddressFamilies=AF_UNIX DynamicUser=yes ProtectSystem=strict ProtectHome=yes NoNewPrivileges=yes; do grep -qx "$k" "$u" || exit 1; done'
    check "Servicio de voz: solo socket Unix y sin interfaz web" 'u=/usr/lib/systemd/system/soia-ia-voz.service; grep -q -- "--host /run/soia-ia-voz-motor/voz.sock" "$u" && grep -q -- "--no-webui" "$u"'
    check "Puente de la voz: sin red impuesto por systemd" 'u=/usr/lib/systemd/system/soia-ia-voz-proxy.service; for k in PrivateNetwork=yes IPAddressDeny=any RestrictAddressFamilies=AF_UNIX DynamicUser=yes ProtectSystem=strict NoNewPrivileges=yes; do grep -qx "$k" "$u" || exit 1; done'
    check "Voz bajo demanda: socket Unix habilitado y se descarga tras 10 min sin uso" '[ "$(systemctl is-enabled soia-ia-voz.socket 2>/dev/null)" = enabled ] && [ "$(systemctl is-enabled soia-ia-voz.service 2>/dev/null)" = static ] && grep -qx StopWhenUnneeded=yes /usr/lib/systemd/system/soia-ia-voz.service && grep -qx "ListenStream=/run/soia-ia/voz.sock" /usr/lib/systemd/system/soia-ia-voz.socket && grep -q -- "--exit-idle-time=10min" /usr/lib/systemd/system/soia-ia-voz-proxy.service'
    check "Voz: con la IA apagada no arranca" 'for u in soia-ia-voz.socket soia-ia-voz.service; do grep -qx "ConditionPathExists=!/etc/soia/ia-desactivada" "/usr/lib/systemd/system/$u" || exit 1; done'
    check "Voz: carpeta (tmpfiles), catálogo y grabación de referencia" 'grep -q "/var/lib/soia/voz" /usr/lib/tmpfiles.d/soia-ia.conf && test -f /usr/share/soia/voz/serena.wav && PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core voz | jq -e ".motivo | type == \"string\""'
    check "Voz: cifras y siglas se leen en palabras" '[ "$(soia-decir --texto "Tienes 3,5 GB libres")" = "Tienes tres coma cinco gigas libres." ]'
    check "Voz: reproductor de PipeWire presente" 'command -v pw-play'

    echo "== Voz de entrada (sin red ni micrófono en el servicio)"
    check "Servicio de escucha: sin red impuesto por systemd" 'u=/usr/lib/systemd/system/soia-ia-escucha.service; for k in PrivateNetwork=yes IPAddressDeny=any RestrictAddressFamilies=AF_UNIX DynamicUser=yes ProtectSystem=strict ProtectHome=yes NoNewPrivileges=yes; do grep -qx "$k" "$u" || exit 1; done'
    check "Servicio de escucha: sin dispositivos de sonido (no puede usar el micrófono)" 'u=/usr/lib/systemd/system/soia-ia-escucha.service; grep -qx DevicePolicy=closed "$u" && grep -qx "InaccessiblePaths=-/dev/snd" "$u" && ! grep -q "char-alsa" "$u" && grep -qx ProtectHome=yes "$u"'
    check "Servicio de escucha: solo socket Unix y sin interfaz web" 'u=/usr/lib/systemd/system/soia-ia-escucha.service; grep -q -- "--host /run/soia-ia-escucha-motor/escucha.sock" "$u" && grep -q -- "--no-webui" "$u"'
    check "Puente de la escucha: sin red impuesto por systemd" 'u=/usr/lib/systemd/system/soia-ia-escucha-proxy.service; for k in PrivateNetwork=yes IPAddressDeny=any RestrictAddressFamilies=AF_UNIX DynamicUser=yes ProtectSystem=strict NoNewPrivileges=yes; do grep -qx "$k" "$u" || exit 1; done'
    check "Escucha bajo demanda: socket Unix habilitado y se descarga tras 10 min sin uso" '[ "$(systemctl is-enabled soia-ia-escucha.socket 2>/dev/null)" = enabled ] && [ "$(systemctl is-enabled soia-ia-escucha.service 2>/dev/null)" = static ] && grep -qx StopWhenUnneeded=yes /usr/lib/systemd/system/soia-ia-escucha.service && grep -qx "ListenStream=/run/soia-ia/escucha.sock" /usr/lib/systemd/system/soia-ia-escucha.socket && grep -q -- "--exit-idle-time=10min" /usr/lib/systemd/system/soia-ia-escucha-proxy.service'
    check "Escucha: con la IA apagada no arranca" 'for u in soia-ia-escucha.socket soia-ia-escucha.service; do grep -qx "ConditionPathExists=!/etc/soia/ia-desactivada" "/usr/lib/systemd/system/$u" || exit 1; done'
    check "Escucha: carpeta (tmpfiles) y catálogo" 'grep -q "/var/lib/soia/escucha" /usr/lib/tmpfiles.d/soia-ia.conf && PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core escucha | jq -e ".motivo | type == \"string\""'
    check "Escucha: sin modelo instalado avisa (y no graba)" 'rc=0; out=$(soia-escuchar 2>&1 </dev/null) || rc=$?; [ "$rc" -eq 1 ] && grep -q "todavía no está instalada" <<<"$out"'
    check "Escucha: grabadora de PipeWire presente" 'command -v pw-record'

    echo "== Búsqueda de documentos (sin red ni carpetas personales en el motor)"
    check "Motor de búsqueda: sin red ni carpetas personales, impuesto por systemd" 'u=/usr/lib/systemd/system/soia-ia-busqueda.service; for k in PrivateNetwork=yes IPAddressDeny=any RestrictAddressFamilies=AF_UNIX DynamicUser=yes ProtectSystem=strict ProtectHome=yes PrivateDevices=yes NoNewPrivileges=yes Slice=soia.slice; do grep -qx "$k" "$u" || exit 1; done'
    check "Motor de búsqueda: solo socket Unix, sin interfaz web y solo vectores" 'u=/usr/lib/systemd/system/soia-ia-busqueda.service; grep -q -- "--host /run/soia-ia-busqueda-motor/busqueda.sock" "$u" && grep -q -- "--no-webui" "$u" && grep -q -- "--embeddings" "$u"'
    check "Puente de la búsqueda: sin red impuesto por systemd" 'u=/usr/lib/systemd/system/soia-ia-busqueda-proxy.service; for k in PrivateNetwork=yes IPAddressDeny=any RestrictAddressFamilies=AF_UNIX DynamicUser=yes ProtectSystem=strict NoNewPrivileges=yes; do grep -qx "$k" "$u" || exit 1; done'
    check "Búsqueda bajo demanda: socket Unix habilitado y se descarga tras 10 min sin uso" '[ "$(systemctl is-enabled soia-ia-busqueda.socket 2>/dev/null)" = enabled ] && grep -qx StopWhenUnneeded=yes /usr/lib/systemd/system/soia-ia-busqueda.service && grep -qx "ListenStream=/run/soia-ia/busqueda.sock" /usr/lib/systemd/system/soia-ia-busqueda.socket && grep -q -- "--exit-idle-time=10min" /usr/lib/systemd/system/soia-ia-busqueda-proxy.service'
    check "Búsqueda: con la IA apagada no arranca" 'for u in soia-ia-busqueda.socket soia-ia-busqueda.service; do grep -qx "ConditionPathExists=!/etc/soia/ia-desactivada" "/usr/lib/systemd/system/$u" || exit 1; done'
    check "Búsqueda: carpeta (tmpfiles) y nada indexado por defecto" 'grep -q "/var/lib/soia/busqueda" /usr/lib/tmpfiles.d/soia-ia.conf && HOME="$(mktemp -d)" PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core busqueda estado | jq -e ".carpetas == [] and .documentos == []"'
    check "Búsqueda bajo demanda: sin activarla no se descarga su modelo (marca de soia-ia busqueda activar)" 'grep -q "BUSQUEDA_MARCA=/var/lib/soia/busqueda-activada" /usr/libexec/soia/soia-modelos && grep -q "MARCA=/var/lib/soia/busqueda-activada" /usr/libexec/soia/soia-busqueda && test -x /usr/libexec/soia/soia-busqueda && [ ! -e /var/lib/soia/busqueda-activada ] && [ ! -e /var/lib/soia/busqueda/actual ]'
    check "Búsqueda bajo demanda: la app sabe qué ocupa (soia-ia busqueda estado)" 'soia-ia busqueda estado | jq -e "(.activada == false) and (.busqueda.instalada == false) and (.busqueda | has(\"tamano_mib\")) and (.busqueda | has(\"atribucion\"))"'
    check "Búsqueda: la app ve las carpetas (ninguna por defecto) y un administrador no toca las de nadie" 'soia-ia busqueda estado | jq -e ".indice.carpetas == [] and .indice.pendientes == 0" && rc=0 && { soia-ia busqueda anadir Documentos || rc=$?; } && [ "$rc" -eq 2 ]'
    check "Descargador: un modelo instalado se cambia si el catálogo cambia su SHA256" 'f=/usr/libexec/soia/soia-modelos; [ "$(grep -c "al_dia \"" "$f")" -ge 2 ] && grep -q "SHA256SUMS" "$f"'
    check "Búsqueda bajo demanda: acción de polkit propia y regla solo para administradores" 'grep -q "exec.path\">/usr/libexec/soia/soia-busqueda<" /usr/share/polkit-1/actions/org.soia.ia.policy && grep -q "org.soia.ia.busqueda" /usr/share/polkit-1/rules.d/50-soia-busqueda.rules && grep -q "isInGroup(\"wheel\")" /usr/share/polkit-1/rules.d/50-soia-busqueda.rules'
    check "Búsqueda: «soia-ia apagar» también la para" 'grep -q "soia-ia-busqueda.socket soia-ia-busqueda-proxy.service soia-ia-busqueda.service" /usr/bin/soia-ia'

    echo "== Agente de IA"
    check "Agente instalado: el catálogo carga con el Python de la imagen" 'PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core comprobar'
    check "Agente: detector de hardware funciona" 'PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core hardware | jq -e ".version == 1"'
    check "Agente: servicio de usuario sin red" 'u=/usr/lib/systemd/user/soia-agente.service; grep -qx PrivateNetwork=yes "$u" && grep -qx RestrictAddressFamilies=AF_UNIX "$u"'
    check "Sonido: están los programas con los que el agente lo cambia" 'test -x /usr/bin/pw-dump && test -x /usr/bin/wpctl'
    check "Impresoras: están los programas con los que el agente las mira" 'test -x /usr/bin/lpstat && test -x /usr/bin/lpoptions'
    check "Agente: KDE abre los programas que pide la persona, no el agente" 'test -x /usr/bin/kstart && grep -qx "ExecStart=/usr/bin/kstart --application %i" /usr/lib/systemd/user/soia-abrir@.service'
    check "Agente: habilitado para todos los usuarios" '[ "$(systemctl --global is-enabled soia-agente.service 2>/dev/null)" = enabled ]'
    check "Instalador de aplicaciones: solo el socket se habilita (Unix, nunca TCP)" '[ "$(systemctl is-enabled soia-instalador.socket 2>/dev/null)" = enabled ] && [ "$(systemctl is-enabled soia-instalador.service 2>/dev/null)" = static ] && grep -qx "ListenStream=/run/soia-instalador.sock" /usr/lib/systemd/system/soia-instalador.socket'
    check "Instalador: solo escribe en las aplicaciones del sistema" 'u=/usr/lib/systemd/system/soia-instalador.service; for k in ProtectSystem=strict ReadWritePaths=/var/lib/flatpak ProtectHome=yes PrivateDevices=yes NoNewPrivileges=yes "SystemCallFilter=@system-service @mount"; do grep -qx "$k" "$u" || exit 1; done'
    check "Instalador: polkit decide (contraseña salvo administrador en la sesión activa)" 'grep -q "<allow_active>auth_admin_keep</allow_active>" /usr/share/polkit-1/actions/org.soia.instalador.policy && grep -q "org.soia.instalador.gestionar" /usr/share/polkit-1/rules.d/50-soia-instalador.rules'
    check "Instalador: volver a una versión anterior pide siempre la contraseña" '! grep -rq org.soia.instalador.volver /usr/share/polkit-1/rules.d && sed -n "/id=.org.soia.instalador.volver./,/<.action>/p" /usr/share/polkit-1/actions/org.soia.instalador.policy | grep -q "<allow_active>auth_admin</allow_active>"'
    check "Instalador: sin arrancarlo desde su socket no hace nada" '! PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core instalador'

    echo "== Interruptor de la IA (principio 5)"
    check "soia-ia: la IA está encendida por defecto" 'soia-ia estado | grep -q encendida'
    check "soia-ia: todas las unidades respetan el apagado" 'for u in system/soia-ia.target system/soia-ia-llama.socket system/soia-ia-llama.service system/soia-modelos.service system/soia-instalador.socket system/soia-instalador.service user/soia-agente.service; do grep -qx "ConditionPathExists=!/etc/soia/ia-desactivada" "/usr/lib/systemd/$u" || exit 1; done'
    check "soia-ia: cambiarlo pide contraseña de administrador (polkit)" 'grep -q "<allow_active>auth_admin_keep</allow_active>" /usr/share/polkit-1/actions/org.soia.ia.policy'
    check "Voz bajo demanda: sin activarla no se descarga (marca de soia-ia voz activar)" 'f=/usr/libexec/soia/soia-modelos; grep -q "VOZ_MARCA=/var/lib/soia/voz-activada" "$f" && grep -q "VOZ_MARCA=/var/lib/soia/voz-activada" /usr/libexec/soia/soia-voz && test -x /usr/libexec/soia/soia-voz && [ ! -e /var/lib/soia/voz-activada ]'
    check "Voz bajo demanda: la app sabe qué ocupa (soia-ia voz estado)" 'soia-ia voz estado | jq -e "(.activada == false) and (.voz | has(\"tamano_mib\")) and (.escucha | has(\"atribucion\"))"'
    check "Voz bajo demanda: acción de polkit propia y regla solo para administradores" 'grep -q "exec.path\">/usr/libexec/soia/soia-voz<" /usr/share/polkit-1/actions/org.soia.ia.policy && grep -q "org.soia.ia.voz" /usr/share/polkit-1/rules.d/50-soia-voz.rules && grep -q "isInGroup(\"wheel\")" /usr/share/polkit-1/rules.d/50-soia-voz.rules'

    echo "== Asistente (app de chat)"
    check "Asistente instalado y su interfaz carga" 'QT_QPA_PLATFORM=offscreen soia-asistente --comprobar'
    check "Asistente en el menú y con atajo Meta+I" 'grep -qx "Exec=soia-asistente" /usr/share/applications/org.soia.Asistente.desktop && grep -qx "X-KDE-Shortcuts=Meta+I" /usr/share/kglobalaccel/org.soia.Asistente.desktop'
    check "Barra rápida: atajo Meta+Espacio, que no usa nadie más" 'grep -qx "Exec=soia-asistente --barra" /usr/share/applications/org.soia.Barra.desktop && [ "$(grep -rlE "Meta\+Space($|[,;[:space:]])" /usr/share/kglobalaccel /etc/xdg)" = /usr/share/kglobalaccel/org.soia.Barra.desktop ]'
    check "Bienvenida: sale sola una vez por persona, en lugar de la de KDE" '[ "$(systemctl --global is-enabled soia-bienvenida.service)" = enabled ] && grep -qx "ConditionPathExists=!%E/soia/bienvenida-vista" /usr/lib/systemd/user/soia-bienvenida.service && grep -qx "ExecStart=/usr/bin/soia-asistente --bienvenida" /usr/lib/systemd/user/soia-bienvenida.service && grep -q "^LastSeenVersion=." /etc/xdg/plasma-welcomerc && grep -qx "ShowUpdatePage=false" /etc/xdg/plasma-welcomerc'
    check "Bienvenida: se sabe cuánto falta para usar la IA (soia-ia preparacion)" 'soia-ia preparacion | jq -e "(.fase | IN(\"sin_internet\", \"no_cabe\", \"esperando\")) and .hecho == 0 and (.total | type == \"number\")"'
    check "Centro de S.O.I.A.: en el menú" 'grep -qx "Exec=soia-asistente --centro" /usr/share/applications/org.soia.Centro.desktop'
    check "Centro: la página de privacidad pregunta al sistema (soia-privacy-check --json)" 'soia-privacy-check --json | jq -e "([.ia[].pieza] | sort) == [\"agente\", \"busqueda\", \"escucha\", \"modelo\", \"voz\"] and has(\"red\")"'
    check "Asistente: sin bibliotecas que falten" '! ldd /usr/bin/soia-asistente | grep -q "not found"'

    echo "== Aplicaciones"
    check "Flatpak entiende preinstall (≥ 1.18)" 'flatpak preinstall --help >/dev/null'
    check "preinstall.d: Firefox, LibreOffice y VLC (stable)" 'f=/usr/share/flatpak/preinstall.d/soia.preinstall; for a in org.mozilla.firefox org.libreoffice.LibreOffice org.videolan.VLC; do grep -qx "\[Flatpak Preinstall $a\]" "$f" || exit 1; done; [ "$(grep -cx "Branch=stable" "$f")" = 3 ]'
    check "soia-flatpak-preinstall.timer habilitado" '[ "$(systemctl is-enabled soia-flatpak-preinstall.timer 2>/dev/null)" = enabled ]'
    check "Preinstalación: sin red falla y reintenta (no se salta)" 'u=/usr/lib/systemd/system/soia-flatpak-preinstall.service; grep -q "^ExecStartPre=.*State.*-ge 70" "$u" && grep -q "^ExecCondition=.*-lt 70" "$u" && grep -qx "Restart=on-failure" "$u"'
    check "Sin restos del mecanismo de primer arranque" '! ls /usr/lib/systemd/system/soia-flatpak-primer-arranque.* /usr/libexec/soia/soia-flatpak-primer-arranque 2>/dev/null'
    check "Remoto Flathub disponible (archivo)" 'test -s /etc/flatpak/remotes.d/flathub.flatpakrepo'
    check "Firefox: políticas sin telemetría ni estudios" 'jq -e ".policies.DisableTelemetry == true and .policies.DisableFirefoxStudies == true" /usr/share/soia/firefox-systemconfig/policies/policies.json'
    check "Firefox: el enlace de tmpfiles lleva a las políticas" 'systemd-tmpfiles --create /usr/lib/tmpfiles.d/soia-firefox.conf && test -s /var/lib/flatpak/extension/org.mozilla.firefox.systemconfig/x86_64/stable/policies/policies.json'

    echo "== SSH (solo en la imagen de pruebas)"
    check "sshd NO habilitado en la imagen (la ISO pública no lo trae)" '[ "$(systemctl is-enabled sshd.service 2>/dev/null)" != enabled ]'
    check "Sin usuarios predefinidos con UID >= 1000" '! awk -F: "\$3 >= 1000 && \$3 < 60000" /etc/passwd /usr/lib/passwd 2>/dev/null | grep -q .'

    echo "== Informe de hardware"
    check "soia-informe-hardware se ejecuta y no deja MACs ni el usuario" 'test -x /usr/bin/soia-informe-hardware && HOME=/tmp/h && mkdir -p /tmp/h && soia-informe-hardware >/dev/null 2>&1 && test -s /tmp/h/informe-hardware-soia.txt && ! grep -qE "([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}" /tmp/h/informe-hardware-soia.txt && grep -q "Procesador" /tmp/h/informe-hardware-soia.txt'
    check "smartctl disponible" 'command -v smartctl'

    echo "== Optimización según el hardware (fase 5)"
    check "zram con zstd (ajuste de SOIA sobre zram-generator)" 'grep -qx "compression-algorithm = zstd" /usr/lib/systemd/zram-generator.conf.d/50-soia.conf'
    check "sysctl para zram (swappiness 180, page-cluster 0)" 'grep -qx "vm.swappiness = 180" /usr/lib/sysctl.d/60-soia-zram.conf && grep -qx "vm.page-cluster = 0" /usr/lib/sysctl.d/60-soia-zram.conf'
    check "soia-perfil.service habilitado y sin red" '[ "$(systemctl is-enabled soia-perfil.service)" = enabled ] && grep -qx "PrivateNetwork=yes" /usr/lib/systemd/system/soia-perfil.service'
    check "Perfil ligero: valores de KDE en /run y escritorio que los lee" 'd=$(mktemp -d) && echo ligero > "$d/p" && PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core perfil --forzar "$d/p" --aplicar "$d" >/dev/null && grep -q "only basic indexing=true" "$d/xdg/baloofilerc" && grep -q /run/soia-perfil/xdg /etc/xdg/plasma-workspace/env/soia-perfil.sh'

    echo "== Base"
    check "bootc presente" 'command -v bootc'
}

echo "---"
run 'cat /usr/lib/os-release'

exit "${fail}"
