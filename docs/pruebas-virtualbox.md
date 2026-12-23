# Pruebas en VirtualBox — lista de comprobación

Para: **Manu y Jorge**. Una ronda por cada ISO candidata. Copiad la plantilla del final en
una *issue* titulada "Prueba VirtualBox <versión de la ISO>" y marcad cada punto.
Si algo falla, anotad el número del punto y adjuntad captura o salida de la orden.

## 0. Preparación

1. **Descargar la ISO.** En GitHub, pestaña *Actions*, workflow "Construir imagen", última
   ejecución en verde de `produccion`, sección *Artifacts*: `soia-iso-<versión>`. Es un `.zip`
   con la ISO y `SHA256SUMS`.
2. **Comprobar la suma de control** antes de usarla:
   - Linux: `sha256sum -c SHA256SUMS`
   - Windows (PowerShell): `Get-FileHash .\soia-*.iso -Algorithm SHA256` y comparar con `SHA256SUMS`.
3. **Crear la VM** (VirtualBox 7.x):
   - Tipo: Linux; versión: Fedora (64-bit).
   - Memoria: 8192 MB (mínimo 6144). Procesadores: 4.
   - **Activar EFI** (Sistema → Placa base → "Habilitar EFI").
   - Disco: VDI dinámico de **40 GB** o más.
   - Pantalla: controlador **VMSVGA**, 128 MB de vídeo, aceleración 3D **desactivada** (la
     primera vez; luego podéis probar activándola).
   - Red: NAT.
   - Audio: controlador **ICH AC97**. Con el HDA que pone VirtualBox por defecto, en un
     anfitrión Windows el sonido iba muchísimo más lento y sonaba fatal (prueba de la voz,
     17/12/2026). Con la VM apagada: `VBoxManage modifyvm <vm> --audio-controller ac97`.
   - Almacenamiento: montar la ISO en la unidad óptica.

> Si la VM no arranca con EFI, probad sin EFI y anotadlo: la ISO debería arrancar de las dos formas.

## 1. Arranque e instalación

- [ ] **1.1** La ISO arranca y aparece el menú del instalador.
- [ ] **1.2** El instalador (Anaconda) aparece **en español**, con el logotipo y el nombre
  "SOIA". La primera pantalla (bienvenida) ya trae "Español (España)" elegido: basta con
  "Continuar". Es la que permite instalar en otro idioma (2.5).
- [ ] **1.3** En el resumen, **Idioma** = Español (España), **Teclado** = Español y
  **Fecha y hora** = Europe/Madrid.
- [ ] **1.4** Los tres se pueden **cambiar**: entrad en cada sección, elegid otro valor y
  luego volved a dejar el original. *(Punto crítico: confirma un TODO, sobre todo el teclado.)*
- [ ] **1.5** El instalador **no deja empezar** hasta crear un usuario. Cread uno propio con
  contraseña y marcad "Hacer administrador". **No existe** ningún usuario predefinido (ni `soia` ni otro).
- [ ] **1.6** Hay que elegir el disco a mano. El instalador no borra nada por su cuenta.
- [ ] **1.7** La instalación termina sin errores. Si falla, anotad el mensaje (y la captura).
- [ ] **1.8** Tras reiniciar (quitad la ISO), el gestor de arranque muestra "SOIA".
- [ ] **1.9** El primer arranque va directo a la pantalla de inicio de sesión: **no** aparece
  ningún asistente que repita idioma, teclado o zona horaria (plasma-setup está desactivado).
  Al entrar sale la bienvenida de S.O.I.A. (tres pasos) y **no** el "Centro de bienvenida" de KDE.
  Dice cuánto falta para que la IA esté lista. Al cerrar la sesión y volver a entrar, no sale.
- [ ] **1.10** Con la sesión abierta **más de 2 minutos** (alguno se lanza entonces), ni
  `systemctl --failed` ni `systemctl --user --failed` muestran ningún servicio, y
  `systemctl is-system-running` dice `running`.

## 2. Idioma y teclado en el sistema instalado

- [ ] **2.1** La pantalla de inicio de sesión y el escritorio están en español.
- [ ] **2.2** El teclado escribe bien `ñ`, `ç`, `¿`, `¡`, `@` (AltGr+2) y `€` (AltGr+E),
  tanto en la pantalla de inicio de sesión como en el escritorio (por ejemplo en KWrite).
- [ ] **2.3** En una consola de texto (Ctrl+Alt+F3; se vuelve con Ctrl+Alt+F1 o F2) la `ñ` funciona.
- [ ] **2.4** `localectl` muestra `LANG=es_ES.UTF-8` y `X11 Layout: es`.
- [ ] **2.5** *(Opcional, en otra instalación)* Si en el instalador elegís otro idioma y
  teclado, el sistema instalado los respeta.

## 3. Escritorio

- [ ] **3.1** El fondo de pantalla es el de S.O.I.A. (ondas azules suaves sobre fondo claro).
- [ ] **3.2** La barra de tareas está **abajo**, pegada al borde (no flotante).
- [ ] **3.3** El menú de inicio está a la **izquierda** de la barra.
- [ ] **3.4** El tema es **S.O.I.A. claro**: ventanas gris claro con la barra de título del
  mismo color que la ventana, acento azul, letra Inter y sombras amplias (Preferencias del
  sistema → Colores y temas → Tema global).
- [ ] **3.5** En Dolphin, un clic **selecciona** y **doble clic abre** (archivos y carpetas).
- [ ] **3.6** La pantalla de bloqueo (Meta+L) usa el fondo de S.O.I.A.
- [ ] **3.7** Cambiad el fondo y el tema a mano, cerrad sesión y volved a entrar: se
  mantienen vuestros cambios.
- [ ] **3.8** Elegid el tema global **S.O.I.A. oscuro** (o pedid al Asistente «pon el modo
  oscuro»): ventanas oscuras y el fondo pasa a su versión oscura. Se lee bien todo el texto,
  también el gris de los textos secundarios. Volved al claro.

## 4. Aplicaciones

- [ ] **4.1** Unos 3 minutos después de arrancar (con red no medida) se instalan **Firefox,
  LibreOffice y VLC**. Se puede seguir con
  `journalctl -fu soia-flatpak-preinstall.service`.
- [ ] **4.2** Aparecen en el menú de inicio y abren. LibreOffice y Firefox están en español.
- [ ] **4.3** `flatpak list --app --system` muestra las tres.
- [ ] **4.4** **Firefox sin telemetría:** abrid `about:policies` → pestaña "Políticas
  activas": aparecen `DisableTelemetry`, `DisableFirefoxStudies`, `FirefoxHome`,
  `FirefoxSuggest` y `UserMessaging`. En `about:telemetry` dice que la recopilación está
  desactivada. *(Confirma un TODO: la extensión `org.mozilla.firefox.systemconfig`.)*
- [ ] **4.5** **Desinstalar respeta la decisión:** desinstalad VLC
  (`flatpak uninstall --system org.videolan.VLC`), reiniciad y esperad 5 min: **no** se
  vuelve a instalar.
- [ ] **4.6** *(Opcional)* Arrancad una VM nueva **sin red**, esperad 5 minutos y conectad
  la red: la instalación se completa en el siguiente reintento (≤ 15 min).
- [ ] **4.7** Con todo instalado, reiniciad con `sudo ss -tunap` en marcha justo cuando se
  ejecute `soia-flatpak-preinstall.service` (3 min): anotad si se conecta a Flathub aunque
  no falte nada. *(TODO de conexiones.md.)*

## 5. Privacidad

- [ ] **5.1** `sudo soia-privacy-check` se ejecuta y la salida está en español.
- [ ] **5.2** No hay nada en **rojo** (✘). Si lo hay, copiad la salida completa en la
  *issue*: o falta documentarlo o hay que eliminarlo.
- [ ] **5.3** `systemctl is-enabled rpm-ostree-countme.timer` → `masked`.
- [ ] **5.4** `grep -r countme= /usr/share/dnf5/repos.d /etc/yum.repos.d` → solo `countme=0`.
- [ ] **5.5** **Conectividad desactivada:** `NetworkManager --print-config | grep -A2 '^\[connectivity'`
  dice `enabled=false`, y durante 10 minutos `sudo ss -tunap | grep NetworkManager` no
  muestra conexiones al puerto 80. Anotad qué muestra `nmcli general` en `CONNECTIVITY`.
- [ ] **5.6** **Un solo mecanismo de actualizaciones:**
  `systemctl is-enabled rpm-ostreed-automatic.timer` → `enabled`;
  `systemctl is-enabled flatpak-system-update.timer` → `disabled`;
  `systemctl --user is-enabled flatpak-user-update.timer` → `disabled`;
  `systemctl cat rpm-ostreed-automatic.service` incluye `OnSuccess=soia-flatpak-actualizar.service`.
- [ ] **5.7** **Discover sin desatendidas:** Discover → Configuración → Actualizaciones: la
  opción de aplicar actualizaciones automáticamente está desactivada.
- [ ] **5.8** **LVFS sin informes:** `fwupdmgr get-remotes` muestra LVFS sin "Report URI" y
  con informes automáticos desactivados.
- [ ] **5.9** *(Prueba de la actualización encadenada, opcional)*
  `sudo systemctl start rpm-ostreed-automatic.service` y, al terminar,
  `journalctl -u soia-flatpak-actualizar.service` muestra que se ha ejecutado.
- [ ] **5.10** Cerrad los TODO de [conexiones.md](conexiones.md) y copiad la salida en la *issue*:
  ```bash
  rpm -q unbound-anchor plocate passim abrt geoclue2
  systemctl list-unit-files --state=enabled
  systemctl --global list-unit-files --state=enabled
  systemctl list-timers --all
  systemctl --user list-timers --all
  ```

## 6. Firma, actualización y vuelta atrás (rollback)

- [ ] **6.1** `sudo bootc status --verbose`:
  - la imagen es `ghcr.io/<propietario>/soia:latest`;
  - aparece **`Signature: container-policy`**;
  - la versión coincide con la de la ISO.
- [ ] **6.2** `sudo bootc status --format=json | jq .spec.image.signature` → `"containerPolicy"`.
- [ ] **6.3** `jq '.transports.docker' /etc/containers/policy.json` incluye nuestra imagen
  con `sigstoreSigned`.
- [ ] **6.4** **Actualización:** cuando haya una imagen más nueva en `produccion` (o pedid a
  alguien que lance el workflow a mano), ejecutad `sudo bootc upgrade`. Debe descargar,
  verificar y decir que la nueva versión se aplicará al reiniciar. Reiniciad y comprobad con
  `bootc status` y `cat /etc/os-release` (cambia `IMAGE_VERSION`).
- [ ] **6.5** **Rollback:** `sudo bootc rollback` y reiniciad. Vuelve la versión anterior
  (`bootc status`, `IMAGE_VERSION`) y vuestros archivos de usuario siguen ahí.
- [ ] **6.6** Volved a la última versión con `sudo bootc rollback` y reiniciad otra vez.
- [ ] **6.7** *(Prueba negativa, opcional)*
  `sudo bootc switch ghcr.io/ublue-os/kinoite-main:45` debe funcionar porque ublue firma
  con su clave. En cambio, una imagen sin firma bajo nuestro nombre debe **fallar**.
  Coordinadlo antes con quien mantiene CI: hace falta publicar una etiqueta de prueba sin firmar.

## 7. Cierre

- [ ] **7.1** Apagado y encendido limpios.
- [ ] **7.2** Anotad la versión probada: `cat /usr/share/soia/version`.

---

### Lo aprendido en la prueba del 16/12/2026

- **Pantalla de inicio de sesión:** Fedora 45 KDE usa **Plasma Login Manager**
  (`plasmalogin.service`), no SDDM. Su fondo se configura en
  `/usr/lib/plasmalogin/plasmalogin.conf.d/50-soia.conf`.
- **Asistente de primer arranque (plasma-setup):** no pedía usuario, pero repetía idioma,
  teclado, nombre de equipo y zona horaria. Desde el 17/12/2026 está desactivado (decisión 26).
- **Sacar la ISO:** hay que pulsar "Reiniciar sistema" y sacarla **cuando la VM ya ha
  reiniciado** (o pedir a VirtualBox que la expulse al arrancar). Si se saca antes, el
  instalador, que se ejecuta desde ella, se queda colgado.
- **Instantáneas:** con la VM **apagada** son instantáneas; con la VM encendida pueden tardar
  mucho o atascarse (pasó con 8 GB de RAM).
- **Pruebas automáticas:** el job "Imagen de pruebas (VMDK)" del CI genera un disco con el
  usuario `soia` y la clave SSH de pruebas. Con él se pueden repetir por SSH casi todos los
  puntos de consola, y con `--nictrace1` se captura el tráfico para analizarlo con
  `image/tests/analizar_trafico.py`. Informe de ejemplo: [pruebas/2026-12-16-informe.md](pruebas/2026-12-16-informe.md).
- **6.7 (prueba negativa):** hoy una imagen ajena **sin firmar** se acepta con `sudo bootc
  switch`; solo nuestra propia imagen exige firma (ver [firma.md](firma.md)).

### Plantilla para la *issue*

```
Prueba VirtualBox — ISO soia-<versión>
Probado por: <Manu/Jorge>    Fecha:    VirtualBox: 7.x    Host: <Windows/Linux>
EFI: sí/no

1 Instalación: 1.1[ ] 1.2[ ] 1.3[ ] 1.4[ ] 1.5[ ] 1.6[ ] 1.7[ ] 1.8[ ] 1.9[ ] 1.10[ ]
2 Idioma/teclado: 2.1[ ] 2.2[ ] 2.3[ ] 2.4[ ] 2.5[ ]
3 Escritorio: 3.1[ ] 3.2[ ] 3.3[ ] 3.4[ ] 3.5[ ] 3.6[ ] 3.7[ ]
4 Apps: 4.1[ ] 4.2[ ] 4.3[ ] 4.4[ ] 4.5[ ] 4.6[ ] 4.7[ ]
5 Privacidad: 5.1[ ] 5.2[ ] 5.3[ ] 5.4[ ] 5.5[ ] 5.6[ ] 5.7[ ] 5.8[ ] 5.9[ ] 5.10[ ]
6 Firma/actualización/rollback: 6.1[ ] 6.2[ ] 6.3[ ] 6.4[ ] 6.5[ ] 6.6[ ] 6.7[ ]
7 Cierre: 7.1[ ] 7.2[ ]

Fallos (número de punto + descripción + salida/captura):
```
