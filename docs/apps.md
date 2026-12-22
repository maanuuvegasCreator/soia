# Aplicaciones de S.O.I.A.

## Qué trae ya la base (`kinoite-main:45`)

Comprobado en los manifiestos de Fedora Atomic Desktops (`packages/kinoite.yaml`) y en la
base de datos de paquetes de la imagen de ublue (16/12/2026):

| Para qué | Aplicación |
|---|---|
| Archivos | Dolphin |
| Terminal | Konsole |
| Texto | KWrite, Kate (este último lo añade ublue) |
| Comprimidos | Ark |
| Capturas | Spectacle |
| Espacio en disco | Filelight, KDE Partition Manager |
| Tienda de apps | Discover (solo Flatpak y firmware: ublue quita el backend rpm-ostree) |
| Sistema | Monitor del sistema, Centro de información, KJournald |
| Móvil | KDE Connect |

**No trae:** navegador (ni Firefox), LibreOffice, la aplicación VLC (solo sus bibliotecas),
visor de PDF (Okular), visor de imágenes (Gwenview) ni calculadora (KCalc).

## Qué instala S.O.I.A.

| Aplicación | ID en Flathub | Rama | Licencia |
|---|---|---|---|
| Firefox | `org.mozilla.firefox` | stable | MPL-2.0 |
| LibreOffice | `org.libreoffice.LibreOffice` | stable | MPL-2.0 |
| VLC | `org.videolan.VLC` | stable | GPL-2.0+ |

Los IDs están verificados en la API de flathub.org (16/12/2026).

### Cómo funciona: preinstalación de Flatpak

S.O.I.A. usa la **preinstalación declarativa de Flatpak** (Flatpak ≥ 1.18; la prueba de humo
comprueba que la base la trae), documentada en `flatpak-preinstall(1)`:

- La lista está en `/usr/share/flatpak/preinstall.d/soia.preinstall`
  (`image/system_files/...` en el repo), con un grupo `[Flatpak Preinstall <ID>]` y
  `Branch=stable` por aplicación.
- `flatpak preinstall` instala lo que falte. Según su documentación, el sistema operativo
  es quien debe ejecutarlo; Flatpak no trae un servicio para ello. Lo ejecutan:
  - `soia-flatpak-preinstall.timer` → `soia-flatpak-preinstall.service`: 3 min después de
    cada arranque, solo en redes no medidas. **Sin conexión** el servicio falla a propósito
    (`ExecStartPre`) y lo reintenta hasta que haya red (a los 30 s y cada vez más espaciado,
    hasta cada 15 min): sin red, `flatpak preinstall` responde "Nothing to do" y daría las
    aplicaciones por instaladas (comprobado en VM el 17/12/2026, prueba 4.6).
  - La actualización automática diaria (`soia-flatpak-actualizar.service`, ver
    [conexiones.md](conexiones.md), sección 2).
- **Si el usuario desinstala una aplicación, no se vuelve a instalar.**
- Si una versión futura añade una aplicación a la lista, se instala también en los equipos
  ya instalados. Si se quita de la lista, `flatpak preinstall` la desinstala (sincroniza).

Esto sustituye al servicio de "primer arranque" anterior (un oneshot con una marca en
`/var`), que no permitía añadir aplicaciones en versiones futuras.

**Registro:**

```bash
journalctl -u soia-flatpak-preinstall.service
flatpak list --app --system
```

**Para añadir una aplicación:** añade un grupo a `soia.preinstall`, comprueba el ID y la
rama en flathub.org, documenta aquí para qué sirve y, si se conecta a la red por su
cuenta, añádela a [conexiones.md](conexiones.md) y a `conexiones.list`.

### Firefox sin telemetría

La configuración va en **políticas de empresa** (las mismas que usan empresas y
administraciones), en `/usr/share/soia/firefox-systemconfig/policies/policies.json`:

| Política | Efecto |
|---|---|
| `DisableTelemetry` | Sin telemetría ni informe de salud. |
| `DisableFirefoxStudies` | Sin estudios ni experimentos de Mozilla (Shield/Normandy). |
| `FirefoxHome` (`SponsoredTopSites`, `SponsoredPocket`, `SponsoredStories` en `false`) | Sin contenido patrocinado en la página de nueva pestaña. El usuario puede cambiarlo (`Locked: false`). |
| `FirefoxSuggest` (`SponsoredSuggestions`, `ImproveSuggest` en `false`) | Sin sugerencias patrocinadas ni envío de lo que se escribe en la barra para "mejorar" las sugerencias. |
| `UserMessaging` (`ExtensionRecommendations`, `FeatureRecommendations`, `MoreFromMozilla` en `false`) | Sin recomendaciones ni promociones de Mozilla. |

Todas las claves están comprobadas en el esquema oficial de políticas de Firefox. **No
existe** una política para desactivar el informe de fallos. El envío automático en segundo
plano ya viene desactivado de fábrica; si Firefox se cierra por un fallo, el usuario decide
en un diálogo si lo envía.

**Cómo llegan las políticas al Flatpak** (comprobado en el código fuente de Firefox y de
Flatpak):

1. Firefox, dentro de Flatpak, busca las políticas en `/app/etc/firefox/policies/policies.json`
   (`xpcom/io/SpecialSystemDirectory.cpp`).
2. El Flatpak de Firefox declara la extensión `org.mozilla.firefox.systemconfig`, que se
   monta justo en `/app/etc/firefox`.
3. Flatpak acepta como extensión "no mantenida" un directorio o un enlace simbólico en
   `/var/lib/flatpak/extension/<nombre>/<arquitectura>/<rama>` (`common/flatpak-dir.c`).
4. `/usr/lib/tmpfiles.d/soia-firefox.conf` crea en cada arranque ese enlace hacia
   `/usr/share/soia/firefox-systemconfig`. Al estar en `/usr`, las políticas se actualizan
   con la imagen.

La prueba de humo ejecuta `systemd-tmpfiles` sobre la imagen y comprueba que las políticas
se ven a través del enlace. **Comprobado en VM (17/12/2026):** `about:policies` las muestra
como activas y el perfil nuevo queda con el identificador "canario" de telemetría
(`c0ffeec0-ffee-c0ff-eec0-ffeec0ffeec0`), señal de que `DisableTelemetry` está en vigor.

**Aviso de primer inicio de Firefox.** La primera vez, Firefox muestra sus condiciones de uso
con el texto "Firefox envía datos de diagnóstico e interacción a Mozilla" y, en "Administrar
datos de diagnóstico", la casilla de envío aparece **marcada**. Es solo la interfaz: con
`DisableTelemetry` no se envía nada (ver arriba), pero el mensaje confunde. La política
`SkipTermsOfUse` quitaría el aviso, a cambio de que S.O.I.A. **declare aceptar las
condiciones de Mozilla en nombre de cada usuario**. **Decisión 37:** no se usa; el aviso se
mantiene y se explica aquí.

### LibreOffice

No hay nada que desactivar. Comprobado en su código fuente: la versión de Flathub
(`distro-configs/LibreOfficeFlatpak.conf` y el manifiesto de Flathub) se compila sin
comprobación de actualizaciones en línea y sin informes de fallos (breakpad). Ambas
opciones están desactivadas por defecto y esa configuración no las activa.

## Recomendaciones (no instaladas todavía)

Para que quien viene de Windows encuentre lo básico. Todos los IDs están verificados en
flathub.org:

| Aplicación | ID en Flathub | Por qué |
|---|---|---|
| Okular | `org.kde.okular` | Visor de PDF. Sin él, los PDF se abren en el navegador o en LibreOffice Draw. |
| Gwenview | `org.kde.gwenview` | Visor de imágenes. |
| KCalc | `org.kde.kcalc` | Calculadora. |
| Flatseal | `com.github.tchx84.Flatseal` | Ver y ajustar los permisos de cada Flatpak. Encaja con el principio de privacidad verificable. |
