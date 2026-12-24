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
- **Comprobado en VM:** todo lo de este documento se ha contrastado con capturas de tráfico
  (informes en [pruebas/](pruebas/)); ya no queda ningún **TODO**. Si se añade uno, hay que
  confirmarlo en una VM real (ver [pruebas-virtualbox.md](pruebas-virtualbox.md)).

> **Regla del proyecto:** todo lo que se conecte fuera tiene que estar en este documento y
> en `image/system_files/usr/share/soia/conexiones.list`. CI comprueba que ambos coinciden.
> Si `soia-privacy-check` marca algo en rojo, o se documenta aquí o se elimina.

Leyenda de "Estado en SOIA": **activo** (se ejecuta por defecto), **bajo demanda** (solo si
el usuario hace algo), **inactivo** (instalado pero deshabilitado), **desactivado por SOIA**.

## 1. Lo que S.O.I.A. desactiva

| Qué | Unidad / proceso | Destino | Cuándo | Para qué | Estado en SOIA |
|---|---|---|---|---|---|
| Contador de sistemas de Fedora ("countme") | `rpm-ostree-countme.timer`, proceso `rpm-ostree` | `mirrors.fedoraproject.org` (metalink de cada repo con `countme=1`, con `&countme=N`, donde N es la antigüedad del sistema en tramos de semanas). El User-Agent incluye NAME y VERSION_ID de os-release. | 5 min tras arrancar y luego cada ~3 días; como mucho un envío por semana | Estadísticas de uso de Fedora | **desactivado por SOIA**: timer enmascarado y `countme=0` en todos los `.repo` (`/usr/share/dnf5/repos.d`, `/etc/yum.repos.d`) |
| Comprobación de conectividad | Proceso `NetworkManager`; `/usr/lib/NetworkManager/conf.d/20-connectivity-fedora.conf` | `http://fedoraproject.org/static/hotspot.txt` (**HTTP sin cifrar**) | Cada 300 s por cada conexión activa | Detectar portales cautivos (wifi de hoteles) | **desactivado por SOIA**: `/usr/lib/NetworkManager/conf.d/99-soia-sin-conectividad.conf` (`[connectivity]` `enabled=false`). Cómo reactivarla: sección 4. |
| Actualizaciones automáticas duplicadas | `flatpak-system-update.timer`, `flatpak-user-update.timer` (ublue) y las actualizaciones desatendidas de Discover | `dl.flathub.org` | Diario / con la sesión inactiva | Actualizar Flatpak | **desactivado por SOIA**: queda un solo mecanismo (sección 2) |
| Informes de firmware a LVFS | proceso `fwupd` | `https://fwupd.org/lvfs/firmware/report` | Tras actualizar firmware, si el usuario aceptara enviarlo | Estadísticas de éxito de actualizaciones de firmware | **desactivado por SOIA**: `ReportURI` vacío y `AutomaticReports=false` en el remoto LVFS. La descarga de **metadatos** de firmware se mantiene (sección 2). |

Cómo se hace: `image/build_files/30-privacidad.sh` y `35-actualizaciones.sh`. Para countme
hay que hacer las dos cosas: en F45, rpm-ostree 2026.3 lee todas las definiciones de repos,
y un override en `/etc` con `countme=0` no basta mientras no llegue el arreglo de upstream
("countme: Use only the first definition of a repo id").

## 2. Actualizaciones: un solo mecanismo

S.O.I.A. deja **un único mecanismo** de actualizaciones automáticas, que cubre el sistema y
las aplicaciones Flatpak del sistema, con un solo horario y una sola regla de red medida.

| Qué | Unidad / proceso | Destino | Cuándo | Para qué | Estado en SOIA | Cómo desactivarlo |
|---|---|---|---|---|---|---|
| **Actualización automática** (sistema) | `rpm-ostreed-automatic.timer` → `rpm-ostreed-automatic.service`; procesos `rpm-ostree`, `skopeo`, `bootc` | El registro de la imagen instalada: `ghcr.io/<propietario>/soia` (GitHub) | 1 h después de cada arranque y cada día a las 4:00 (±10 min); si el equipo estaba apagado a esa hora, al arrancar. Solo en redes no medidas. (Comprobado en VM: `OnBootSec=1h` y `OnUnitInactiveSec=1d` de Fedora, más `OnCalendar` de ublue) | Descarga, **verifica la firma** y prepara la nueva versión (`AutomaticUpdatePolicy=stage`, en `/etc/rpm-ostreed.conf`); se aplica al reiniciar | **activo** | `sudo systemctl disable --now rpm-ostreed-automatic.timer` (desactiva también la de Flatpak) |
| **Actualización automática** (Flatpak) | `soia-flatpak-actualizar.service` (lo lanza el anterior al terminar bien, con `OnSuccess=`); procesos `flatpak`, `flatpak-system-` (helper) | `dl.flathub.org` | Justo después de la del sistema, solo en redes no medidas | `flatpak update` y `uninstall --unused` de los Flatpak **del sistema y de cada usuario** (estos, ejecutados como ese usuario con `runuser`), y `flatpak preinstall` (aplica la lista de aplicaciones de la versión nueva) | **activo** | Igual que la fila anterior |
| Timers de Flatpak de ublue | `flatpak-system-update.timer` → `flatpak-system-update.service`; `flatpak-user-update.timer` → `flatpak-user-update.service` (de usuario) | `dl.flathub.org` | — | Lo mismo que la fila anterior, por separado | **desactivado por SOIA** (`disable` + preset `05-soia.preset`) | — (se reactivan con `systemctl enable`) |
| Discover: avisos de actualizaciones | procesos `DiscoverNotifie` (DiscoverNotifier), `plasma-discover` | `dl.flathub.org` (backend Flatpak), LVFS `cdn.fwupd.org` (backend fwupd). Al abrir Discover: `autoconfig.kde.org` (aplicaciones destacadas). | Al iniciar sesión, cada 24 h y al reanudar | **Solo avisar**: las actualizaciones desatendidas están desactivadas (`UseUnattendedUpdates=false` en `/etc/xdg/PlasmaDiscoverUpdates`) | **activo** (solo comprobación) | Para que no compruebe nada: Preferencias del sistema → Autoarranque → desactivar "Discover Notifier" |
| Firmware (LVFS): metadatos | `fwupd-refresh.timer`; `fwupd.service`, proceso `fwupd` | `cdn.fwupd.org` | Timer: cada hora si se habilita. En la práctica lo consulta Discover (fila anterior). | Saber si hay firmware nuevo (seguridad) | timer **inactivo** (solo se habilita en Fedora Server); consultas vía Discover **activas**. Informes: **desactivados** (sección 1). | `Enabled=false` en el remoto LVFS (`/etc/fwupd/remotes.d/lvfs.conf`) |
| Actualización automática con reinicio | `bootc-fetch-apply-updates.timer` | Registro de la imagen | Si se habilitara: cada 8 h y **reinicia** el equipo | Alternativa a rpm-ostreed-automatic | **desactivado por SOIA** (enmascarado): S.O.I.A. nunca reinicia por su cuenta; la actualización se aplica en el siguiente arranque | — |
| Contenedores con auto-update | `podman-auto-update.timer` | Registros de contenedores | Si se habilita | Actualizar contenedores etiquetados | **inactivo** | — |

**Por qué este y no los otros dos.** La base traía tres mecanismos a la vez:
`rpm-ostreed-automatic` (sistema), los timers de Flatpak de ublue (aplicaciones) y las
actualizaciones desatendidas de Discover (aplicaciones y firmware). Se elige
`rpm-ostreed-automatic` porque es el más fiable:

- Es el mecanismo de Fedora para sistemas ostree/bootc: funciona sin sesión gráfica, como
  servicio del sistema, y es el único de los tres que actualiza **el sistema**. ublue quita
  el backend rpm-ostree de Discover, así que Discover no puede hacerlo.
- La actualización es **atómica**: se prepara en segundo plano (`AutomaticUpdatePolicy=stage`),
  se aplica en el siguiente arranque que haga el usuario (**S.O.I.A. nunca reinicia por su
  cuenta**) y se puede deshacer con un botón (`soia-version volver`), que
  además la deja en pausa 7 días (decisión 66). Verifica la firma con `policy.json` (ver [firma.md](firma.md)).
- Su timer se dispara 1 h después de cada arranque y a diario (4:00), es `Persistent=true`
  (si el equipo estaba apagado, se hace al arrancar) y respeta las redes medidas (condición
  que añade ublue).
- Discover desatendido depende de que haya una sesión abierta e inactiva; los timers de
  Flatpak de ublue no cubren el sistema y el de usuario se ejecuta por separado para cada
  usuario.

S.O.I.A. le **encadena** la actualización de Flatpak (`OnSuccess=` en
`/usr/lib/systemd/system/rpm-ostreed-automatic.service.d/50-soia-flatpak.conf`), de modo que
un único horario y una única regla de red medida cubren el sistema y las aplicaciones.
Consecuencias:

- También se actualizan los Flatpak instalados **por usuario** (`flatpak --user`): el
  servicio recorre los usuarios con una instalación propia (`~/.local/share/flatpak`) y los
  actualiza **como ese usuario**. El público de S.O.I.A. no es técnico: nadie tiene que
  acordarse de actualizar nada.
- Si la actualización del sistema falla ese día (p. ej. sin red), tampoco se actualizan los
  Flatpak hasta el día siguiente.

Registro: `journalctl -u rpm-ostreed-automatic.service -u soia-flatpak-actualizar.service`.

## 3. Flatpak y Flathub (se mantienen)

| Qué | Unidad / proceso | Destino | Cuándo | Para qué | Estado en SOIA | Cómo desactivarlo |
|---|---|---|---|---|---|---|
| Alta de repositorios Flatpak | `flatpak-add-fedora-repos.service` (contenido sustituido por ublue) | Ninguna: usa el archivo local `/etc/flatpak/remotes.d/flathub.flatpakrepo`. **Comprobado en VM** (17/12/2026): se ejecuta antes de que haya red y la primera consulta a Flathub llega con la preinstalación. | Una vez, en el primer arranque (marca `/var/lib/flatpak/.ublue-initialized`) | Añade Flathub (activo) y los remotos de Fedora (desactivados) | **activo** (una vez) | `flatpak remote-modify --disable flathub` |
| Aplicaciones que vienen con el sistema | `soia-flatpak-preinstall.timer` → `soia-flatpak-preinstall.service`; proceso `flatpak` | `dl.flathub.org` | 3 min después de cada arranque, solo en redes no medidas. Sin conexión, o si falla, reintenta a los 30 s y cada vez más espaciado, hasta cada 15 min. Si no falta nada, no instala nada, pero **sí consulta Flathub**: una conexión HTTPS corta a `dl.flathub.org` (unos 2 KB enviados) para leer el índice, en cada arranque (comprobado con captura de tráfico el 17/12/2026). | `flatpak preinstall`: instala Firefox, LibreOffice y VLC ([apps.md](apps.md)). Respeta las que el usuario desinstale. | **activo** | `sudo systemctl disable soia-flatpak-preinstall.timer` |

### Modelos de IA local (se añade con la fase 2)

| Qué | Unidad / proceso | Destino | Cuándo | Para qué | Estado en SOIA | Cómo desactivarlo |
|---|---|---|---|---|---|---|
| Modelo de IA del equipo | `soia-modelos.timer` → `soia-modelos.service`; proceso `skopeo` | `ghcr.io` (y `pkg-containers.githubusercontent.com`, donde GitHub sirve los archivos) | 1 min después de arrancar, **solo si falta** el modelo del nivel elegido para este equipo y en redes no medidas; sin conexión, reintenta a los 30 s y cada vez más espaciado, hasta cada 15 min. Si el modelo ya está, no se conecta a nada. | Descargar el modelo Qwen3 que cabe en el equipo (1,8 a 9 GB), publicado por S.O.I.A. como artefacto OCI en el mismo paquete que la imagen (etiqueta `modelo-<nivel>`), **firmado con nuestra clave**: la política de firmas lo rechaza si la firma no es válida, y además se comprueba su SHA256 contra `/usr/share/soia/modelos.toml` antes de activarlo (decisión 35). Lo hace el sistema, nunca el agente (que va sin red). | **activo** | `sudo systemctl disable --now soia-modelos.timer` (la IA queda sin modelo y no arranca) |
| Voz y escucha de la IA (solo si la persona las activa) | `soia-modelos.service` (lo lanza `soia-ia voz activar` al pulsar «Activar la voz» en el Asistente); proceso `skopeo` | `ghcr.io` (y `pkg-containers.githubusercontent.com`) | **Nunca por defecto.** Solo después de que la persona pulse «Activar la voz», que enseña antes cuánto ocupa; luego, como el modelo del chat: solo si falta y en redes no medidas. | Descargar los modelos de voz y de escucha del nivel que cabe (unos 650 MiB sin GPU, hasta 3,4 GiB con GPU), etiquetas `voz-<nivel>` y `escucha-<nivel>` del mismo paquete, **firmados con nuestra clave** y con el SHA256 de sus dos archivos comprobado contra `voz.toml` y `escucha.toml` (decisión 51). | **inactivo** hasta activarla | En el Asistente, página «Voz» → «Desactivar la voz y borrar sus modelos» (o `soia-ia voz desactivar`) |
| Modelo de la búsqueda de documentos (solo si la persona la activa) | `soia-modelos.service` (lo lanza `soia-ia busqueda activar`); proceso `skopeo` | `ghcr.io` (y `pkg-containers.githubusercontent.com`) | **Nunca por defecto.** Solo después de que la persona active la búsqueda; luego, como el modelo del chat: solo si falta y en redes no medidas. | Descargar el modelo que convierte texto en vectores (Nomic Embed Text v2 MoE, unos 490 MiB), etiqueta `busqueda-<nivel>` del mismo paquete, **firmado con nuestra clave** y con su SHA256 comprobado contra `busqueda.toml` (decisión 56). Los documentos no salen nunca: los lee el agente, sin red. | **inactivo** hasta activarla | `soia-ia busqueda desactivar` (para la búsqueda y borra su modelo) |
| Aplicaciones que pide la persona al asistente (fase 4) | `soia-instalador.socket` → `soia-instalador.service`; proceso `flatpak` | `dl.flathub.org` (la misma conexión que las actualizaciones de Flatpak) | **Solo cuando la persona lo pide** («instala GIMP») o «actualiza los programas») y pulsa «Hacerlo» en el asistente; para mostrar la propuesta, consulta el índice de Flathub (nombre, versión y tamaño, o qué tiene versión nueva). Sin peticiones no hay proceso: lo arranca su socket Unix y termina a los 2 minutos. | `flatpak install`, `update` o `uninstall --system` de **una** aplicación de Flathub con argumentos fijos (decisiones 43 y 73). El agente sigue sin red: le pasa al instalador un identificador validado, y polkit decide si quien lo pide puede instalar (como con Flatpak y Discover). | **activo** (bajo demanda) | `soia-ia apagar` (apaga toda la IA) o `sudo systemctl disable --now soia-instalador.socket` |
| Prueba de internet que pide la persona al asistente (fase 10) | `systemd-resolved.service`; proceso `systemd-resolve` | Los DNS que da la red, los mismos de siempre | **Solo cuando la persona pregunta por su conexión** («no me va internet») y el equipo está bien conectado al router. Sin preguntas, no se hace. | Saber si el DNS responde: busca la dirección de `ghcr.io`, el servidor de las actualizaciones. No se conecta a él. El nombre es fijo y el agente sigue sin red: se lo pide al servicio de DNS por su socket local (decisión 69). | **bajo demanda** | `soia-ia apagar` (apaga toda la IA) |

## 4. Red básica del sistema

| Qué | Unidad / proceso | Destino | Cuándo | Para qué | Estado en SOIA | Cómo desactivarlo |
|---|---|---|---|---|---|---|
| Gestión de red | `NetworkManager.service`, `NetworkManager-wait-online.service`; proceso `NetworkManager` | Servidor DHCP de la red local | Al conectar | Obtener IP, DNS, etc. | **activo** | — (imprescindible) |
| Comprobación de conectividad | Proceso `NetworkManager` | `http://fedoraproject.org/static/hotspot.txt` | — | Detectar portales cautivos | **desactivado por SOIA** (sección 1); cómo reactivarla, debajo de esta tabla | — |
| Módems móviles | `ModemManager.service`; proceso `ModemManager` | Red del operador (si hay módem) | Al detectar un módem | Datos móviles | **activo** (sin efecto si no hay módem) | `sudo systemctl disable --now ModemManager` |
| Resolución DNS | `systemd-resolved.service`; proceso `systemd-resolve` | Los DNS que da la red (DHCP). No hay DNS de reserva compilados en F45 (`-Ddns-servers=`). LLMNR activo: consultas de nombres de una sola palabra a la red local. | Al resolver nombres | DNS | **activo** | LLMNR: `LLMNR=no` en `/etc/systemd/resolved.conf.d/*.conf` |
| Hora | `chronyd.service`; proceso `chronyd` | `2.fedora.pool.ntp.org` (UDP 123) y los NTP que dé el DHCP | Continuo | Mantener la hora correcta | **activo** | Cambiar `pool` en `/etc/chrony.conf`; desactivarlo hace que el reloj se desajuste |
| Ancla DNSSEC | `unbound-anchor.timer`; proceso `unbound-anchor` | Servidores raíz DNS; si no responden, `https://data.iana.org/root-anchors/` | Diario | Actualizar la clave raíz de DNSSEC | **activo** (instalado; timer habilitado, comprobado en VM el 16/12/2026) | `sudo systemctl mask unbound-anchor.timer` |
| Descubrimiento en red local (mDNS) | `avahi-daemon.service`, `avahi-daemon.socket`; proceso `avahi-daemon` | Solo red local: 224.0.0.251:5353 | Continuo | Encontrar impresoras y equipos. También se lo pregunta el asistente si se le habla de la impresora y no hay ninguna añadida (`lpstat -e`). | **activo** | `sudo systemctl mask avahi-daemon.socket avahi-daemon.service`. Afecta a impresoras y KDE Connect. |
| Activación por socket | proceso `systemd` (PID 1) | Solo escucha | — | Abre los puertos de las unidades `.socket` | **activo** | — |

### Reactivar la comprobación de conectividad (wifi de hotel con portal)

Sin la comprobación, el sistema no detecta solo las redes con portal de acceso (hoteles,
aeropuertos) y no abre la página de inicio de sesión. Dos opciones:

- **Puntual (recomendada):** abrir en el navegador una página sin HTTPS, por ejemplo
  `http://neverssl.com`. La red redirige a su portal.
- **Volver a activarla** (envía de nuevo la petición a `fedoraproject.org` cada 5 min):
  ```bash
  printf '[connectivity]\nenabled=true\n' | sudo tee /etc/NetworkManager/conf.d/99-conectividad.conf
  sudo systemctl reload NetworkManager
  ```
  Para desactivarla otra vez: `sudo rm /etc/NetworkManager/conf.d/99-conectividad.conf`
  y `sudo systemctl reload NetworkManager`. Los archivos de `/etc` tienen prioridad sobre
  los de `/usr/lib`.

## 5. Escritorio y servicios bajo demanda

| Qué | Unidad / proceso | Destino | Cuándo | Para qué | Estado en SOIA | Cómo desactivarlo |
|---|---|---|---|---|---|---|
| KDE Connect | proceso `kdeconnectd` (autoarranque de sesión) | Solo red local: difusión UDP 1716, TCP 1716–1764 y mDNS | Continuo con la sesión abierta | Emparejar el móvil | **activo** | Preferencias del sistema → Autoarranque → desactivar "KDE Connect" |
| Localización | `geoclue.service`; proceso `geoclue` | `https://api.beacondb.net/v1/geolocate` (wifi/IP). Envío de datos propios desactivado (`submit-data=false`). | Solo cuando una aplicación pide la ubicación a través del portal, o si la persona elige su ubicación en Preferencias del sistema → Ciclo de día y noche. La luz nocturna de KDE la pedía al encenderla; aquí va por horario (`/etc/xdg/knighttimerc`, decisión 79). | Ubicación | **bajo demanda** | `[wifi] enable=false` e `[ip] enable=false` en `/etc/geoclue/geoclue.conf` |
| Informes de fallos de KDE | `drkonqi-sentry-postman.timer` → `drkonqi-sentry-postman.service`; proceso `drkonqi-sentry-` | `autoconfig.kde.org`, el Sentry de KDE, `bugs.kde.org` | Solo si el usuario decide enviar un informe tras un fallo (`Sentry=false` por defecto) | Informes de errores | **bajo demanda** | No enviar informes |
| Impresión | `cups.service`, `cups.socket`; proceso `cupsd` | Local (127.0.0.1:631) y las impresoras de red configuradas. `cups-browsed` viene deshabilitado. | Al imprimir | Imprimir | **activo** (local) | — |
| Telemetría de KDE (KUserFeedback) | — | — | — | — | **desactivada** (por defecto en Plasma: `NoTelemetry`) | — |
| Escritorio remoto | KRdp, Krfb | Red local o internet | Solo si el usuario lo activa | Compartir pantalla | **inactivo** | — |
| Servidor SSH | `sshd.service`; procesos `sshd`, `sshd-session` | Solo escucha (puerto 22) | Solo si se activa | Acceso remoto por consola | **inactivo** en el sistema y en la ISO pública. Solo lo activa el **disco de pruebas** de CI (`vm.toml`, argumento `systemd.wants=sshd.service`) | — |

## 6. Aplicaciones que abre el usuario

Estas solo se conectan cuando el usuario las usa. Se listan para que
`soia-privacy-check` no las marque como desconocidas.

| Aplicación | Proceso | Notas |
|---|---|---|
| Firefox (preinstalado, Flatpak) | `firefox` | Navegación. **Telemetría y estudios desactivados** con políticas de empresa (`DisableTelemetry`, `DisableFirefoxStudies`; además sin contenido patrocinado ni recomendaciones de Mozilla): ver [apps.md](apps.md). El envío automático de informes de fallos en segundo plano viene desactivado de fábrica (`browser.crashReports.unsubmittedCheck.autoSubmit2=false`); si Firefox se cierra por un fallo, el usuario decide en un diálogo si lo envía. Comprobado en VM (17/12/2026): `about:policies` muestra las cinco políticas como activas y el perfil queda con el identificador "canario" de telemetría (`c0ffeec0-ffee-c0ff-eec0-ffeec0ffeec0`), que Firefox usa cuando `DisableTelemetry` está activa. |
| LibreOffice (preinstalado, Flatpak) | `soffice.bin` | **Sin telemetría que desactivar** (comprobado en el código): la versión de Flathub se compila sin comprobación de actualizaciones (`--enable-online-update` no se usa) y sin informes de fallos (`--enable-breakpad` no se usa). Solo se conecta si el usuario abre un enlace o usa una función en línea. |
| VLC (preinstalado, Flatpak) | `vlc` | En el primer uso pregunta si se permite el acceso a red para metadatos (carátulas, etc.). |

## 7. Unidades revisadas que NO se conectan a la red

`fstrim.timer`, `logrotate.timer`, `raid-check.timer`, `systemd-tmpfiles-clean.timer`,
`plocate-updatedb.timer`, `grub-boot-success.timer` (de usuario), `bootloader-update.service`,
`plasma-setup.service` (asistente de primer arranque; **enmascarado** por S.O.I.A. desde el 17/12/2026), `soia-ia-llama.service` (motor de IA local: **sin red impuesto por systemd**, `PrivateNetwork=yes`, `IPAddressDeny=any`, `RestrictAddressFamilies=AF_UNIX`; escucha solo en el socket Unix interno `/run/soia-ia-motor/llama.sock`), `soia-ia-llama.socket` y `soia-ia-proxy.service` (carga bajo demanda: el socket Unix `/run/soia-ia/llama.sock` arranca el motor con la primera petición y el puente, también con `PrivateNetwork=yes`, `IPAddressDeny=any` y solo `AF_UNIX`, lo para tras 10 minutos sin uso), `soia-ia-voz.service`, `soia-ia-voz.socket` y `soia-ia-voz-proxy.service` (voz de la IA, decisión 46: el mismo `llama-server` con un modelo de texto a voz, con el mismo aislamiento y la misma carga bajo demanda que el motor, en el socket Unix `/run/soia-ia/voz.sock`; el audio se reproduce en el equipo con PipeWire y no sale de él), `soia-ia-escucha.service`, `soia-ia-escucha.socket` y `soia-ia-escucha-proxy.service` (escucha de la IA, decisión 47: el mismo `llama-server` con un modelo de voz a texto, con el mismo aislamiento y la misma carga bajo demanda, en el socket Unix `/run/soia-ia/escucha.sock`; el servicio no tiene micrófono: graba `soia-escuchar`, el programa de la persona, solo cuando ella lo pide, y la grabación va en memoria por ese socket, sin guardarse en disco), `soia-ia-busqueda.service`, `soia-ia-busqueda.socket` y `soia-ia-busqueda-proxy.service` (búsqueda de documentos, decisión 56: el mismo `llama-server` con un modelo que convierte texto en vectores, con el mismo aislamiento y la misma carga bajo demanda, en el socket Unix `/run/soia-ia/busqueda.sock`; con `ProtectHome=yes` no ve las carpetas de nadie: los documentos los lee el agente de cada persona y aquí solo llega texto), `soia-agente.service` (agente de IA, servicio de usuario: `PrivateNetwork=yes` y solo `AF_UNIX`; habla con el motor por ese socket y con la interfaz por `$XDG_RUNTIME_DIR/soia/agente.sock`) y `dnf-makecache.timer`, que está
habilitado pero no se ejecuta en sistemas ostree porque tiene
`ConditionPathExists=!/run/ostree-booted`.

`fedora-atomic-desktop-appstream-cache-refresh.service` ejecuta
`appstreamcli refresh --force`: **local** (comprobado en VM el 17/12/2026: se ejecuta en el primer
arranque antes de que haya red y no aparece ninguna conexión suya en la captura de tráfico).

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
| Geolocalización de Anaconda | `https://geoip.fedoraproject.org/city` | **Desactivada** con `inst.geoloc=0` en el menú de la ISO (`image/installer/iso.yaml`; lo exige `check_iso_publica.py`). Comprobado el 16/12/2026: sin ese parámetro Anaconda la consultaba igualmente (DNS y HTTPS a los 5 min de arrancar), porque el kickstart parcial (`interactive-defaults.ks`) no cuenta como kickstart completo. |
| Hora del instalador | `2.fedora.pool.ntp.org` (UDP 123) | `chronyd` del entorno del instalador, igual que en el sistema instalado (sección de servicios). Solo mientras dura la instalación. |
| Imagen del sistema | Ninguno durante la instalación | La imagen va dentro de la ISO (`containers-storage`) y el kickstart deja el sistema apuntando a `ghcr.io/<propietario>/soia` (`bootc --target-imgref`), sin descargar nada. |

## Cómo comprobarlo uno mismo

Sin terminal: menú de inicio → **Centro de S.O.I.A.** → **Privacidad** (decisión 71). En la terminal:

```bash
sudo soia-privacy-check                 # compara lo que hay con este documento
systemctl list-timers --all
systemctl --user list-timers --all
sudo ss -tunap                          # conexiones y puertos abiertos
```
