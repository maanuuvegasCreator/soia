# Experimento: barra estilo macOS

**No va en la imagen.** Es una prueba para ver si nos gusta antes de decidir nada
(investigación y propuesta: [docs/dock-macos.md](../../docs/dock-macos.md); la barra actual
es la decisión 19 de [arquitectura.md](../../docs/arquitectura.md)).

`soia-probar-dock` cambia la configuración **de tu usuario** y guarda antes una copia, así que
todo se deshace con `soia-probar-dock restaurar`.

| Modo | Qué pone | Aumento al pasar el ratón | Rebote al abrir | Minimizar tipo genio |
|---|---|---|---|---|
| `soia` | Barra de menú arriba + **Dock de S.O.I.A.** abajo ([soia-dock/](soia-dock/), propio, optimizado) | Sí (×2) | Sí | Sí, hacia su icono |
| `panel` | Barra de menú arriba + Dock nativo de Plasma abajo (centrado, flotante, se aparta de las ventanas) | No | No | Sí (Lámpara mágica) |
| `crystal` | Barra de menú arriba + [Crystal Dock](https://github.com/dangvd/crystal-dock) abajo (paquete oficial de Fedora, GPL-3.0) | Sí (×2) | Sí | Sí |

La barra de menú lleva el lanzador, el **menú global** (los menús de las aplicaciones KDE pasan
a la barra de arriba, como en macOS), la bandeja del sistema y el reloj.

## Cómo probarlo en la VM

1. Instala S.O.I.A. en la VM e inicia sesión.
2. Abre **Konsole** y descarga la carpeta del experimento (el modo `soia` necesita
   `soia-dock/`, que va junto al script):
   ```bash
   curl -L https://github.com/maanuuvegasCreator/soia/archive/refs/heads/jorge.tar.gz \
     | tar xz --strip-components=2 soia-jorge/experimentos/dock-macos
   cd dock-macos
   ```
3. Prueba un modo:
   ```bash
   ./soia-probar-dock soia      # o: ./soia-probar-dock panel  /  ./soia-probar-dock crystal
   ```
   El modo `soia` instala el applet `org.soia.dock` solo para tu usuario (en
   `~/.local/share/plasma/plasmoids/`), sin contraseña. El modo `crystal` instala
   `crystal-dock` con `rpm-ostree` (pide tu contraseña); si dice que reinicies, reinicia y
   vuelve a ejecutarlo.
4. Para volver a la barra original:
   ```bash
   ./soia-probar-dock restaurar
   ```
   Quita también el applet del Dock de S.O.I.A. El paquete `crystal-dock` queda instalado
   hasta que lo quites: `sudo rpm-ostree uninstall crystal-dock && systemctl reboot`.

**Activa la aceleración 3D de la VM** (VirtualBox: Pantalla → Habilitar aceleración 3D). Sin
ella, KWin dibuja por software y no carga la Lámpara mágica.

## El Dock de S.O.I.A. (`soia-dock/`)

Applet de Plasma 6 en QML puro: no hay que compilar nada ni añade ningún proceso (corre
dentro de `plasmashell`). Crea una ventana propia anclada abajo (layer-shell), porque un panel
de Plasma no deja que los iconos crezcan por encima de él.

| Archivo | Qué hace |
|---|---|
| `contents/ui/main.qml` | Applet sin parte visible en la barra de arriba; crea la lista de tareas (`org.kde.taskmanager`) y la ventana del Dock. |
| `contents/ui/Dock.qml` | Ventana del Dock: fondo, ratón, intensidad del aumento, rebote y posición para la Lámpara mágica. |
| `contents/ui/DockIcon.qml` | Cada icono: tamaño, punto de app abierta, nombre y clic. |
| `contents/ui/zoom.js` | La curva del aumento (funciones puras). |
| `contents/config/main.xml` | Opciones: lanzadores, tamaño del icono (48) y aumento máximo (×2). |

Cómo gasta tan poco y por qué va fluido: [docs/dock-macos.md §5](../../docs/dock-macos.md#5-prototipo-soia-dock-171226).

## Qué mirar (y anotar)

- **Fluidez:** mueve el ratón despacio y rápido por el Dock. ¿Tiembla en los bordes? ¿Los iconos
  saltan? ¿Va a tirones? (En VirtualBox sin aceleración 3D puede ir peor que en un equipo real.)
- **Rebote** al abrir Firefox o LibreOffice desde el Dock.
- **Minimizar** una ventana: ¿el "genio" va hacia su icono del Dock?
- **Ventanas maximizadas:** ¿se meten debajo del Dock o de la barra de arriba?
- **Menú global:** abre Dolphin; su menú debe aparecer en la barra de arriba.
- **Suspender y reanudar** (si la VM lo permite): ¿el Dock sigue ahí?
- **Consumo:** en reposo, `top` no debe mostrar a `plasmashell` gastando CPU.
- **Privacidad:** `sudo soia-privacy-check`. Ningún modo añade conexiones de red (el
  comprobador de versiones de Crystal Dock queda desactivado: `showVersionChecker=false`).

## Lo que este experimento no cubre

- **Krema** (más parecido a macOS, pero usa APIs privadas de Qt y se rompe al actualizar Qt):
  no se incluye.
- Del Dock de S.O.I.A. faltan: ocultarse solo, varios monitores, arrastrar para reordenar o
  fijar apps, menú contextual, papelera y la franja transparente a los lados de la barra, que
  no deja pasar clics (ver [docs/dock-macos.md §5](../../docs/dock-macos.md#5-prototipo-soia-dock-171226)).
