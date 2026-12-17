# Instalar aplicaciones con el asistente, en VM (17/12/2026)

VM: SOIA-auto (VirtualBox, 4 núcleos, 8 GB), imagen publicada `sha256:98d31c2f…` (promoción
#65). Los archivos nuevos de `f4-flatpak` (core, `tools/install_app`, unidades, polkit y
`soia-ia`) se copiaron sobre una capa temporal de `/usr` (`bootc usr-overlay`), que desaparece
al reiniciar. Antes, instantánea `antes-flatpak` con la VM apagada. Diseño: decisión 43
([arquitectura.md](../arquitectura.md)) y la issue #26.

## Instalador (`soia-instalador`)

| Prueba | Resultado | Detalle |
|---|---|---|
| Activación por socket | ✅ | `soia-instalador.socket` activo y `/run/soia-instalador.sock` (0666, root). El servicio arranca con la primera petición y **termina solo a los 2 minutos** sin peticiones. |
| Ficha de una aplicación | ✅ | `info org.gnome.Calculator` → «Calculadora», 51.1 (9 s la primera vez, con el arranque del servicio). |
| Tamaño de la descarga | ❌ → corregido | Salía vacío: `flatpak remote-info` 1.18 escribe «Download Size:», no «Download:». Las pruebas usan ahora la salida real. |
| Búsqueda por nombre | ❌ → corregido | `buscar gimp` devolvía primero `org.gimp.GIMP.Manual` y complementos repetidos, así que «GIMP» habría elegido el manual. Ahora los resultados van sin repetidos y en orden (primero el id que acaba en lo pedido o el nombre exacto), y la herramienta pasa al siguiente si uno no es una aplicación (no tiene ficha `app/…`). Tras el arreglo: «GIMP» y «org.gimp.Gimp» → `org.gimp.GIMP`; «calculadora» → `org.kde.kalk`; «kdenlive» → `org.kde.kdenlive`. |
| Identificador no válido | ✅ | `info "rm -rf /"` → «no es un identificador de aplicación de Flathub», sin ejecutar nada. |
| Aplicación que no existe | ✅ | `info org.no.Existe` → «No hay ninguna aplicación «org.no.Existe» en Flathub». |
| Sin sesión activa, no instala | ✅ | `instalar` pedido por SSH (sin sesión de escritorio en ese proceso) → «No tienes permiso para instalar o quitar aplicaciones» (polkit). |
| Interruptor de la IA | ✅ | `soia-ia apagar` → socket inactivo y `/run/soia-instalador.sock` borrado; `soia-ia encender` → activo otra vez. |
| Aislamiento | ✅ | `systemd-analyze security`: 6.5 con el primer borrador → **4.1** al añadir filtro de llamadas al sistema (`@system-service @mount`), `PrivateDevices`, `ProtectProc=invisible` y quitar capacidades que no hacen falta. Con ese aislamiento flatpak sigue instalando, ejecutando los disparadores y desinstalando sin avisos en el registro. |

## Desde el escritorio (sesión automática solo para la prueba)

| Paso | Resultado | Detalle |
|---|---|---|
| Petición | ✅ | Meta+I, «instala el reproductor mpv» → propuesta: «Instalar «mpv»», `io.mpv.Mpv`, versión 0.42.0, descarga 65,2 MB y cómo se deshace ([captura](capturas/2026-12-17-instalar-propuesta.png)). |
| Confirmar | ✅ | «Hacerlo» → **no pide contraseña** (administrador del grupo wheel en la sesión activa, como con Flatpak). Instalada en unos 25 s (59,2 MB transferidos); `flatpak run io.mpv.Mpv --version` → mpv 0.42.0 ([captura](capturas/2026-12-17-instalar-hecho.png)). |
| Historial | ✅ | Entrada de nivel `sistema` con `datos_deshacer` `{"id": "io.mpv.Mpv", "estaba_instalada": false}`, guardados **antes** de instalar. |
| Deshacer | ✅ | «Deshacer» → «Deshecho: Instalar «mpv»». La aplicación queda desinstalada y `~/.var/app/io.mpv.Mpv` (los datos de la persona) se conserva ([captura](capturas/2026-12-17-instalar-deshecho.png)). |
| Otra vez, con la línea de órdenes y la unidad final | ✅ | `preguntar` → `confirmar` → instalada → `deshacer` → desinstalada, ya con el aislamiento definitivo. |

## Pendiente

- Repetirlo con la imagen publicada que lleve estos cambios (sin la capa temporal).
- La app del escritorio de la imagen aún espera 330 s como máximo al confirmar. La nueva espera
  hasta 65 minutos, para aplicaciones grandes; llega con la próxima imagen.
