# Experimento: barra estilo macOS

**No va en la imagen.** Es una prueba para ver si nos gusta antes de decidir nada
(investigación y propuesta: [docs/dock-macos.md](../../docs/dock-macos.md); la barra actual
es la decisión 19 de [arquitectura.md](../../docs/arquitectura.md)).

`soia-probar-dock` cambia la configuración **de tu usuario** y guarda antes una copia, así que
todo se deshace con `soia-probar-dock restaurar`.

Todos los modos cambian también la **animación de abrir y cerrar ventanas** por una más
corta y nítida que responde desde el primer fotograma ([soia-ventanas/](soia-ventanas/),
efecto de KWin propio; por qué y medidas: [docs/dock-macos.md §6](../../docs/dock-macos.md#6-abrir-y-cerrar-ventanas-181226)).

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
dentro de `plasmashell`). Crea una ventana propia anclada a un borde (layer-shell), porque un
panel de Plasma no deja que los iconos crezcan por encima de él.

**Se personaliza entero, y se entiende de un vistazo:** botón derecho sobre el Dock →
**Configurar el Dock…**. Arriba, una vista previa en directo y cuatro estilos rápidos; debajo,
posición, tamaño, aumento, fondo y cuándo se ve, con dibujos; lo fino, en grupos plegados.
Pantallas
(la de la barra superior o todas), posición (abajo, izquierda, derecha), tamaño de los iconos, cuánto y hasta dónde se aumentan,
separación, relleno, distancia al borde, fondo (translúcido, opaco, cristal líquido o sin
fondo; opacidad, color, esquinas, borde, sombra; en el cristal, tono, desenfoque y
refracción del borde), resaltado bajo el cursor, nombre al pasar el
ratón, indicador de apps abiertas (punto, línea o uno por ventana, y su color), velocidad de
las animaciones, rebote (al abrir y cuando una app pide atención), papelera, visibilidad
(siempre, ocultar automáticamente u ocultar si una ventana lo tapa, con sus esperas), clic
central, rueda del ratón y qué ventanas mostrar. El cristal líquido imita el de Apple: el fondo de escritorio
desenfocado detrás, curvado y nítido en el borde, con reflejos, y esmerilado si una ventana
pasa por detrás; está explicado en el documento. El botón derecho sobre un icono lista sus ventanas y
permite fijarlo o quitarlo, moverlo, abrir otra ventana y cerrarla. Arrastrando: un icono por
el Dock lo cambia de sitio, una app desde el menú la fija y archivos sobre una app la abren con
ellos o sobre la papelera los tiran.

| Archivo | Qué hace |
|---|---|
| `contents/ui/main.qml` | Applet sin parte visible en la barra de arriba; crea la lista de tareas (`org.kde.taskmanager`) y la ventana del Dock. |
| `contents/ui/Dock.qml` | Ventana del Dock: posición, fondo, ratón, muelles del aumento y de ocultarse, rebote, nombre, menú y posición para la Lámpara mágica. |
| `contents/ui/DockBackground.qml` | El fondo de la barra en cada estilo (translúcido, opaco, cristal líquido), cargando solo el elegido. |
| `contents/ui/LiquidGlass.qml` | El cristal líquido: entradas del sombreador (de la barra a la tira del fondo, luz, cursor, esmerilado). |
| `contents/ui/GlassBackdrop.qml` | La tira del fondo de escritorio a lo largo del borde del Dock, desenfocada una sola vez. |
| `contents/ui/WallpaperSource.qml` | Pregunta a Plasma (D-Bus local) el fondo de escritorio de la pantalla y elige la imagen. |
| `contents/shaders/glass.frag` | El sombreador del cristal (refracción, viveza, tono y reflejos). `glass.frag.qsb` es su versión compilada; si se cambia, `compilar.sh` la vuelve a generar (necesita `qsb`, de Qt). |
| `contents/ui/DockIcon.qml` | Cada icono: tamaño, punto de app abierta (naranja si pide atención), clic, rebote y acciones del menú. |
| `contents/ui/TrashIcon.qml` | La papelera: abrirla, soltar archivos e icono lleno o vacío. |
| `contents/ui/zoom.js` | La curva del aumento y el muelle crítico (funciones puras). |
| `contents/config/main.xml` | Todas las opciones con su valor por defecto. |
| `contents/config/config.qml`, `contents/ui/configGeneral.qml`, `contents/ui/configBehavior.qml` | Páginas «Dock» y «Comportamiento» de la ventana de ajustes. |
| `contents/ui/DockPreview.qml`, `contents/ui/MiniDock.qml` | Vista previa en directo de los ajustes y el Dock en miniatura de las tarjetas. |
| `contents/ui/ConfigCard.qml`, `ConfigSlider.qml`, `ConfigSection.qml` | Piezas de los ajustes: tarjeta con dibujo, deslizador con palabras y grupo plegable. |

Cómo gasta tan poco y por qué va fluido: [docs/dock-macos.md §5](../../docs/dock-macos.md#5-prototipo-soia-dock-171226).

## Qué mirar (y anotar)

- **Fluidez:** mueve el ratón despacio y rápido por el Dock, entra y sal a medias. ¿Tiembla en
  los bordes? ¿Los iconos saltan? ¿Va a tirones? (En VirtualBox sin aceleración 3D puede ir
  peor que en un equipo real.)
- **Ajustes:** cambia la posición, el tamaño y el aumento en «Configurar el Dock…» y prueba
  «Ocultar automáticamente».
- **Cristal líquido:** página Dock → Fondo → «Cristal líquido» (o el estilo rápido «Cristal»). Prueba otro fondo de escritorio
  y pon una ventana detrás del Dock (debe esmerilarse).
- **Rebote** al abrir Firefox o LibreOffice desde el Dock.
- **Arrastrar:** un icono por el Dock, y un archivo de Dolphin sobre una app o sobre la
  papelera.
- **Dos pantallas:** «Configurar el Dock…» → Ocultar y pantallas → «En todas las pantallas».
- **Minimizar** una ventana: ¿el "genio" va hacia su icono del Dock?
- **Abrir y cerrar ventanas:** ¿responde enseguida al cerrar? ¿Se ve suave al abrir, sin
  golpe? (En la VM los tirones al abrir vienen del controlador gráfico de VirtualBox.)
- **Ventanas maximizadas:** ¿se meten debajo del Dock o de la barra de arriba?
- **Menú global:** abre Dolphin; su menú debe aparecer en la barra de arriba.
- **Suspender y reanudar** (si la VM lo permite): ¿el Dock sigue ahí?
- **Consumo:** en reposo, `top` no debe mostrar a `plasmashell` gastando CPU.
- **Privacidad:** `sudo soia-privacy-check`. Ningún modo añade conexiones de red (el
  comprobador de versiones de Crystal Dock queda desactivado: `showVersionChecker=false`).

## Lo que este experimento no cubre

- **Krema** (más parecido a macOS, pero usa APIs privadas de Qt y se rompe al actualizar Qt):
  no se incluye.
- Del Dock de S.O.I.A. faltan las insignias (número de avisos), que necesitan un plugin en
  C++, y las miniaturas de ventanas (el menú lista las ventanas en su lugar). Detalles en
  [docs/dock-macos.md §5](../../docs/dock-macos.md#5-prototipo-soia-dock-171226).
