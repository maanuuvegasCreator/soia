# Cierre de la Fase 1 — 17 de diciembre de 2026

**Resultado:** los 10 puntos del cierre, hechos y comprobados en VM. Quedan dos cosas fuera de
nuestras manos: la **prueba en hardware real (Jorge)** y una **decisión de Manu** sobre el aviso
de primer inicio de Firefox. Hay además un ⚠️ de entorno: `toolbox create` congela la VM del
disco de pruebas (ver punto 1). **La Fase 1 no está validada:** eso solo lo hacen Manu o
Jorge (sección 5).

Sigue a la prueba del 16/12 ([informe](2026-12-16-informe.md)): cierra su ❌ (6.7) y sus ⚠️.

| | |
|---|---|
| **ISO probada** | `soia-0.1.0.20261216-x86_64.iso` de **image-builder**: la del CI de `35083f4` (SHA256 `b19c47a2…a1a020`, con `enforcing=0` puesto a mano en GRUB) y la del CI de `cec8dd3` (SHA256 `3545f366…d20a53`, sin tocar nada salvo `inst.geoloc=0`, que ya va en el menú desde este cierre) |
| **Disco de pruebas** | VMDK del CI de `35083f4` (`SOIA-auto`), actualizado con `bootc upgrade` a la imagen de `cec8dd3` |
| **Entorno** | VirtualBox 7.2 en Windows 11, EFI, 4 CPU, 8 GB, red NAT |
| **Cómo** | `SOIA-pruebas`: instalación real desde la ISO, con teclado y, por primera vez, **con ratón** (ventana de VirtualBox). `SOIA-auto`: SSH con la clave de pruebas. Tráfico capturado con `nictrace`. Instantánea antes de cada prueba destructiva. |

## 1. Los 10 puntos

✅ hecho y comprobado · ⚠️ parcial o pendiente de otra persona · ❌ fallo

| # | Punto | | Prueba |
|---|---|---|---|
| 1 | Política de firmas estricta (fallo 6.7) | ✅ ⚠️ | `policy.json`: `default: reject`; solo nuestra imagen (firma obligatoria), `quay.io/toolbx-images` (firma obligatoria) y `registry.fedoraproject.org/fedora-toolbox` (Fedora no la firma con sigstore; comprobado con `cosign tree`). En `SOIA-auto`: `bootc switch --enforce-container-sigpolicy quay.io/fedora/fedora-bootc:45` → **rechazado por la política**; `ghcr.io/ublue-os/kinoite-main:45` → **rechazado**; `bootc upgrade` a nuestra imagen → **OK** (`ostree-image-signed`). Política por usuario (`~/.config/containers/policy.json`): permite a ese usuario descargar con podman y **no afecta a bootc** (root sigue rechazando); documentado en [firma.md](../firma.md). Prueba de humo del CI: falla si el default no es `reject` o hay registros de más. Regla del agente en `CLAUDE.md` y decisión 24. ⚠️ `toolbox create`: la política **lo permite** (empieza a descargar `fedora-toolbox`), pero la VM `SOIA-auto` se congela durante la descarga (3 veces de 3, sin escribir en disco; [captura](capturas/2026-12-17-auto-congelada-toolbox.png)); ver sección 3. |
| 2 | Ninguna contraseña en el repo | ✅ | Regla en `CLAUDE.md` (decisión 25). El disco de pruebas no tiene contraseña: usuario `soia` solo con clave SSH y `sudo` sin contraseña en un archivo que solo lleva ese disco (comprobado en `SOIA-auto`: contraseña bloqueada, `sudo -n` funciona). El CI falla si un `.toml` lleva contraseña (`check_iso_publica.py`, con prueba negativa). La contraseña nueva del usuario `prueba` de `SOIA-pruebas` está solo en `%USERPROFILE%\soia-claves\vms.txt`; se tecleó en la VM leyéndola de ese archivo, sin mostrarla. Instantánea nueva: `SOIA-pruebas-instalada-v2`. |
| 3 | Primer arranque sin preguntas repetidas | ✅ | `plasma-setup.service` enmascarado (decisión 26; prueba de humo). Tras instalar, el primer arranque va **directo** a la pantalla de inicio de sesión ([captura](capturas/2026-12-17-primer-arranque-sin-asistente.png)). Al entrar solo aparece el "Centro de bienvenida" de KDE, que informa y no pregunta nada ([captura](capturas/2026-12-17-escritorio-primera-sesion.png)). |
| 4 | Marca SOIA en el instalador | ✅ | Logotipo provisional "SOIA" en la barra lateral y "INSTALACIÓN DE SOIA 45" ([captura](capturas/2026-12-17-instalador-logo-soia.png), [resumen](capturas/2026-12-17-instalador-resumen.png)). No se reconstruye ningún paquete de Fedora: el contenedor instalador (`image/installer/`, solo existe dentro de la ISO) sustituye `sidebar-logo.png` y añade `/.buildstamp` con `Product=SOIA`. |
| 5 | TODO 4.7 y 5.10 de conexiones | ✅ | **4.7:** sí, la preinstalación consulta Flathub en cada arranque aunque no falte nada (1 conexión HTTPS corta a `dl.flathub.org`, ~2 KB); documentado. **5.10:** `flatpak remote-add` no se conecta; appstream es local. **Geolocalización de Anaconda:** lo documentado era **incorrecto**: con el kickstart parcial Anaconda **sí** consultaba `geoip.fedoraproject.org` (DNS + HTTPS a los 5 min). Corregido con `inst.geoloc=0` en el menú de la ISO (lo exige `check_iso_publica.py`) y comprobado: instalación completa sin ninguna conexión TCP, solo NTP. `docs/conexiones.md` ya no tiene ningún TODO. Ningún cambio afecta a la red del **sistema instalado** (solo al instalador), así que no se repitió la captura de 30 min; aun así el primer arranque de la segunda instalación quedó capturado. |
| 6 | Generador de ISO: osbuild/image-builder | ✅ | ISO `generic-iso` desde el contenedor instalador (Anaconda instalado con `dnf`, que comprueba GPG). Construye en el CI (`35083f4` y `cec8dd3`, todos los jobs en verde). Fallo encontrado y corregido: el entorno del instalador no arrancaba con SELinux en `enforcing` ("Failed to allocate manager object"); va en permisivo **solo** en el instalador, como la ISO oficial de Fedora (`enforcing=0`, `cec8dd3`). **Retirados:** el job `iso-bib`, `iso.toml` y `--force-repo` (sin GPG). `just build-iso` usa ya image-builder. `bootc-image-builder` queda solo para el disco de pruebas. La excepción `ubuntu-24.04` **se mantiene**: osbuild/osbuild#2579 sigue abierta. |
| 7 | Instalación completa desde la ISO nueva | ✅ | Dos instalaciones desde `SOIA-pruebas-vacia`: en español (ISO de `35083f4`) y en **inglés** (ISO de `cec8dd3`, arranca sin editar nada). Teclado, idioma y zona preseleccionados; usuario creado; disco elegido a mano; "¡Completado!" ([captura](capturas/2026-12-17-instalador-completado.png)); arranca "SOIA 0.1.0 (Fedora 45 KDE)". |
| 8 | Lo que necesitaba ratón (VM con ventana) | ✅ | **Dolphin:** un clic selecciona sin abrir ([captura](capturas/2026-12-17-dolphin-un-clic-proyectos.png)) y el doble clic abre ([captura](capturas/2026-12-17-dolphin-doble-clic-abre.png)). **Firefox:** `about:policies` muestra las 5 políticas **activas** ([captura](capturas/2026-12-17-firefox-about-policies.png)) y el perfil queda con el identificador "canario" de telemetría ([captura](capturas/2026-12-17-firefox-politicas-y-canario.png)); ver sección 4. **LibreOffice Writer:** menús en español, idioma "Español (España)", subraya "prueva" y "corector" y sugiere "prueba" ([captura](capturas/2026-12-17-writer-corrector-es.png)). **Cambios del usuario:** tema oscuro y otro fondo, cerrar sesión, volver a entrar → **se mantienen** ([captura](capturas/2026-12-17-cambios-se-mantienen-tras-sesion.png)); después se dejó como estaba. **Fondo SOIA** en inicio de sesión ([captura](capturas/2026-12-17-fondo-inicio-sesion.png)), escritorio ([captura](capturas/2026-12-17-escritorio-barra.png)) y bloqueo ([captura](capturas/2026-12-17-fondo-bloqueo.png)). **Barra** abajo, a todo lo ancho (no flotante), menú a la izquierda. **2.5:** instalando en inglés, el sistema queda en inglés ([instalador](capturas/2026-12-17-instalador-en-ingles.png), [inicio de sesión](capturas/2026-12-17-inicio-sesion-en-ingles.png)). **4.6:** ✅ tras corregir un fallo (sección 2, punto 3): ver la tabla siguiente. |
| 9 | Hardware real | ✅ ⚠️ | `/usr/bin/soia-informe-hardware` en la imagen (shellcheck, prueba de humo, `smartmontools`). Probado en `SOIA-auto`: genera `~/informe-hardware-soia.txt` (permisos 600) sin números de serie, sin MAC (0), sin nombre de usuario ni de equipo. Guía: [hardware-real.md](hardware-real.md). **No se ha escrito en ningún disco ni USB.** USB detectado en el equipo: **ninguno** (solo el NVMe interno, disco 0). ⚠️ La prueba la hace Jorge (sección 5). |
| 10 | Informe y progreso | ✅ | Este informe y `progress/roadmap.yml`. La Fase 1 **no** se marca como validada. |

### Otros puntos de la lista de VirtualBox que quedaban abiertos

| # | Punto | | Prueba |
|---|---|---|---|
| 1.9 | Primer arranque sin repetir preguntas | ✅ | Ver punto 3. |
| 3.5 / 3.7 | Doble clic; los cambios del usuario se mantienen | ✅ | Ver punto 8. |
| 4.2 | Las aplicaciones abren en español | ✅ | Firefox y LibreOffice Writer abiertos desde el menú (VLC solo instalado, no abierto). |
| 4.6 | Sin red en el primer arranque, se completa después | ✅ | Instalación en inglés con el cable **desconectado** en el primer arranque. Con la imagen tal cual, la preinstalación **se saltaba** y no se reintentaba (fallo). Con la corrección aplicada en la VM (drop-in idéntico al cambio del repo): sin red queda en "activating (auto-restart)" ([captura](capturas/2026-12-17-preinstalacion-sin-red-reintenta.png)); al reconectar, el reintento automático descarga ~420 MB de `dl.flathub.org` (única conexión a Flathub de toda la captura). No se pudo ver `flatpak list` porque la pantalla se bloqueó sola y las órdenes tecleadas contaron como intentos fallidos (`faillock`). |
| 6.6 | Volver a la versión anterior | ✅ | En `SOIA-auto`: `bootc upgrade` (verifica la firma) → reinicio en `ee44324d…` con `56278bf8…` como "Rollback" → `bootc rollback` → reinicio en `56278bf8…`, 0 unidades fallidas. |

## 2. Fallos encontrados y corregidos en este cierre

1. **Geolocalización de Anaconda** (privacidad): se hacía aunque la documentación decía que no.
   `inst.geoloc=0` en el menú y comprobación en CI. Verificado con captura de tráfico.
2. **ISO de image-builder sin arrancar** por SELinux en el entorno del instalador.
   `enforcing=0` solo en el instalador (`cec8dd3`). Verificado con la ISO del CI.
3. **Preinstalación de aplicaciones sin red** (4.6): sin conexión, el servicio se saltaba
   ("exec-condition") y, aun dejándolo pasar, `flatpak preinstall` responde "Nothing to do";
   en ambos casos no se reintentaba hasta el siguiente arranque. Ahora falla a propósito sin
   conexión y se reintenta cada 15 min (decisión 29, prueba de humo nueva). Comprobado en VM; la imagen con el cambio la construye el CI de este commit.
4. **Documentación desfasada:** `CLAUDE.md` decía que la política de firmas "solo añade
   entradas" (ya no, decisión 23); `image/README.md` mencionaba el usuario de pruebas con
   contraseña; la guía de VirtualBox describía plasma-setup y la ISO antigua.

## 3. Lo que queda abierto

- ⚠️ **`toolbox create` congela la VM del disco de pruebas** (`SOIA-auto`, VMDK del CI): tres de
  tres veces la VM deja de responder y de escribir en disco durante la descarga de
  `fedora-toolbox`. La política de firmas **no** es la causa (la descarga empieza y avanza).
  Pasa solo en ese disco (VMDK de `bootc-image-builder`); falta repetirlo en una instalación
  desde la ISO o en hardware real (punto H del informe de Jorge) para saber si es de VirtualBox.
- **Firefox, aviso de primer inicio** (decisión de Manu, sección 4).
- **Instantáneas antiguas de `SOIA-pruebas`** (`SOIA-pruebas-instalada` y
  `SOIA-pruebas-actualizada`): contienen la contraseña antigua, que sigue en el historial de git
  (commit `cf4144d`; el ruleset impide reescribirlo). Ya no se usa en ningún sitio. Se pueden
  borrar cuando Manu quiera: `VBoxManage snapshot SOIA-pruebas delete SOIA-pruebas-actualizada`
  y luego `... delete SOIA-pruebas-instalada`.

## 4. Decisión pendiente (Manu): aviso de primer inicio de Firefox

La primera vez, Firefox muestra sus condiciones de uso con el texto "Firefox envía datos de
diagnóstico e interacción a Mozilla" y, en "Administrar datos", la casilla de envío **marcada**
([captura](capturas/2026-12-17-firefox-aviso-primer-inicio.png)). **No se envía nada:**
`DisableTelemetry` está activa y el perfil queda con el identificador canario
`c0ffeec0-ffee-c0ff-eec0-ffeec0ffeec0`. Pero el mensaje confunde.

- **Opción A (recomendada de momento):** dejarlo así y explicarlo en la documentación (hecho en
  [apps.md](../apps.md)).
- **Opción B:** política `SkipTermsOfUse` ([captura](capturas/2026-12-17-firefox-skiptermsofuse.png)).
  Quita el aviso, pero según Mozilla quien la activa "declara que acepta y tiene autoridad para
  aceptar los Términos de uso en nombre de todas las personas" que usen el navegador. Es una
  decisión legal; no la toma una IA.

## 5. Lo que falta para validar la Fase 1

1. **Jorge: prueba en hardware real** siguiendo [hardware-real.md](hardware-real.md).
   - ISO: el artefacto `soia-iso-<versión>` del último CI verde de **`produccion`** (llegará
     ahí cuando estos cambios se promocionen; ver [ramas.md](../ramas.md)), o la de
     `%USERPROFILE%\soia-iso\v3\`, que ya lleva todo salvo `inst.geoloc=0` en el menú.
   - USB: **ahora mismo no hay ninguno conectado**. Al conectarlo, para ver su número de disco
     (solo lectura): `Get-Disk | Where-Object BusType -eq USB | Format-Table Number, FriendlyName, Size`.
   - Grabarlo con **Fedora Media Writer** ("Seleccionar archivo .iso") o **Rufus** en modo
     **Imagen DD**. ⚠️ **Borra todo el USB**; comprobad dos veces que es el USB y no un disco.
   - En el equipo, tras instalar: `soia-informe-hardware` y enviar `~/informe-hardware-soia.txt`.
2. **Jorge o Manu**: marcar la tarea en `progress/roadmap.yml`:
   ```yaml
   - {id: f1-prueba-hardware-real, titulo: "Prueba superada en hardware real (Jorge)", estado: hecho, fecha: AAAA-MM-DD, nota: "<equipo y resultado>"}
   ```
3. **Manu**: validar la fase (una línea, en la fase `f1`):
   ```yaml
   validacion: {validada: true, validada_por: Manu, fecha: AAAA-MM-DD}
   ```
   Después `just progress-check`, commit `progreso: validar la fase 1` y PR a `main`; la
   página pública se actualiza al promocionar `main` a `produccion` ([ramas.md](../ramas.md)).
