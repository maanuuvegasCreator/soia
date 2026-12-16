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

## Qué instala S.O.I.A. en el primer arranque

| Aplicación | ID en Flathub | Licencia |
|---|---|---|
| LibreOffice | `org.libreoffice.LibreOffice` | MPL-2.0 |
| VLC | `org.videolan.VLC` | GPL-2.0+ |

Los IDs están verificados en la API de flathub.org (16/12/2026).

**Cómo funciona:**

- `soia-flatpak-primer-arranque.timer` lanza el servicio 5 minutos después del arranque.
- El servicio `soia-flatpak-primer-arranque.service` es de tipo oneshot y ejecuta
  `/usr/libexec/soia/soia-flatpak-primer-arranque`.
- Instala las aplicaciones de `/usr/share/soia/flatpak-primer-arranque.list` como Flatpak
  del sistema.
- Si falla, por ejemplo por falta de internet, systemd lo reintenta cada 15 minutos.
- Cuando termina bien deja la marca `/var/lib/soia/flatpak-primer-arranque.hecho` y ya no
  vuelve a ejecutarse. Si el usuario desinstala una aplicación después, no se reinstala.

**Registro:**

```bash
journalctl -u soia-flatpak-primer-arranque.service
cat /var/log/soia/flatpak-primer-arranque.log
```

**Para añadir una aplicación:** añade su ID a la lista, comprueba el ID en flathub.org y
documenta aquí para qué sirve. Los equipos ya instalados no la recibirán, porque la marca
ya existe. Si hace falta, se hará con otro mecanismo.

> **Alternativa a valorar:** Flatpak 1.18 (el de Fedora 44 y 45) admite preinstalación
> declarativa con archivos en `/usr/share/flatpak/preinstall.d/*.preinstall` y la orden
> `flatpak preinstall`. Ni Flatpak ni Fedora incluyen un servicio que la ejecute, así que
> seguiría haciendo falta un servicio propio. A cambio, respeta que el usuario desinstale
> una aplicación y permite añadir aplicaciones en futuras versiones. Se ha seguido el
> diseño pedido (un oneshot que se ejecuta una sola vez); queda pendiente de decidir.

## Recomendaciones (no instaladas todavía)

Para que quien viene de Windows encuentre lo básico. Todos los IDs están verificados en
flathub.org:

| Aplicación | ID en Flathub | Por qué |
|---|---|---|
| **Firefox** | `org.mozilla.firefox` | **Prioritaria**: la base ya no trae ningún navegador. Antes de añadirla hay que revisar y desactivar su telemetría con políticas (ver el TODO en [conexiones.md](conexiones.md)). |
| Okular | `org.kde.okular` | Visor de PDF. Sin él, los PDF se abren en el navegador o en LibreOffice Draw. |
| Gwenview | `org.kde.gwenview` | Visor de imágenes. |
| KCalc | `org.kde.kcalc` | Calculadora. |
| Flatseal | `com.github.tchx84.Flatseal` | Ver y ajustar los permisos de cada Flatpak. Encaja con el principio de privacidad verificable. |
