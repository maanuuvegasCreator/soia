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
- **Ventana propia layer-shell** anclada abajo, con zona exclusiva del alto de la barra: las
  ventanas maximizadas no se meten debajo.
- **Aumento** con la campana coseno de §1 integrada en forma cerrada
  (`X(u) = u + g·R·(G(t) − ½)`): medida sobre la fila sin aumentar (sin temblores), el punto
  bajo el cursor no se mueve, ×2 en el icono y radio de 2,5 iconos. Cada icono calcula su
  hueco con dos senos por evento de ratón, sin crear objetos.
- **Entrada y salida** con una sola animación de la intensidad (0 → 1), con las duraciones de
  Plasma: si el usuario desactiva las animaciones, el Dock también.
- **Animaciones guiadas por fotogramas** (`FrameAnimation`): el aumento y el rebote avanzan
  una vez por fotograma, al ritmo de la pantalla, y como mucho 20 ms por fotograma. Así un
  fotograma que llega tarde retrasa la animación en vez de hacerla saltar (ver abajo).
- **Iconos rasterizados una vez** al tamaño máximo y escalados por la GPU (`scale`).
- **Rebote** mientras la app arranca (`IsStartup`): saltos en parábola de 400 ms, uno como
  mínimo y como máximo 8 s.
  Es una sola animación de la ventana, porque Plasma sustituye el icono del lanzador por el
  de la app que arranca y luego por el de su ventana.
- **Lámpara mágica:** cada icono publica su posición (`requestPublishDelegateGeometry`) al
  aparecer su ventana, al terminar el aumento y justo antes de minimizar. Comprobado: el genio
  va hacia el icono.
- Sin desenfoque, sombras ni capas: un rectángulo translúcido con los colores del tema.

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

### Fluidez de las animaciones (medido el 17/12/26)

Hora de cada fotograma dibujado por el Dock (registro temporal en la VM, 4 entradas y 4
salidas del ratón):

| Motor de animación | Intervalo entre fotogramas | Mayor salto de intensidad en un fotograma |
|---|---|---|
| `NumberAnimation` (reloj de Qt), primera versión | 16 ms con uno de 28–36 ms cada 3 | **0,42** al entrar (golpe visible) |
| Paso por fotograma con `update()` manual | 12–16 ms (hasta ~80 fps: fotogramas que la pantalla no muestra) | 0,18 |
| **`FrameAnimation` con paso máximo de 20 ms** (actual) | **16 ms constantes** (60 Hz) | 0,19 al entrar, 0,13 al salir |

- El golpe venía de que la ventana del Dock crece al entrar el ratón: la gráfica tarda unos
  30 ms en preparar la superficie nueva y la animación por reloj saltaba ese hueco de golpe.
- El rebote también va a 16 ms constantes (51 fotogramas en 800 ms, dos saltos).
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
- Por eso no se han cambiado los efectos de KWin: la fluidez real de abrir, cerrar y
  minimizar hay que juzgarla en un equipo de verdad (tarea `f1-prueba-hardware-real`).
  Una versión más nueva de VirtualBox podría ir mejor [E].

### Lo que falta

- **Clics a los lados de la barra:** la ventana es algo más ancha que la barra (deja sitio
  para crecer) y esa franja transparente no deja pasar clics, porque una ventana QML no tiene
  máscara de entrada. Arreglarlo exige C++ (`QWindow::setMask`) o un plugin.
- Ocultarse solo, varios monitores, reordenar y fijar apps arrastrando, menú contextual
  (cerrar, fijar), papelera, insignias y rebote de atención (`IsDemandingAttention`).
- `org.kde.taskmanager` no es API estable: ya cambió la firma de
  `requestPublishDelegateGeometry` entre Plasma 6.8 y la rama principal. Hay que probarlo con
  cada versión de Plasma.
