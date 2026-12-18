# Barra de tareas tipo Dock (estilo macOS) — investigación y propuesta

> **Estado: propuesta, sin decidir.** Cambia la decisión 19 de [arquitectura.md](arquitectura.md)
> (barra estilo Windows aprobada por Manu). Hace falta su visto bueno antes de tocar la imagen.
> Investigación del 16/12/2026. Las fuentes están enlazadas en cada punto; lo marcado
> **[E]** es estimación o no se pudo verificar.

## 1. Qué hay que reproducir

S.O.I.A. no usa recursos de Apple (iconos, fuentes, nombre "Dock"/"macOS"): se reproduce el
*comportamiento*, no la marca.

### Magnificación (zoom al pasar el ratón)

- **Curva de la patente de Apple** [US 7,434,177](https://patents.google.com/patent/US7434177B1/en)
  (antecesor del Dock): cada borde de icono se desplaza `d' = S·sin(π/2 · d/W)` según su
  distancia `d` al cursor (recortada a ±W), con `S = ((H−h)/2) / sin(π·h/(4W))`.
  La escala local resultante es una **campana coseno**; el punto bajo el cursor no se mueve y
  el Dock crece **simétrico respecto al cursor**, no respecto a su centro.
  No se ha podido confirmar que el Dock actual use exactamente esta fórmula [E].
- **Clave anti-temblores:** las distancias se miden siempre sobre el layout **sin aumentar**
  (así no hay realimentación). Es lo que fallan casi todos los clones baratos.
- **Entrada y salida:** no se anima cada icono; se anima solo la **intensidad global** del
  efecto de 0 a 1 en ~200 ms (ease-out al entrar, ease-in al salir), como hace Plank
  ([PositionManager.vala](https://github.com/ricotz/plank)). Lo ideal es un muelle con
  amortiguamiento crítico, que conserva la velocidad si el cursor cambia de rumbo
  ([WWDC23 «Animate with springs»](https://developer.apple.com/videos/play/wwdc2023/10158/)).
- **Valores de partida [E]:** icono base 48–64 px, aumento ×1,6–×2, radio W ≈ 2,5 iconos.

### Rebote, minimizar y ocultar

- **Rebote al abrir una app:** mientras arranca. Recreación fiel ([Harbor](https://github.com/eswick/harbor/blob/master/CAKeyframeAnimation%2BdockBounce.m)):
  tres saltos de 1,0 / 0,5 / 0,25 × la altura del icono en ~1,07 s. Rebote de atención:
  1 s (informativo) o hasta que el usuario atiende (crítico)
  ([AppKit](https://developer.apple.com/documentation/appkit/nsapplication/requestuserattentiontype/informationalrequest)).
- **Minimizar tipo "genio":** en KWin ya existe el efecto **Lámpara mágica** (Magic Lamp),
  250 ms por defecto. Solo funciona bien si el dock publica la geometría de cada icono
  (ver §3).
- **Ocultar automáticamente:** deslizamiento ~250 ms (Plank). El retardo de macOS no está
  documentado [E].
- **Aspecto:** fondo redondeado translúcido con desenfoque, punto bajo las apps abiertas,
  separador antes de la zona de recientes/papelera, etiqueta encima del icono.

### Qué hace que un clon "se sienta barato"

1. Medir contra el layout ya aumentado (temblor en los bordes).
2. Curva triangular (codos visibles) en vez de campana.
3. Anclar los extremos o recentrar el dock (los iconos saltan).
4. Animar por fotograma y no por tiempo (a 120 Hz va el doble de rápido).
5. Cambiar `width`/`height` cada fotograma en vez de transformar (`scale`), y re-rasterizar
   iconos o el desenfoque en cada cambio.
6. Zoom que aparece de golpe, sin rampa de entrada.

## 2. Qué existe ya (Fedora 45: Plasma 6.8.1, Qt 6.11.2, solo Wayland)

Comprobado en [mdapi](https://mdapi.fedoraproject.org/f45/pkg/crystal-dock) el 16/12/2026.

| Opción | Licencia | Zoom | Rebote | Desenfoque | Empaquetado | Riesgo |
|---|---|---|---|---|---|---|
| **Panel nativo de Plasma** con estilo dock (centrado, *Fit content*, flotante, *Dodge windows*, icontasks) | GPL (ya en la base) | No | No | Sí | En la base | Ninguno |
| **[Crystal Dock](https://github.com/dangvd/crystal-dock)** 2.16 | GPL-3.0 | Sí, parabólico | Sí | Solo translucidez [E] | **Repos oficiales de F45** | Issues de crash en 6.6 ([#259](https://github.com/dangvd/crystal-dock/issues/259)) y tras suspender ([#236](https://github.com/dangvd/crystal-dock/issues/236)); último commit abr-2026 |
| **[Krema](https://github.com/isac322/krema)** 0.13 | GPL-3.0+ | Sí, curvas configurables | Sí (+6 de atención) | Sí (acrílico) | COPR `isac322/krema` (F45) | "Work in progress"; usa APIs privadas de Qt y se rompe al cambiar Qt ([#173](https://github.com/isac322/krema/issues/173)) |
| **[Latte Dock NG](https://github.com/ruizhi-lab/latte-dock-ng)** | GPL-3.0 | Sí | [E] | [E] | COPR | Ligado al soname de libplasma (bloquea actualizaciones de Plasma), 1 mantenedor, cambios diarios. **Descartado** |
| Latte Dock original | GPL | — | — | — | Retirado de Fedora | No funciona en Plasma 6. **Descartado** |
| Plasmoides con zoom (WaveTask, plasma-macos-dock, Fancy Tasks NG) | GPL | Sí | Algunos | Del panel | No | Exigen un panel de 86–100 px cuya franja transparente roba espacio y clics (§3). **Descartados** |
| Plank, Docky, DockbarX | GPL | — | — | — | — | Solo X11. **Descartados** |
| Dockyard | GPL-2.0 | — | — | — | — | Lee credenciales de otras apps y toca initramfs ([comss.ru](https://www.comss.ru/page.php?id=23384)). **Descartado por seguridad** |

KDE ha dicho que **no** añadirá el zoom al gestor de tareas oficial
([bug 495100](https://bugs.kde.org/show_bug.cgi?id=495100), RESOLVED INTENTIONAL), y desde
Plasma 6.6 su QML va compilado y ya no se puede sobrescribir.

## 3. Por qué el zoom no cabe en un panel de Plasma

- El panel es una ventana layer-shell del tamaño exacto de su grosor; los applets se recortan
  a ella ([panelview.cpp](https://invent.kde.org/plasma/plasma-workspace/-/blob/master/shell/panelview.cpp)).
  Un icono aumentado no puede "salirse" hacia arriba.
- El truco de un panel muy alto y transparente bloquea los clics en esa franja y reserva
  espacio de pantalla a las ventanas.
- Un dock de verdad es una **ventana propia** de tamaño fijo (alto = icono × aumento + margen
  del rebote) con una **máscara de entrada** (`QWindow::setMask` → `wl_surface.set_input_region`)
  para que lo transparente deje pasar los clics. Así lo hacen Latte y Crystal Dock.
- Lista de ventanas: el módulo QML `org.kde.taskmanager` (libtaskmanager, el mismo que usa
  Plasma) da el modelo completo, incluido `IsStartup` (para el rebote) e
  `IsDemandingAttention`. Funciona también con las apps Flatpak (Firefox y VLC, comprobado en
  la VM el 17/12/2026).
- Para que la Lámpara mágica vuele al icono correcto, el dock debe publicar la geometría de
  cada icono (`requestPublishDelegateGeometry`) y no competir con otro gestor de tareas.

## 4. Propuesta

Por etapas, dejando siempre la opción segura como respaldo:

1. **Ya (riesgo cero):** panel nativo con aspecto de dock: abajo y centrado, *Fit content*,
   flotante, *Dodge windows*, iconos de 48–64 px, fondo translúcido con desenfoque y la
   Lámpara mágica como efecto de minimizar. Es lo que hace hoy el tema WhiteSur para
   Plasma 6 ([layout.js](https://raw.githubusercontent.com/vinceliuice/WhiteSur-kde/master/plasma/look-and-feel/com.github.vinceliuice.WhiteSur/contents/layouts/org.kde.plasma.desktop-layout.js)).
   Sin zoom ni rebote.
2. **Evaluar en VM Crystal Dock** (paquete oficial de Fedora, sin repos externos) y,
   en paralelo, **Krema** (más fiel, más frágil): fluidez a 60/120 Hz, suspender/reanudar,
   varios monitores, escalado fraccional, minimizar hacia el icono, conexiones de red
   (`soia-privacy-check`).
3. **Si ninguno es suficientemente fluido y estable: dock propio `soia-dock`** en Qt Quick +
   LayerShellQt + `org.kde.taskmanager`, con la curva de la patente, `scale` sobre texturas
   del tamaño máximo, rampa global con muelle y rebote ligado a `IsStartup`. Estimación [E]:
   2–3 semanas para un MVP (tareas, zoom, rebote, indicadores, ocultar, minimizar) y 4–8
   más de pulido. Riesgos: el protocolo de bordes de KDE (`kde_screen_edge_v1`) es interno
   y el QML de `org.kde.taskmanager` no es API estable: hay que probar cada versión de Plasma.

Cualquier opción debe cumplir las reglas del proyecto: licencia libre, sin telemetría, nada
nuevo que se conecte a la red sin documentarlo en [conexiones.md](conexiones.md), y el
usuario puede volver a la barra clásica.

## 5. Prototipo soia-dock (17/12/26)

Se ha adelantado la etapa 3 como experimento: [experimentos/dock-macos/soia-dock/](../experimentos/dock-macos/soia-dock/)
(modo `soia` de `soia-probar-dock`). Probado en la VM de la ISO nueva (Plasma 6.8, Qt 6.12,
VirtualBox con aceleración 3D).

### Cómo está hecho

- **Applet de Plasma en QML puro**, sin compilar: corre dentro de `plasmashell`, que ya tiene
  cargadas Qt y libtaskmanager y el permiso de Wayland para la lista de ventanas. No añade
  ningún proceso ni dependencia: usa `org.kde.layershell` y `org.kde.taskmanager`, que ya
  están en la imagen.
- **Ventana propia layer-shell** anclada a un borde (abajo, izquierda o derecha), con zona
  exclusiva del alto de la barra: las ventanas maximizadas no se meten debajo. Para los
  laterales se gira 90° la misma escena (y los iconos y el texto al revés): un solo código
  para las tres posiciones.
- **Aumento** con la campana coseno de §1 integrada en forma cerrada
  (`X(u) = u + g·R·(G(t) − ½)`): medida sobre la fila sin aumentar (sin temblores), el punto
  bajo el cursor no se mueve, ×2 en el icono y radio de 2,5 iconos. Cada icono calcula su
  hueco con dos senos por evento de ratón, sin crear objetos.
- **Todo el movimiento con muelles de amortiguamiento crítico** (`springStep` en `zoom.js`,
  solución exacta de la ecuación: estable con cualquier paso). Llegan sin pasarse y, si se
  interrumpen a medias (entrar y salir rápido), conservan la velocidad en vez de dar un
  tirón, como en macOS. Se usan para la intensidad del aumento (0 → 1, ~0,18 s), para
  aparecer y esconderse y para seguir al cursor (ver abajo).
- **Animaciones guiadas por fotogramas** (`FrameAnimation`): todo avanza una vez por
  fotograma, al ritmo de la pantalla, y como mucho 20 ms por fotograma. Así un fotograma que
  llega tarde retrasa la animación en vez de hacerla saltar. Solo corre mientras algo se
  mueve; las velocidades de los muelles se guardan en un objeto JS que no avisa a ningún
  enlace. Si el usuario desactiva las animaciones de Plasma, el Dock también.
- **Iconos rasterizados una vez** al tamaño máximo y escalados por la GPU (`scale`).
- **Rebote** mientras la app arranca (`IsStartup`): saltos en parábola de 400 ms, uno como
  mínimo y como máximo 8 s.
  Es una sola animación de la ventana, porque Plasma sustituye el icono del lanzador por el
  de la app que arranca y luego por el de su ventana.
- **Lámpara mágica:** cada icono publica su posición (`requestPublishDelegateGeometry`) al
  aparecer su ventana, al terminar el aumento y justo antes de minimizar. Comprobado: el genio
  va hacia el icono.
- **Nombre de la app** en un único globo que sigue al icono bajo el cursor, con fundido
  (`OpacityAnimator`, en el hilo de dibujo) y posiciones en píxeles enteros; en los extremos
  se desplaza hacia dentro en vez de agrandar la ventana.
- Sin desenfoque, sombras ni capas: un rectángulo translúcido con los colores del tema.

### Personalización

Botón derecho sobre el Dock → **Configurar el Dock…** (ventana de ajustes de Plasma, con
Aceptar, Aplicar y Cancelar). Todas las opciones están en `contents/config/main.xml`.

**Pensada para entenderse de un vistazo (18/12/26).** Lo de uso diario está a la vista y con
dibujos; lo fino, plegado debajo, para quien quiera afinar:

- Arriba, una **vista previa en directo**: una pantalla en miniatura, a la escala de la del
  usuario, con el Dock en su sitio, su aspecto y el aumento como con el ratón encima
  (`DockPreview.qml` y `MiniDock.qml`, con la misma curva del aumento que el Dock). Cambia al
  momento con cada ajuste, antes de pulsar Aplicar.
- **Estilos rápidos** en tarjetas con su dibujo: Clásico (el de serie), Cristal, Oscuro y
  Mínimo. Cambian solo el aspecto; se marca el que coincide con lo elegido, o se avisa de que
  es un estilo propio.
- **Las cinco decisiones de siempre**: posición (tres tarjetas con una pantalla dibujada),
  tamaño de los iconos y aumento (deslizadores con los extremos en palabras: «Pequeños …
  Grandes», «Nada … Mucho»), fondo (cuatro tarjetas con el Dock dibujado) y cuándo se ve
  (tres opciones con una línea que explica cada una).
- **Grupos plegados**, con una línea que dice qué hay dentro: «Color y forma» (o «Cristal y
  forma»: tono, desenfoque, curvatura del borde y brillo; opacidad, color, esquinas, borde,
  sombra), «Tamaños y espacios», «Iconos e indicadores» y «Ocultar y pantallas». Solo se
  enseñan las opciones que valen para el fondo elegido.
- Un botón **«Volver al aspecto de serie»**.
- La página **Comportamiento** queda en tres bloques cortos: animaciones (velocidad en cinco
  pasos, rebotes), ratón (clic, clic con la rueda, girar la rueda) y qué apps salen, más unos
  trucos (arrastrar, soltar archivos, botón derecho).
- Detalles: la rueda del ratón desplaza la página y no cambia deslizadores ni listas por
  accidente (pasaba: al bajar por la página se cambiaba el aumento); cada opción está en una
  sola página (si no, al aplicar una pisaría a la otra); las tarjetas se eligen también con
  el teclado y se anuncian como botones de opción a los lectores de pantalla.
- Con un **color propio** en la barra, los iconos monocromos, el indicador y el globo del
  nombre toman colores claros u oscuros según la barra y no según el tema: en una barra
  oscura con tema claro ya no desaparecen.

Comprobado en la VM: los estilos rápidos y «Volver al aspecto de serie» cambian la vista
previa al momento y se aplican al Dock; los grupos se despliegan; la rueda ya no cambia
nada; sin errores de QML (Plasma avisa de «Created graphical object was not placed in the
graphics scene» en las dos páginas, también en la más sencilla, que no crea nada fuera de
lo normal: parece venir de la propia ventana de ajustes de Plasma; no se ha confirmado).

| Página | Opciones |
|---|---|
| Dock | Vista previa; estilos rápidos; posición; tamaño de los iconos; aumento; fondo (translúcido, cristal líquido, opaco, sin fondo); cuándo se ve (siempre, ocultar automáticamente, ocultar si una ventana lo tapa). Plegado: color o tono, opacidad, tono, desenfoque y curvatura del cristal, brillo que sigue al ratón, esquinas, borde, sombra; iconos que crecen, separación, grosor de la barra, distancia al borde; nombre al pasar el ratón, resaltado, marca de apps abiertas (punto, raya o uno por ventana; color), papelera; esperas para ocultarse y aparecer, pantallas |
| Comportamiento | Velocidad de las animaciones; rebote al abrir y cuando una app pide atención, y su altura; clic en la app de delante para minimizarla; clic con la rueda (otra ventana, cerrar o nada); girar la rueda para pasar por las ventanas; un icono por app o uno por ventana; solo el escritorio virtual y la actividad actuales |

**Cristal líquido (rehecho el 18/12/26, a imagen del «Liquid Glass» de Apple).** Apple lo
describe (WWDC25, *Meet Liquid Glass*) como un material que **curva la luz** en el borde
(*lensing*) en vez de solo difuminarla, con **reflejos** que responden al movimiento, capas
que **se adaptan** a lo que hay detrás y un tono que lo tiñe. Aquí se imita con un sombreador
propio (`shaders/glass.frag`, compilado con `qsb` a `glass.frag.qsb`) sobre lo que hay detrás:

- **Qué hay detrás:** el desenfoque de KWin para una ventana propia solo se pide desde C++
  (`KWindowEffects::enableBlurBehind`); la ventana de Plasma que lo ofrece a QML
  (`PlasmaWindow`) aplica la máscara de su marco, que también es la zona de clics, y aquí la
  ventana crece y es transparente alrededor de la barra. Así que el Dock lee **el fondo de
  escritorio** de su pantalla (lo pregunta a Plasma por D-Bus local,
  `org.kde.PlasmaShell.wallpaper`, y se entera de los cambios con `wallpaperChanged`),
  pinta una **tira** a lo largo de su borde a media resolución, con una copia en espejo más
  allá del borde, y la **desenfoca una sola vez** con `MultiEffect`. Mientras se anima, el
  cristal solo lee esa textura: no se captura nada en cada fotograma.
- **Refracción del borde:** en el bisel (un cuarto de círculo de ~24 % del grosor), el
  sombreador lee lo que hay un poco más fuera, **nítido**, comprimido hacia dentro y con una
  pizca de aberración cromática (rojo y azul se separan un poco); hacia el centro pasa a
  verse desenfocado, como a través de cristal grueso.
- **Viveza y tono:** el fondo se satura un poco y se aclara (u oscurece con tema oscuro), y
  se tiñe con el tono elegido.
- **Reflejos:** un canto brillante donde la luz (de arriba a la izquierda) da de frente, un
  reflejo más suave en el canto contrario, luz en el bisel y, si se quiere, un brillo que
  sigue al cursor por dentro de la barra.
- **Se adapta:** si una ventana pasa por detrás del Dock (o el fondo no es una imagen o un
  color que se pueda leer, p. ej. una presentación de diapositivas), lo de detrás ya no es el
  fondo de escritorio y el cristal **se esmerila** (280 ms, como hace Apple sobre contenido
  que no puede refractar).
- **Ajustes:** tono (cuánto se tiñe), desenfoque, refracción del borde y el reflejo que sigue
  al ratón.

El compositor coloca el Dock en el **espacio libre** de la pantalla (sin las barras de Plasma,
que da `Plasmoid.containment.availableScreenRect`): con la barra de arriba, un Dock lateral
queda 16 px más abajo que en el centro de la pantalla (medido en la VM). El cristal y «ocultar
si una ventana lo tapa» usan ese espacio. Comprobado en la VM con el fondo de S.O.I.A. y con
otro con muchos bordes (Altai): abajo y a la izquierda, con el desenfoque y la refracción a 0
el fondo dentro del cristal continúa sin saltos el de fuera; con una ventana detrás se
esmerila. **Consumo** frente a la versión anterior del cristal (`b501dfc`), alternando cuatro
rondas con el mismo barrido del ratón: igual o algo menos (plasmashell 3,9–4,6 % frente a
4,4–5,1 %; KWin 2,9–4,2 % frente a 3,5–4,5 %); en reposo, plasmashell 0,15 % y KWin 0 %.
Límite: con un fondo animado o de otro tipo (no imagen ni color), o en pantallas sin barra de
Plasma con otras barras propias, el cristal se esmerila o puede desviarse unos píxeles.

**Ocultar si una ventana lo tapa:** el Dock se ve mientras ninguna ventana del escritorio
y la actividad actuales (no minimizada) pisa su sitio, y se oculta como con «ocultar
automáticamente» cuando alguna lo pisa. Se calcula con la geometría de las ventanas del
modelo de tareas, como mucho una vez cada 60 ms y solo en ese modo. Comprobado en la VM:
ventana pequeña arriba, el Dock se ve; al estirarla hasta abajo, se oculta; al encogerla,
vuelve.

**Sombra:** `Kirigami.ShadowedRectangle` dibuja fondo y sombra con un solo sombreador, sin
desenfoque. Viene apagada: necesita un margen transparente alrededor de la barra que no deja
pasar clics, y en el cristal la sombra se vería a través del fondo y lo oscurecería, así que
solo se ofrece en translúcido y opaco.

Menú del botón derecho sobre un icono: la lista de sus ventanas (con una marca en la activa;
al elegir una, pasa delante), abrir una ventana nueva, mantener en el Dock o quitarlo, mover
a la izquierda o a la derecha, cerrar (o cerrar todas sus ventanas) y configurar. Las apps
fijadas se guardan en la configuración del applet.

**Arrastrar:** un icono por el Dock lo cambia de sitio (los demás se apartan con una
animación de 180 ms y el orden se guarda); una app desde el menú la fija; archivos sobre una
app los abren con ella y sobre la papelera los tiran. Mientras se arrastra desde otra app,
el Dock no cambia de tamaño (KWin 6.8 sigue dando las posiciones con el tamaño que tenía la
ventana al entrar, y el archivo caería en el icono de al lado) y se resalta el icono de
destino.

**Papelera:** al final, tras una línea. Clic: la abre en el gestor de archivos
(`kioclient exec trash:/`). Soltar archivos: `kioclient move <archivos…> trash:/`, una sola
orden para todos, con cada dirección entre comillas simples escapadas, solo direcciones `file:` (probado con un
archivo llamado `prueba 'dock' $(echo hola).txt`: va a la papelera y no se ejecuta nada). El
icono pasa a «llena» con un `FolderListModel` sobre `~/.local/share/Trash/files`, que vigila
la carpeta con inotify, sin sondear. No la vacía: eso se hace desde Dolphin, que pide
confirmación. Las direcciones se leen de `text/uri-list`, porque con el portal de
transferencia de archivos (Dolphin en Plasma 6.8) `drop.urls` trae la clave del portal.

**Pide atención:** si una ventana pide atención (`IsDemandingAttention`), su icono rebota tres
veces y se queda un punto naranja hasta que la atiendes. No rebota sin parar: gastaría CPU
todo el rato.

**Varias pantallas:** con «En todas las pantallas», un `Instantiator` crea un Dock por
pantalla (`Qt.application.screens`); al conectar o quitar una, se crean o se cierran. Cada uno
aumenta sus iconos por su cuenta y publica para la Lámpara mágica solo las ventanas de su
pantalla. La ventana se muestra después de darle su pantalla **y su posición**: al mostrarla,
Qt elige la pantalla que contiene la posición de la ventana (0, 0 si no se da) y la
superficie de capa se queda en la principal.

**Ocultar automáticamente:** el Dock se esconde 0,6 s después de que salga el ratón (con un
muelle, hacia el borde), deja una franja de 2 px que lo hace aparecer y no reserva espacio,
así que las ventanas pueden llegar al borde. Comprobado en la VM en las tres posiciones. Al
tocar el borde, los iconos bajo el cursor se aumentan mientras aparece, sin mover el ratón:
al crecer la ventana, Qt repite el último evento con la posición vieja (arriba del todo de la
ventana nueva) y el Dock lo ignora hasta que el ratón se mueve de verdad.

**Revisión de fallos (18/12/26).** Una revisión del código encontró 25 problemas; se han
corregido 23 (y uno en parte):

- Un arrastre de texto o de una pestaña sobre el Dock lo dejaba «arrastrando» para siempre
  (Qt no avisa de la salida si el destino no acepta): el `DropArea` solo acepta
  `text/uri-list`. Tras soltar archivos se limpia el estado aunque no llegue la salida.
- Con ocultar automáticamente, si el ratón se iba mientras un icono rebotaba, el Dock ya no
  se ocultaba: al acabar el rebote se vuelve a armar. Con el Dock oculto no se rebota (no se
  vería; queda el punto naranja).
- Mientras un icono rebotaba, la ventana crecía como al aumentar (hasta 8 s de franja
  transparente que se comía los clics de la app recién abierta): ahora solo crece lo que
  sube el salto. Y el rebote de un icono aumentado se cortaba por arriba: el hueco es aumento
  más salto.
- La lista de ventanas del menú guardaba números de fila que caducan si se abre o cierra otra
  app con el menú abierto: ahora guarda índices persistentes del modelo, no se vacía al
  cerrarse el menú (el clic llega después) y las acciones comprueban que la app sigue ahí.
- Reordenar arrastrando se termina si se abre o cierra otra app a la vez (los índices
  cambian), y solo avanza si el modelo aceptó el movimiento.
- «Pantalla principal» es ahora la de la barra del applet (en Wayland, Qt no sabe cuál eligió
  KDE), y conectar otra pantalla no cierra y vuelve a crear el Dock.
- Una ventana que cambia de pantalla vuelve a publicar su icono para la Lámpara mágica.
- El tamaño de los iconos se reduce si el Dock aumentado no cabe en la pantalla.
- La sombra ya no oscurece el fondo; el brillo del cristal no se sale con pocos iconos.
- Papelera: una sola orden para todos los archivos, un segundo clic mientras la anterior
  sigue en marcha ya funciona, y el icono pasa a «llena» aunque la carpeta no existiera
  (cuenta nueva). Un `.desktop` soltado sobre la papelera se tira en vez de fijarse.
- Al abrir o cerrar una app en el borde derecho, los iconos ya no se deslizan al revés; la
  fila no se mueve medio píxel al aumentar (crecimiento par, posición redondeada).
- Tras aparecer desde el borde, mover el ratón en vertical ya cuenta; «ocultar si una
  ventana lo tapa» comprueba también mientras se arrastra la ventana; la rueda empieza de
  cero en cada icono y da un paso por evento; el clic central sobre la papelera respeta «Nada».

Quedan sin tocar, por menores: la papelera de otros discos (`.Trash-UID`) no cuenta para el
icono, y si las animaciones de Plasma están desactivadas de una forma que Kirigami no
detecte, el Dock anima igual. Aparte, en Breeze los deslizadores de los ajustes muestran una
regla de marcas (sale de `stepSize`, como antes); los valores ya se guardan redondos.

**Segunda revisión (18/12/26).** Otra revisión del código, después de la anterior, encontró
15 problemas más. Corregidos:

- Pulsar un icono, sacarlo del Dock y soltar fuera dejaba el Dock creyendo que el ratón seguía
  dentro (Wayland sigue mandando movimientos con el botón pulsado): con ocultar
  automáticamente, no se ocultaba. Comprobado en la VM.
- Solo podía rebotar un icono a la vez: al abrir una segunda app, la primera caía de golpe.
  Ahora cada app rebota por su cuenta (comprobado: dos apps abiertas seguidas rebotan a la
  vez), y el rebote de atención con un icono por ventana solo mueve la que la pide.
- La zona que mantiene el aumento llegaba por encima del icono hasta la altura del rebote.
- En «solo una pantalla», las ventanas de otras pantallas no tenían destino para la Lámpara
  mágica.
- El sitio del Dock (para «ocultar si una ventana lo tapa», el cristal y el tamaño máximo de
  los iconos) se calculaba centrado en la pantalla entera, no en el espacio libre (ver
  arriba), y no se recalculaba al cambiar la distancia al borde, el relleno o la resolución.
- Mientras se arrastra un archivo, el tamaño de la ventana queda congelado del todo (también
  si se abre una app o empieza un rebote).
- Conectar un monitor ya no vuelve a crear el Dock si su pantalla no cambia; cambiar el
  ajuste de pantallas no deja Docks con una pantalla rota un instante.
- Papelera: en una cuenta nueva, si lo primero se tira desde Dolphin, el icono ya pasa a
  «llena» (al arrancar, si la carpeta no existe, KIO la crea); el modelo ya no ordena la
  papelera entera en cada cambio; el resaltado bajo el cursor también sale en la papelera.
- Con el cursor quieto, si cambia el número de iconos se vuelve a calcular cuál hay debajo.
- Menos trabajo por fotograma: la altura del icono para el globo del nombre solo se calcula
  para el icono que lo muestra, y con «Sin fondo» no se crea el rectángulo invisible.
- Textos de los ajustes: «Solo en la pantalla de la barra superior» y un aviso de que los
  iconos se reducen solos si no caben.

Comprobado en la VM tras los cambios: cristal líquido, ocultar si una ventana lo tapa, los
estilos de indicador, el resaltado, la rueda (pasa de una ventana de Dolphin a otra), la
lista de ventanas del menú, abrir una app desde el Dock oculto (se vuelve a ocultar al
acabar el rebote), la sombra y la ventana de ajustes, sin errores de QML. Consumo frente a
`265b819`, alternando tres rondas con el mismo barrido del ratón: igual o algo menos
(plasmashell 10,9–15,0 % frente a 13,7–17,3 %; KWin 19,6–21,4 % frente a 16,7–22,4 %, dentro
del ruido); en reposo, plasmashell 0,1 % y KWin 0 %.

**Comprobado en la VM (18/12/26), con dos pantallas:** reordenar arrastrando, lista de
ventanas del menú, papelera (abrir, soltar, icono lleno), resaltado al soltar, rebote de
atención (tres saltos en 1,7 s y punto naranja), aparecer aumentado y un Dock en cada
pantalla. Consumo frente a la versión anterior (`55a60a4`), alternando tres rondas con el
mismo barrido del ratón: igual (plasmashell 15–16 % en las dos, KWin 21–23 %); en reposo,
plasmashell 0,1 % y KWin 0 %.

### Consumo medido en la VM

`plasmashell` y `kwin_wayland`, % de un núcleo (de `/proc/<pid>/stat`), escritorio sin
ventanas. Ratón movido con un dispositivo uinput cada 16 ms (60 Hz).

| Situación | plasmashell | kwin_wayland | RSS plasmashell |
|---|---|---|---|
| En reposo (10 s) | **0,0 %** | 0,0 % | 332 MiB (371 MiB con el Dock nativo) |
| Cursor quieto encima del Dock | **0,0 %** | 0,0 % | — |
| Cursor moviéndose por el escritorio (referencia: solo el cursor) | 2,3 % | 9,7 % | — |
| Cursor moviéndose sin parar por el Dock nativo (sin aumento) | 3,7 % | 11,2 % | — |
| Cursor moviéndose sin parar por el Dock de S.O.I.A. (aumento ×2) | 9,8 % | 17,0 % | — |
| Igual, con el aumento apagado (`maxZoom` = 1) | 3,7 % | 11,5 % | — |

- La lógica del aumento cuesta lo mismo que el Dock nativo (fila de `maxZoom` = 1): el resto
  es redibujar a 60 fotogramas por segundo mientras el cursor se mueve.
- Por fotograma (`qt.scenegraph.time.renderloop`, 532 fotogramas): preparar la escena
  0,00 ms, dibujarla 0,01 ms; el tiempo se va en el intercambio de búferes con la GPU virtual
  (1,3 ms de media). En un equipo real con GPU ese coste es menor [E].
- Fuera de la VM, el cálculo de la curva: 100 000 eventos con 12 iconos en 4 ms (Node.js).

### Seguir al cursor sin tirones (medido el 17/12/26)

Con un registro de cada fotograma en la VM (barrido del ratón de lado a lado, 6 px cada
16 ms, 354 fotogramas con el aumento completo):

- **Problema:** los eventos del ratón no llegan al compás de la pantalla. Unos fotogramas
  recibían 0 eventos, otros 2 o 3, así que los iconos avanzaban 0, 6, 12 o 18 px según el
  fotograma: un temblor que se nota aunque la animación vaya a 60 fps.
- **Solución:** el evento solo guarda la posición del cursor; cada fotograma la sigue con un
  muelle crítico rápido (ω = 70/s). Se compararon varios filtros con el movimiento grabado:

| Filtro | Irregularidad del avance por fotograma (desv. típica) | Tirón (percentil 95) | Retraso a 360 px/s | Se pasa al parar |
|---|---|---|---|---|
| Sin filtro (antes) | 1,65 px | 6,0 px | 0 | no |
| Exponencial (τ = 22 ms) | 0,90 px | 3,0 px | 5 px | no |
| Filtro α-β (predice la velocidad) | 0,64 px | 1,8 px | 1 px | **sí, hasta 9 px** |
| **Muelle crítico ω = 70/s** (actual, medido en la VM) | **0,73 px** | **2,0 px** | 7 px | no |

  El filtro α-β casi no tiene retraso, pero al parar el ratón los iconos se pasan y vuelven:
  se descartó. El retraso del muelle (7 px, una décima de icono) no se aprecia.
- **Coste:** comparando la versión anterior y la nueva de forma alterna (3 rondas, mismo
  barrido de 18 s), plasmashell pasa de 9,7–10,5 % a 11,1–11,8 % de un núcleo y KWin no
  cambia (17–19 %). Unos 0,6 puntos son el suavizado del cursor (dibuja también los
  fotogramas en los que no llega ningún evento); el resto, el globo con fundido y la escena
  que gira. En reposo, igual que antes: 0,0 %. Las medidas de CPU en la VM varían mucho si
  Windows tiene otras apps abiertas (la misma prueba dio entre 12 % y 30 %): por eso se
  comparan las dos versiones alternándolas.

### Fluidez de las animaciones (medido el 17/12/26)

Hora de cada fotograma dibujado por el Dock (registro temporal en la VM, 4 entradas y 4
salidas del ratón):

| Motor de animación | Intervalo entre fotogramas | Mayor salto de intensidad en un fotograma |
|---|---|---|
| `NumberAnimation` (reloj de Qt), primera versión | 16 ms con uno de 28–36 ms cada 3 | **0,42** al entrar (golpe visible) |
| Paso por fotograma con `update()` manual | 12–16 ms (hasta ~80 fps: fotogramas que la pantalla no muestra) | 0,18 |
| `FrameAnimation` con paso máximo de 20 ms y curvas de Qt | 16 ms constantes (60 Hz) | 0,19 al entrar, 0,13 al salir |
| **`FrameAnimation` con muelles** (actual) | **16 ms constantes** (60 Hz) | 0,15 al entrar; sin cortes si se sale a medias |

- El golpe venía de que la ventana del Dock crece al entrar el ratón: la gráfica tarda unos
  30 ms en preparar la superficie nueva y la animación por reloj saltaba ese hueco de golpe.
- El rebote también va a 16 ms de media: parábola de 29 px (60 % del icono) en 400 ms al
  abrir Dolphin desde el Dock.
- En reposo no corre nada: hilo de dibujo de plasmashell 0,0 % y hilo principal 0,0–0,1 %
  (20 s). Entrar y salir del Dock 8 veces en 5,5 s: plasmashell 2,9 %, KWin 4,0 %.

### Animaciones de ventanas (abrir, cerrar, minimizar) en la VM

Son efectos de KWin (`scale`, Lámpara mágica), no del Dock. Medido en la VM:

- **Dentro de la VM gastan poco:** minimizar y restaurar Dolphin 4 veces en 5,5 s deja KWin
  en un 5–6 %. Quitar el desenfoque (`blur`) no cambia nada; la Lámpara mágica gasta algo
  más que *Squash* (6 % frente a 4,7 %). Quitar el cursor que rebota al abrir una app
  (`startupfeedback`) tampoco cambia nada.
- **El freno está fuera:** el proceso de VirtualBox en Windows pasa del 20 % al 65 % de un
  núcleo mientras duran esas animaciones (gráfica VMSVGA con 3D sobre una RTX 3060,
  VirtualBox 7.0.6). Los tirones que se ven al abrir y cerrar ventanas en la VM vienen de
  emular la gráfica, no de S.O.I.A.
- La fluidez real de abrir, cerrar y minimizar hay que juzgarla en un equipo de verdad
  (tarea `f1-prueba-hardware-real`). Una versión más nueva de VirtualBox podría ir mejor
  [E]. Lo que sí dependía de nosotros, el diseño de la animación de abrir y cerrar, se ha
  rehecho: §6.

### Lo que falta

- **Clics a los lados de la barra:** en reposo, la ventana solo es 1 px más ancha que la
  barra por cada lado. Mientras los iconos están aumentados la ventana crece y esa zona
  transparente no deja pasar clics, porque una ventana QML no tiene máscara de entrada; como
  el ratón está entonces sobre el Dock, apenas se nota. Quitarla del todo exige C++
  (`QWindow::setMask`).
- **Insignias (número de avisos sobre el icono):** no se pueden hacer en QML puro. Las apps
  las mandan con la señal `com.canonical.Unity.LauncherEntry` desde su propio servicio de
  D-Bus, y el vigilante de señales que ofrece Plasma a QML exige saber de antemano el
  servicio y la ruta. El gestor de tareas de Plasma lo hace en C++. Haría falta un plugin.
- **Vista previa de ventanas:** en su lugar, el menú del botón derecho lista las ventanas de
  la app, como el Dock de macOS. Las miniaturas en directo (`PipeWire`) gastarían bastante
  más.
- Con dos pantallas, el rebote se ve en los dos Docks (los dos muestran las mismas apps).
- Los textos están en español con `i18n()`, pero el experimento no trae catálogo de
  traducciones.
- `org.kde.taskmanager` no es API estable: ya cambió la firma de
  `requestPublishDelegateGeometry` entre Plasma 6.8 y la rama principal. Hay que probarlo con
  cada versión de Plasma.

## 6. Abrir y cerrar ventanas (18/12/26)

Al abrir y cerrar ventanas se notaba un retraso y un golpe. La animación es un efecto de
KWin: Plasma trae **«Escalar»** (`scale`), y el kit lo cambia por uno propio, **«Ventanas de
S.O.I.A.»** (`soia-ventanas/`, efecto en JavaScript de KWin, solo para el usuario y con
vuelta atrás).

### Qué fallaba en «Escalar»

Cálculo con su código (KWin 6.8) para una ventana de 1000 px de ancho a 60 Hz:

| | «Escalar» | «Ventanas de S.O.I.A.» |
|---|---|---|
| Abrir | 200 ms, del 80 % al 100 %, curva de salida | 220 ms, del **94 %** al 100 %, curva de salida |
| Primer fotograma al abrir | el borde salta **23 px** | el borde se mueve **6 px** |
| Cerrar | 200 ms, hasta el 80 %, curva de **entrada** | **160 ms**, hasta el 95 %, curva de salida |
| Primeros 50 ms al cerrar | la ventana sigue opaca al **98 %**: parece que no ha hecho caso | ya está al **32 %** de opacidad |
| Último fotograma al cerrar | el borde salta 23 px | casi quieto |

- **El retraso al cerrar** venía de la curva de entrada: arranca casi parada, así que en los
  primeros 50 ms la ventana apenas cambia y luego desaparece de golpe. Ahora responde desde
  el primer fotograma (un 28 % más transparente) y frena al final, como un muelle sin rebote.
- **El golpe al abrir** venía del recorrido: empezar al 80 % obliga a mover mucho el borde en
  pocos fotogramas. Con un recorrido corto el movimiento por fotograma es casi cuatro veces
  menor y se ve continuo; con una VM o un equipo que pierda algún fotograma, el salto que se
  nota también es menor.
- **Más nítida:** escalar una ventana emborrona su texto mientras dura. Al 94 % se emborrona
  mucho menos que al 80 %, y a los dos tercios de la animación la ventana ya está opaca al
  96 % y a poco más de 1 px de su tamaño final.
- Si una ventana se cierra mientras aún aparece, su animación se redirige hacia el cierre
  desde donde va, sin saltar antes a tamaño completo (comprobado en la VM cerrando Konsole
  en cuanto aparece).
- Igual que «Escalar», no anima menús, ventanas emergentes, el Dock, los paneles ni la
  pantalla de bloqueo, mantiene el desenfoque de las ventanas que lo piden y respeta la
  velocidad de animación de Plasma.

### Medido en la VM

Konsole abierta y cerrada 4 veces por ronda, 3 rondas con cada efecto, alternándolos:

- **Gasta lo mismo:** KWin 6,9–8,9 % con «Escalar» y 6,4–7,8 % con el nuevo (es el mismo
  trabajo: un escalado y una opacidad por fotograma, en la gráfica).
- **Los fotogramas que llegan tarde no dependen del efecto:** en los 350 ms después de
  aparecer la ventana llega tarde (más de 25 ms) el 19–21 % de los fotogramas con los dos;
  al cerrar, el 3–4 %. Medido con una sonda en el Dock que apunta la hora de cada
  fotograma.
- **Esos tirones al abrir son de la VM:** cada vez que aparece una ventana, KWin escribe en
  el registro errores del controlador gráfico de VirtualBox («Failed referencing shared
  surface», «Error -22»): 231 en una hora de pruebas, desde el arranque y con cualquier
  efecto. Es la gráfica emulada (VMSVGA, VirtualBox 7.0.6), no S.O.I.A.
- Grabar la pantalla con VirtualBox no sirve para medir esto: guarda unos 14 fotogramas por
  segundo aunque se le pidan 60.

### En el kit

`soia-probar-dock` (cualquier modo) instala el efecto con `kpackagetool6`, lo activa en
`kwinrc` en lugar de «Escalar» y lo carga; `restaurar` lo quita y vuelve a cargar los
efectos que hubiera antes. Al probarlo salió un fallo del kit: KWin **no carga ni descarga
efectos al releer `kwinrc`**, así que tras `restaurar` seguía la Lámpara mágica (y sin
«Squash») hasta volver a iniciar sesión. Ahora el kit se los pide por D-Bus uno a uno.
