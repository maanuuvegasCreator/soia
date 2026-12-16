# Conexiones de red de S.O.I.A.

Qué se conecta a la red en una instalación recién hecha de S.O.I.A., a dónde, cuándo,
para qué y cómo desactivarlo. Es la referencia de `soia-privacy-check`, que viene
instalado en `/usr/share/doc/soia/conexiones.md`.

- **Base revisada:** `ghcr.io/ublue-os/kinoite-main:45`. Desde el 14/12/2026 está construida
  sobre `quay.io/fedora-remix-atomic-desktops-preview/kde:45`.
- **Fecha de revisión:** 2026-12-16.
- **Cómo se ha revisado:** con las fuentes primarias, es decir, los archivos `.spec` y las
  unidades de Fedora 45, los presets de systemd, los manifiestos de Atomic Desktops, los
  scripts de ublue y el código de KDE. Las capas de la imagen de ublue se inspeccionaron
  directamente.
- **Pendiente:** lo marcado **TODO** hay que confirmarlo en una VM real (ver
  [pruebas-virtualbox.md](pruebas-virtualbox.md)).

> **Regla del proyecto:** todo lo que se conecte fuera tiene que estar en este documento y
> en `image/system_files/usr/share/soia/conexiones.list`. CI comprueba que ambos coinciden.
> Si `soia-privacy-check` marca algo en rojo, o se documenta aquí o se elimina.

Leyenda de "Estado en SOIA": **activo** (se ejecuta por defecto), **bajo demanda** (solo si
el usuario hace algo), **inactivo** (instalado pero deshabilitado), **desactivado por SOIA**.

## 1. Lo que S.O.I.A. desactiva

| Qué | Unidad / proceso | Destino | Cuándo | Para qué | Estado en SOIA |
|---|---|---|---|---|---|
| Contador de sistemas de Fedora ("countme") | `rpm-ostree-countme.timer`, proceso `rpm-ostree` | `mirrors.fedoraproject.org` (metalink de cada repo con `countme=1`, con `&countme=N`, donde N es la antigüedad del sistema en tramos de semanas). El User-Agent incluye NAME y VERSION_ID de os-release. | 5 min tras arrancar y luego cada ~3 días; como mucho un envío por semana | Estadísticas de uso de Fedora | **desactivado por SOIA**: timer enmascarado y `countme=0` en todos los `.repo` (`/usr/share/dnf5/repos.d`, `/etc/yum.repos.d`) |

Cómo se hace: `image/build_files/30-privacidad.sh`. Hay que hacer las dos cosas. En F45,
rpm-ostree 2026.3 lee todas las definiciones de repos, y un override en `/etc` con
`countme=0` no basta mientras no llegue el arreglo de upstream ("countme: Use only the
first definition of a repo id").

## 2. Actualizaciones (se mantienen activas)

| Qué | Unidad / proceso | Destino | Cuándo | Para qué | Estado en SOIA | Cómo desactivarlo |
|---|---|---|---|---|---|---|
| Actualización del sistema | `rpm-ostreed-automatic.timer` → `rpm-ostreed-automatic.service`; procesos `rpm-ostree`, `skopeo`, `bootc` | El registro de la imagen instalada: `ghcr.io/<propietario>/soia` (GitHub) | Cada día a las 4:00 (±10 min, `Persistent=true`), solo en redes no medidas | Descarga y prepara la nueva versión (`AutomaticUpdatePolicy=stage`, en `/etc/rpm-ostreed.conf`); se aplica al reiniciar | **activo** (lo habilita ublue) | `sudo systemctl disable --now rpm-ostreed-automatic.timer`, o `AutomaticUpdatePolicy=none` en `/etc/rpm-ostreed.conf` |
| Actualización de Flatpak del sistema | `flatpak-system-update.timer` → `flatpak-system-update.service`; procesos `flatpak`, `flatpak-system-` (helper) | `dl.flathub.org` | 2 min tras arrancar y cada día a las 4:00 (±10 min), solo en redes no medidas | `flatpak update`, `uninstall --unused` y `repair` | **activo** (ublue) | `sudo systemctl disable --now flatpak-system-update.timer` |
| Actualización de Flatpak de usuario | `flatpak-user-update.timer` → `flatpak-user-update.service` (de usuario) | `dl.flathub.org` | Igual que el anterior | Lo mismo para los Flatpak instalados por el usuario | **activo** (ublue, para todos los usuarios) | `sudo systemctl --global disable flatpak-user-update.timer` |
| Discover: comprobar y aplicar actualizaciones | procesos `DiscoverNotifie` (DiscoverNotifier), `plasma-discover` | `dl.flathub.org` (backend Flatpak), LVFS `cdn.fwupd.org` y `fwupd.org` (backend fwupd). Al abrir Discover: `autoconfig.kde.org` (aplicaciones destacadas). | Al iniciar sesión, cada 24 h y al reanudar. Además, `UseUnattendedUpdates=true` en `/etc/xdg/PlasmaDiscoverUpdates` (configuración de Kinoite) lanza actualizaciones desatendidas tras 1 min de inactividad, como mucho cada 3 h, en redes no medidas. | Avisar de actualizaciones y aplicarlas. ublue quita el backend rpm-ostree de Discover, así que el sistema lo actualiza el timer de arriba. | **activo** (sesión gráfica) | `UseUnattendedUpdates=false` en `~/.config/PlasmaDiscoverUpdates`; para que no compruebe nada: Preferencias del sistema → Autoarranque → desactivar "Discover Notifier" |
| Firmware (LVFS) | `fwupd-refresh.timer`; `fwupd.service`, proceso `fwupd` | `cdn.fwupd.org`, `fwupd.org` | Timer: cada hora si se habilita. En la práctica lo consulta Discover (fila anterior). | Metadatos de firmware | timer **inactivo** (solo se habilita en Fedora Server); consultas vía Discover **activas** | `Enabled=false` en `/etc/fwupd/remotes.d/lvfs.conf` |
| Actualización automática con reinicio | `bootc-fetch-apply-updates.timer` | Registro de la imagen | Si se habilita: cada 8 h y **reinicia** el equipo | Alternativa a rpm-ostreed-automatic | **inactivo** | — (no habilitar) |
| Contenedores con auto-update | `podman-auto-update.timer` | Registros de contenedores | Si se habilita | Actualizar contenedores etiquetados | **inactivo** | — |

## 3. Flatpak y Flathub (se mantienen)

| Qué | Unidad / proceso | Destino | Cuándo | Para qué | Estado en SOIA | Cómo desactivarlo |
|---|---|---|---|---|---|---|
| Alta de repositorios Flatpak | `flatpak-add-fedora-repos.service` (contenido sustituido por ublue) | Ninguna conexión prevista: usa el archivo local `/etc/flatpak/remotes.d/flathub.flatpakrepo`. **TODO**: confirmar en VM que `flatpak remote-add` no se conecta. | Una vez, en el primer arranque (marca `/var/lib/flatpak/.ublue-initialized`) | Añade Flathub (activo) y los remotos de Fedora (desactivados) | **activo** (una vez) | `flatpak remote-modify --disable flathub` |
| Apps básicas de S.O.I.A. | `soia-flatpak-primer-arranque.timer` → `soia-flatpak-primer-arranque.service`; proceso `flatpak` | `dl.flathub.org` | 5 min tras el primer arranque. Si falla, reintenta cada 15 min. Al terminar bien deja `/var/lib/soia/flatpak-primer-arranque.hecho` y no vuelve a ejecutarse. | Instala LibreOffice y VLC ([apps.md](apps.md)) | **activo** (una vez) | Antes del primer arranque: `sudo systemctl disable soia-flatpak-primer-arranque.timer` |

## 4. Red básica del sistema

| Qué | Unidad / proceso | Destino | Cuándo | Para qué | Estado en SOIA | Cómo desactivarlo |
|---|---|---|---|---|---|---|
| Gestión de red | `NetworkManager.service`, `NetworkManager-wait-online.service`; proceso `NetworkManager` | Servidor DHCP de la red local | Al conectar | Obtener IP, DNS, etc. | **activo** | — (imprescindible) |
| Comprobación de conectividad | Proceso `NetworkManager`; archivo `/usr/lib/NetworkManager/conf.d/20-connectivity-fedora.conf` | `http://fedoraproject.org/static/hotspot.txt` (**HTTP sin cifrar**) | Cada 300 s por dispositivo conectado | Detectar portales cautivos (wifi de hoteles) y si hay internet | **activo** | `/etc/NetworkManager/conf.d/99-sin-conectividad.conf` con `[connectivity]` y `enabled=false` |
| Módems móviles | `ModemManager.service`; proceso `ModemManager` | Red del operador (si hay módem) | Al detectar un módem | Datos móviles | **activo** (sin efecto si no hay módem) | `sudo systemctl disable --now ModemManager` |
| Resolución DNS | `systemd-resolved.service`; proceso `systemd-resolve` | Los DNS que da la red (DHCP). No hay DNS de reserva compilados en F45 (`-Ddns-servers=`). LLMNR activo: consultas de nombres de una sola palabra a la red local. | Al resolver nombres | DNS | **activo** | LLMNR: `LLMNR=no` en `/etc/systemd/resolved.conf.d/*.conf` |
| Hora | `chronyd.service`; proceso `chronyd` | `2.fedora.pool.ntp.org` (UDP 123) y los NTP que dé el DHCP | Continuo | Mantener la hora correcta | **activo** | Cambiar `pool` en `/etc/chrony.conf`; desactivarlo hace que el reloj se desajuste |
| Ancla DNSSEC | `unbound-anchor.timer`; proceso `unbound-anchor` | Servidores raíz DNS; si no responden, `https://data.iana.org/root-anchors/` | Diario | Actualizar la clave raíz de DNSSEC | **activo si está instalado**. **TODO**: `rpm -q unbound-anchor` en VM. | `sudo systemctl mask unbound-anchor.timer` |
| Descubrimiento en red local (mDNS) | `avahi-daemon.service`, `avahi-daemon.socket`; proceso `avahi-daemon` | Solo red local: 224.0.0.251:5353 | Continuo | Encontrar impresoras y equipos | **activo** | `sudo systemctl mask avahi-daemon.socket avahi-daemon.service`. Afecta a impresoras y KDE Connect. |
| Activación por socket | proceso `systemd` (PID 1) | Solo escucha | — | Abre los puertos de las unidades `.socket` | **activo** | — |

## 5. Escritorio y servicios bajo demanda

| Qué | Unidad / proceso | Destino | Cuándo | Para qué | Estado en SOIA | Cómo desactivarlo |
|---|---|---|---|---|---|---|
| KDE Connect | proceso `kdeconnectd` (autoarranque de sesión) | Solo red local: difusión UDP 1716, TCP 1716–1764 y mDNS | Continuo con la sesión abierta | Emparejar el móvil | **activo** | Preferencias del sistema → Autoarranque → desactivar "KDE Connect" |
| Localización | `geoclue.service`; proceso `geoclue` | `https://api.beacondb.net/v1/geolocate` (wifi/IP). Envío de datos propios desactivado (`submit-data=false`). | Solo cuando una aplicación pide la ubicación a través del portal | Ubicación | **bajo demanda** | `[wifi] enable=false` e `[ip] enable=false` en `/etc/geoclue/geoclue.conf` |
| Informes de fallos de KDE | `drkonqi-sentry-postman.timer` → `drkonqi-sentry-postman.service`; proceso `drkonqi-sentry-` | `autoconfig.kde.org`, el Sentry de KDE, `bugs.kde.org` | Solo si el usuario decide enviar un informe tras un fallo (`Sentry=false` por defecto) | Informes de errores | **bajo demanda** | No enviar informes |
| Impresión | `cups.service`, `cups.socket`; proceso `cupsd` | Local (127.0.0.1:631) y las impresoras de red configuradas. `cups-browsed` viene deshabilitado. | Al imprimir | Imprimir | **activo** (local) | — |
| Telemetría de KDE (KUserFeedback) | — | — | — | — | **desactivada** (por defecto en Plasma: `NoTelemetry`) | — |
| Escritorio remoto | KRdp, Krfb | Red local o internet | Solo si el usuario lo activa | Compartir pantalla | **inactivo** | — |

## 6. Aplicaciones que abre el usuario

Estas solo se conectan cuando el usuario las usa. Se listan para que
`soia-privacy-check` no las marque como desconocidas.

| Aplicación | Proceso | Notas |
|---|---|---|
| Firefox (si se instala desde Flathub) | `firefox` | Navegación. La base ya no incluye navegador (ver [apps.md](apps.md)). **TODO**: revisar su telemetría por defecto y valorar políticas empresariales que la desactiven. |
| LibreOffice | `soffice.bin` | **TODO**: confirmar si la versión de Flathub comprueba actualizaciones por su cuenta. |
| VLC | `vlc` | En el primer uso pregunta si se permite el acceso a red para metadatos (carátulas, etc.). |

## 7. Unidades revisadas que NO se conectan a la red

`fstrim.timer`, `logrotate.timer`, `raid-check.timer`, `systemd-tmpfiles-clean.timer`,
`plocate-updatedb.timer`, `grub-boot-success.timer` (de usuario), `bootloader-update.service`,
`plasma-setup.service` (asistente de primer arranque) y `dnf-makecache.timer`, que está
habilitado pero no se ejecuta en sistemas ostree porque tiene
`ConditionPathExists=!/run/ostree-booted`.

`fedora-atomic-desktop-appstream-cache-refresh.service` ejecuta
`appstreamcli refresh --force`, que debería ser local. **TODO**: confirmarlo en una VM.

## 8. Repositorios de paquetes (solo si se instalan RPM)

Solo se consultan si alguien instala paquetes con `rpm-ostree install` o `dnf5`. Las
actualizaciones normales del sistema vienen de la imagen y no los usan.

| Repositorio | Destino | Notas |
|---|---|---|
| Fedora (`fedora`, `updates`) | `mirrors.fedoraproject.org` y espejos | `countme=0` por S.O.I.A. |
| `fedora-cisco-openh264` | `codecs.fedoraproject.org` | Habilitado en la base |
| negativo17 `fedora-multimedia` | `negativo17.org` | Habilitado por ublue (prioridad 90) |
| COPR `ublue-os/akmods` | `copr.fedorainfracloud.org` | Habilitado por ublue |

## 9. Durante la instalación (ISO)

| Qué | Destino | Notas |
|---|---|---|
| Geolocalización de Anaconda | `https://geoip.fedoraproject.org/city` | Anaconda no la usa cuando hay kickstart, y la ISO de S.O.I.A. lleva uno (salvo con `inst.geoloc-use-with-ks`). **TODO**: confirmar en VM. |
| Cambio de origen a GHCR | Ninguno durante la instalación | El `%post` solo apunta el sistema a `ghcr.io/<propietario>/soia` con `bootc switch --mutate-in-place`, sin descargar nada |

## Cómo comprobarlo uno mismo

```bash
sudo soia-privacy-check                 # compara lo que hay con este documento
systemctl list-timers --all
systemctl --user list-timers --all
sudo ss -tunap                          # conexiones y puertos abiertos
```
