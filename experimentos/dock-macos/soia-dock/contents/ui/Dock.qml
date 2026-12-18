// Ventana del Dock: superficie layer-shell pegada a un borde, con aumento de iconos.
//
// Qué la hace ligera y fluida (ver docs/dock-macos.md §5):
// - En reposo no corre nada: sin ratón encima ni animaciones, no se ejecuta código ni se
//   vuelve a dibujar la escena.
// - Todo el movimiento lo lleva un único FrameAnimation, que solo funciona mientras algo se
//   mueve: avanza una vez por fotograma (al ritmo de la pantalla) y como mucho maxStepMs por
//   fotograma, así un fotograma tardío no provoca saltos.
// - El ratón no mueve los iconos directamente: guarda su posición y cada fotograma la sigue
//   con un muelle crítico muy rápido. Así los iconos avanzan lo mismo en cada fotograma
//   aunque los eventos del ratón no lleguen al compás de la pantalla, y se paran sin pasarse.
// - Aumento, aparición y salida con muelles de amortiguamiento crítico (zoom.js): se pueden
//   interrumpir a medias sin brusquedad, como en macOS.
// - El aumento se calcula en forma cerrada (dos senos por icono y fotograma, sin crear
//   objetos). Los iconos se rasterizan una vez al tamaño máximo y la GPU los escala.
// - Sin desenfoque ni capas (layer.enabled). La sombra opcional y el cristal líquido son
//   rectángulos y un sombreador de distancia (DockBackground.qml).
// - Para los bordes izquierdo y derecho se gira la misma escena 90° (los iconos y el texto
//   se giran al revés): un solo código para las tres posiciones.
// - La ventana solo es grande mientras hace falta (aumento, rebote, menú); en reposo mide lo
//   que la barra más 1 px por lado.
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.layershell 1.0 as LayerShell
import org.kde.plasma.extras as PlasmaExtras
import org.kde.taskmanager as TaskManager
import "zoom.js" as Zoom

Window {
    id: dock

    required property var tasksModel
    required property var cfg              // Plasmoid.configuration (contents/config/main.xml)
    required property var targetScreen     // elemento de Qt.application.screens
    required property bool primary         // el Dock de la pantalla principal
    required property int plasmaScreen     // número de esa pantalla en Plasma (fondo de escritorio)

    signal configureRequested()

    // Espacio libre de su pantalla (sin las barras de Plasma), relativo a ella: el
    // compositor ancla el Dock a su borde y lo centra en él.
    property rect freeArea: Qt.rect(0, 0, 0, 0)
    readonly property bool knownArea: freeArea.width > 0 && freeArea.height > 0
    readonly property real areaX: knownArea ? freeArea.x : 0
    readonly property real areaY: knownArea ? freeArea.y : 0
    readonly property real areaW: knownArea ? freeArea.width : (targetScreen ? targetScreen.width : 0)
    readonly property real areaH: knownArea ? freeArea.height : (targetScreen ? targetScreen.height : 0)

    // ---- Opciones ----
    readonly property string position: cfg.position === "left" || cfg.position === "right" ? cfg.position : "bottom"
    readonly property bool vertical: position !== "bottom"
    // En el borde derecho la escena gira al revés; se invierte el orden para que la primera
    // app quede arriba, como en el izquierdo.
    readonly property bool reversed: position === "right"
    readonly property int contentRotation: position === "left" ? 90 : (position === "right" ? -90 : 0)
    // Tamaño pedido, pero nunca tanto que el Dock aumentado no quepa en la pantalla.
    readonly property int iconSize: Math.max(16, Math.min(cfg.iconSize, fitIconSize))
    readonly property int fitIconSize: {
        const s = targetScreen;
        if (!s) {
            return 1000;
        }
        const available = (vertical ? areaH : areaW) - 16;
        const n = Math.max(1, count);
        const z = Math.max(1, cfg.maxZoom);
        const spread = Math.max(1, cfg.zoomSpread) * (z - 1);
        const sp = 2 * Math.round(Math.max(0, cfg.iconSpacing) / 2);
        const shadow = cfg.showShadow && (cfg.backgroundStyle === 0 || cfg.backgroundStyle === 1) ? 0.44 : 0;
        const perIcon = n + 2 * Math.max(0, cfg.barPadding) / 100 + shadow + spread;
        return Math.floor((available - 2 - sp * (n + spread)) / perIcon);
    }
    readonly property real maxZoom: Math.max(1, cfg.maxZoom)
    readonly property int spacing: 2 * Math.round(Math.max(0, cfg.iconSpacing) / 2)  // par: iconos en píxeles enteros
    readonly property int margin: Math.max(0, cfg.floatingMargin)
    // Ocultar automáticamente; con «apartarse de las ventanas», solo mientras una ventana
    // tapa el sitio del Dock (covered).
    readonly property bool autoHide: cfg.autoHide && (!cfg.dodgeWindows || covered)
    readonly property bool showLabels: cfg.showLabels
    readonly property bool showTrash: cfg.showTrash
    // Con un color propio, los iconos monocromos, el indicador «del texto» y el globo del
    // nombre toman colores claros u oscuros según la barra, no según el tema: si no, en una
    // barra oscura con tema claro (o al revés) no se verían.
    readonly property bool customBar: cfg.useCustomColor && cfg.backgroundStyle !== 2
    readonly property bool darkBar: Kirigami.ColorUtils.brightnessForColor(cfg.backgroundColor) === Kirigami.ColorUtils.Dark
    readonly property real speed: Math.max(0.25, cfg.animationSpeed)
    // Si el usuario desactiva las animaciones de Plasma, longDuration vale 0.
    readonly property bool animationsEnabled: Kirigami.Units.longDuration > 0

    // ---- Medidas, en el sistema del escenario (Dock abajo; se gira para los laterales) ----
    readonly property int slot: iconSize + spacing
    readonly property int pad: Math.max(2, Math.round(iconSize * Math.max(0, cfg.barPadding) / 100))
    readonly property int band: iconSize + 2 * pad                     // grosor de la barra
    readonly property real radius: slot * Math.max(1, cfg.zoomSpread)  // alcance del aumento
    readonly property int taskCount: icons.count
    readonly property int count: taskCount + (showTrash ? 1 : 0)      // la papelera es el último hueco
    readonly property int hopHeight: Math.round(iconSize * cfg.bounceHeight / 100)
    // Sitio por encima de la barra: el icono aumentado y, encima, lo que sube al rebotar.
    readonly property int zoomRaise: Math.ceil(iconSize * (maxZoom - 1))
    readonly property int raise: zoomRaise + (cfg.bounceOnLaunch || cfg.bounceOnAttention ? hopHeight : 0)
    readonly property int labelSpace: showLabels ? (vertical ? 280 : 40) : 0
    readonly property int growth: 2 * Math.ceil(radius * (maxZoom - 1) / 2)   // par: sin medio píxel
    // Con sombra, la ventana deja ese hueco alrededor de la barra para dibujarla (esa franja
    // transparente no deja pasar clics; por eso la sombra viene desactivada).
    readonly property int shadowSpace: cfg.showShadow && (cfg.backgroundStyle === 0 || cfg.backgroundStyle === 1) ? Math.round(iconSize * 0.22) : 0
    readonly property int restLength: count * slot + 2 * pad + 2 + 2 * shadowSpace
    readonly property int hiddenStrip: 2                                // franja que detecta el ratón al ocultarse

    // ---- Estado ----
    property real mouseTarget: 0     // cursor en la fila sin aumentar, según el último evento
    property real mouseU: 0          // cursor suavizado: es el que mueve los iconos
    // Cursor respecto al principio de la fila (para saber qué icono hay debajo). Se guarda
    // así porque la ventana crece por los dos lados sin que llegue un evento del ratón: la
    // posición dentro de la ventana cambia, pero respecto a la fila no.
    property real cursorRowX: 0
    property bool hovering: false    // cursor sobre la barra o sus iconos aumentados
    property bool inside: false      // cursor dentro de la ventana
    property int hoveredIndex: -1
    property bool menuOpen: false
    // Velocidades de los muelles. Es un objeto JS normal: cambiarlo no avisa a ningún enlace
    // (nada las dibuja), así cada fotograma hace el mínimo trabajo.
    readonly property var velocity: ({ mouse: 0, zoom: 0, reveal: 0 })

    property real zoom: 0            // intensidad del aumento, 0..1
    readonly property real zoomTarget: (dropActive ? dropExpanded && hovering : hovering || menuOpen) && revealWanted ? 1 : 0

    property bool revealWanted: true // ocultar automáticamente: ¿debe verse?
    property real reveal: 1          // 0 = escondido fuera de la pantalla, 1 = visible

    // Rebotes en curso, cada app por su cuenta (clave: DockIcon.key):
    // {phase: ms dentro del salto, hops: saltos mínimos que quedan, started, attention}.
    // Es un objeto JS normal (no avisa a nadie); bounceY ({clave: desplazamiento}) se
    // sustituye en cada fotograma de rebote para mover solo los iconos que saltan.
    readonly property var bounceState: ({})
    property var bounceY: ({})
    property int bounceCount: 0
    readonly property int hopDuration: Math.round(400 * speed)
    readonly property int maxBounceMs: 8000

    // Reordenar arrastrando un icono.
    property int pressIndex: -1
    property real pressX: 0
    property bool dragging: false
    property int dragIndex: -1
    property bool suppressClick: false
    // Arrastrando algo desde otra app sobre el Dock. Mientras dura, la ventana no cambia de
    // tamaño: KWin (6.8) sigue dando las posiciones del arrastre respecto al tamaño que tenía
    // la ventana al entrar, y si creciera el archivo caería en el icono de al lado. Si el
    // Dock estaba en reposo, no se aumenta: se resalta el icono de destino.
    property bool dropActive: false
    property bool dropExpanded: false

    // ---- Geometría ----
    readonly property bool shown: !autoHide || revealWanted || reveal > 0.001
    // Grande (aumento, nombre, menú) o, si solo rebota un icono, apenas lo que sube el salto:
    // la zona transparente de la ventana no deja pasar clics.
    readonly property bool expanded: dropActive ? dropExpanded
                                     : zoom > 0.001 || zoomTarget > 0 || menuOpen
    readonly property bool bouncing: bounceCount > 0
    // Mientras se arrastra algo desde otra app el tamaño queda congelado (ver dropActive),
    // aunque se abra o cierre una app o empiece un rebote.
    property int dropCross: 0
    property int dropMain: 0
    readonly property int crossLength: dropActive ? dropCross
                                     : shown ? margin + band + Math.max(shadowSpace, expanded ? raise + labelSpace : (bouncing ? hopHeight : 0)) : hiddenStrip
    // El nombre de las apps de los extremos se desplaza hacia dentro en vez de agrandar la
    // ventana: cuanto menor es la ventana, menos píxeles dibujan Plasma y KWin.
    readonly property int mainLength: dropActive ? dropMain : (expanded ? restLength + growth : restLength)

    readonly property real gain: (maxZoom - 1) * zoom
    readonly property real baseLeft: Math.round((mainLength - count * slot) / 2)
    readonly property real rowLeft: Zoom.magnify(0, mouseU, radius, gain)
    readonly property real rowRight: Zoom.magnify(count * slot, mouseU, radius, gain)
    readonly property int bandTop: crossLength - margin - band
    // Desplazamiento hacia el borde mientras aparece o se esconde.
    readonly property real slideOffset: (1 - reveal) * (margin + band + 4)

    color: "transparent"
    // Se muestra en Component.onCompleted, ya con su pantalla: la superficie de capa se
    // crea al mostrarse con la pantalla de la ventana. Al mostrarla, Qt elige la pantalla
    // que contiene su posición, así que la posición también es la de su pantalla (el
    // compositor la coloca luego según las anclas).
    visible: false
    transientParent: null
    screen: targetScreen
    x: targetScreen ? targetScreen.virtualX : 0
    y: targetScreen ? targetScreen.virtualY : 0
    width: vertical ? crossLength : mainLength
    height: vertical ? mainLength : crossLength

    LayerShell.Window.scope: "soia-dock"
    LayerShell.Window.screenConfiguration: LayerShell.Window.ScreenFromQWindow
    LayerShell.Window.layer: LayerShell.Window.LayerTop
    LayerShell.Window.anchors: position === "left" ? LayerShell.Window.AnchorLeft
                             : position === "right" ? LayerShell.Window.AnchorRight
                             : LayerShell.Window.AnchorBottom
    // Ocultándose solo no reserva espacio: las ventanas pueden llegar al borde.
    LayerShell.Window.exclusionZone: cfg.autoHide ? 0 : margin + band
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone

    // ---- Animación ----
    readonly property int maxStepMs: 20
    // Cursor: muelle crítico (sin pasarse al parar). Medido en la VM con el ratón grabado:
    // reparte el avance por igual entre fotogramas con ~7 px de retraso a 360 px/s.
    readonly property real cursorOmega: 70                       // 1/s
    readonly property real zoomOmega: 26 / speed                 // 1/s: ~0,18 s al 95 %
    readonly property real revealOmega: 22 / speed

    readonly property bool cursorMoving: Math.abs(mouseTarget - mouseU) > 0.05
    readonly property bool zoomMoving: Math.abs(zoom - zoomTarget) > 0.0005
    readonly property real revealTarget: !autoHide || revealWanted ? 1 : 0
    readonly property bool revealMoving: Math.abs(reveal - revealTarget) > 0.0005
    readonly property bool animating: cursorMoving || zoomMoving || revealMoving || bounceCount > 0

    FrameAnimation {
        running: dock.animating          // en reposo no se ejecuta nada por fotograma
        onTriggered: dock.step(frameTime * 1000)
    }

    // Un paso de animación por fotograma; elapsedMs es el tiempo desde el anterior.
    function step(elapsedMs) {
        const dt = Math.min(elapsedMs, maxStepMs) / 1000;
        if (!animationsEnabled) {
            mouseU = mouseTarget;
            zoom = zoomTarget;
            reveal = revealTarget;
            velocity.mouse = velocity.zoom = velocity.reveal = 0;
            clearBounces();
            updateHoveredIndex();
            schedulePublish();
            return;
        }

        if (cursorMoving) {
            const s = Zoom.springStep(mouseU, velocity.mouse, mouseTarget, cursorOmega, dt);
            const done = Math.abs(s.x - mouseTarget) <= 0.05;
            velocity.mouse = done ? 0 : s.v;
            mouseU = done ? mouseTarget : s.x;
        }

        if (zoomMoving) {
            const s = Zoom.springStep(zoom, velocity.zoom, zoomTarget, zoomOmega, dt);
            const done = Math.abs(s.x - zoomTarget) <= 0.0005;
            velocity.zoom = done ? 0 : s.v;
            zoom = done ? zoomTarget : Math.max(0, Math.min(1, s.x));
            if (done) {
                schedulePublish();
            }
        }

        if (revealMoving) {
            const s = Zoom.springStep(reveal, velocity.reveal, revealTarget, revealOmega, dt);
            const done = Math.abs(s.x - revealTarget) <= 0.0005;
            velocity.reveal = done ? 0 : s.v;
            reveal = done ? revealTarget : Math.max(0, Math.min(1, s.x));
            if (done) {
                schedulePublish();
            }
        }

        if (bounceCount > 0) {
            const offsets = {};
            let n = 0;
            for (const key in bounceState) {
                const b = bounceState[key];
                b.phase += dt * 1000;
                if (b.phase >= hopDuration) {
                    // Como macOS: los saltos pedidos y, al abrir, más mientras la app siga
                    // arrancando.
                    if (b.hops > 1) {
                        b.hops -= 1;
                        b.phase -= hopDuration;
                    } else if (!b.attention && isStarting(key) && Date.now() - b.started < maxBounceMs) {
                        b.phase -= hopDuration;
                    } else {
                        delete bounceState[key];
                        continue;
                    }
                }
                const t = b.phase / hopDuration;
                offsets[key] = -hopHeight * 4 * t * (1 - t);   // parábola
                n += 1;
            }
            bounceY = offsets;
            bounceCount = n;
        }

        updateHoveredIndex();
    }

    // hops: saltos mínimos (1 al abrir una app, 3 cuando pide atención).
    // attention: solo saltan los iconos de esa app que piden atención (con un icono por
    // ventana, no todas sus ventanas).
    function startBounce(key, hops, attention) {
        // Con el Dock escondido no se ve: no se gasta en animarlo (queda el punto naranja).
        if (!animationsEnabled || key === "" || (autoHide && !revealWanted)) {
            return;
        }
        const b = bounceState[key];
        if (b) {
            b.hops = Math.max(b.hops, hops);   // ya está rebotando: sigue el salto en curso
            b.started = Date.now();
            b.attention = b.attention && attention;
            return;
        }
        bounceState[key] = { phase: 0, hops: hops, started: Date.now(), attention: attention };
        bounceCount += 1;
    }

    function clearBounces() {
        for (const key in bounceState) {
            delete bounceState[key];
        }
        bounceY = {};
        bounceCount = 0;
    }

    // Al abrir una app (desde el Dock o desde otro sitio).
    function launchBounce(key) {
        if (cfg.bounceOnLaunch) {
            startBounce(key, 1, false);
        }
    }

    // Cuando una ventana pide atención: tres saltos y luego solo el punto naranja (no se
    // queda rebotando, que gastaría CPU sin parar).
    function attentionBounce(key) {
        if (cfg.bounceOnAttention) {
            startBounce(key, 3, true);
        }
    }

    // ¿Sigue arrancando la app? (alguno de sus iconos es una tarea "de arranque").
    function isStarting(key) {
        for (let i = 0; i < icons.count; ++i) {
            const item = icons.itemAt(i);
            if (item && item.key === key && item.starting) {
                return true;
            }
        }
        return false;
    }

    // Icono por índice: las apps y, después, la papelera.
    function itemAt(index) {
        if (index < 0) {
            return null;
        }
        if (index < taskCount) {
            return icons.itemAt(index);
        }
        return index === taskCount && showTrash ? trashLoader.item : null;
    }

    // ---- Ratón ----
    function slotToIndex(s) {
        return s < 0 ? -1 : (reversed ? count - 1 - s : s);
    }

    function updateHoveredIndex() {
        const s = hovering ? Zoom.indexAt(count, slot, cursorRowX, mouseU, radius, gain) : -1;
        hoveredIndex = slotToIndex(s);
    }

    function updateHover(x, y) {
        if (autoHide && !revealWanted) {
            revealAt(x, y);
            return;
        }
        if (!isNaN(edgeX)) {
            // Al crecer la ventana, Qt repite el último evento con la posición vieja (y = 1,
            // ahora arriba del todo). Se ignora hasta que el ratón se mueva de verdad.
            if (Math.abs(x - edgeX) < 1 && Math.abs(y - edgeY) < 1) {
                return;
            }
            edgeX = NaN;
        }
        cursorRowX = x - baseLeft;
        const left = baseLeft + rowLeft - pad;
        const right = baseLeft + rowRight + pad;
        const top = bandTop + slideOffset - zoomRaise * zoom;
        // Arrastrando no cuenta la altura: el Dock no cambia de tamaño mientras tanto.
        const onBar = x >= left && x <= right && (dropActive || y >= top);
        if (onBar) {
            const u = x - baseLeft;
            if (!hovering || !animationsEnabled) {
                mouseU = u;              // al entrar, sin deslizarse desde la posición anterior
                velocity.mouse = 0;
            }
            mouseTarget = u;
        }
        hovering = onBar;
        updateHoveredIndex();
        if (dragging) {
            dragTo(hoveredIndex);
        }
    }

    // Ocultar automáticamente: el ratón tocó la franja del borde. El cursor está en el borde
    // y la ventana va a crecer sin que llegue otro evento, así que se decide aquí si queda
    // sobre la fila: los iconos se aumentan mientras el Dock aparece, sin mover el ratón.
    property real edgeX: NaN      // posición del ratón al tocar el borde (ver updateHover)
    property real edgeY: NaN

    function revealAt(x, y) {
        // Con espera para aparecer: se cuenta desde que el ratón llega al borde (moverse por
        // el borde no la reinicia).
        if (!revealWanted && cfg.revealDelay > 0) {
            pendingRevealX = x;
            pendingRevealY = y;
            if (!revealTimer.running) {
                revealTimer.restart();
            }
            return;
        }
        revealWanted = true;
        edgeX = x;
        edgeY = y;
        cursorRowX = x - baseLeft;
        const onRow = cursorRowX >= -pad && cursorRowX <= count * slot + pad;
        if (onRow) {
            mouseU = mouseTarget = cursorRowX;
            velocity.mouse = 0;
        }
        hovering = onRow;
        updateHoveredIndex();
    }

    property real pendingRevealX: 0
    property real pendingRevealY: 0
    Timer {
        id: revealTimer
        interval: Math.max(0, dock.cfg.revealDelay)
        onTriggered: {
            if (dock.inside && dock.autoHide && !dock.revealWanted) {
                dock.revealWanted = true;
                dock.revealAt(dock.pendingRevealX, dock.pendingRevealY);
            }
        }
    }

    function leave() {
        revealTimer.stop();
        edgeX = NaN;
        inside = false;
        hovering = false;
        hoveredIndex = -1;
        if (autoHide) {
            hideTimer.restart();
        }
    }

    Timer {
        id: hideTimer
        interval: Math.max(100, dock.cfg.hideDelay)
        onTriggered: {
            if (dock.autoHide && !dock.inside && !dock.menuOpen && dock.bounceCount === 0) {
                dock.revealWanted = false;
            }
        }
    }

    // Al acabar un rebote, si debía ocultarse, se oculta (el temporizador lo esperaba).
    onBouncingChanged: {
        if (!bouncing && autoHide && !inside && !menuOpen) {
            hideTimer.restart();
        }
    }

    // Al dejar de ocultarse, aparece en seguida; al empezar (o cuando una ventana lo tapa),
    // se oculta tras la espera, si el ratón no está encima.
    onAutoHideChanged: {
        if (!autoHide) {
            hideTimer.stop();
            revealWanted = true;
        } else if (!inside && !menuOpen) {
            hideTimer.restart();
        }
    }
    Component.onCompleted: {
        revealWanted = !autoHide;
        reveal = revealWanted ? 1 : 0;
        surfaceScreen = targetScreen ? targetScreen.name : "";
        visible = true;
        scheduleCoverCheck();
    }

    // ---- Apartarse de las ventanas ----
    // Con «ocultar si una ventana lo tapa», covered dice si alguna ventana visible de este
    // escritorio y actividad pisa el sitio del Dock en reposo. Se recalcula (como mucho cada
    // 60 ms) solo cuando cambia algo de las ventanas; en ese modo no corre nada más.
    // El cristal líquido también lo usa: con una ventana detrás, se esmerila.
    readonly property bool dodging: cfg.autoHide && cfg.dodgeWindows
    readonly property bool liquidGlass: cfg.backgroundStyle === 3
    readonly property bool watchingCovers: dodging || liquidGlass
    property bool covered: false

    TaskManager.VirtualDesktopInfo {
        id: desktopInfo
        onCurrentDesktopChanged: dock.scheduleCoverCheck()
    }

    TaskManager.ActivityInfo {
        id: activityInfo
        onCurrentActivityChanged: dock.scheduleCoverCheck()
    }

    Timer {
        id: coverTimer
        interval: 60
        onTriggered: dock.updateCovered()
    }

    function scheduleCoverCheck() {
        if (watchingCovers) {
            if (!coverTimer.running) {
                coverTimer.start();     // como mucho una comprobación cada 60 ms
            }
        } else {
            covered = false;
        }
    }

    Connections {
        target: dock.tasksModel
        enabled: dock.watchingCovers
        function onDataChanged() { dock.scheduleCoverCheck(); }
        function onRowsInserted() { dock.scheduleCoverCheck(); }
        function onRowsRemoved() { dock.scheduleCoverCheck(); }
        function onModelReset() { dock.scheduleCoverCheck(); }
        function onLayoutChanged() { dock.scheduleCoverCheck(); }
    }

    onWatchingCoversChanged: scheduleCoverCheck()
    onRestLengthChanged: scheduleCoverCheck()
    onPositionChanged: scheduleCoverCheck()
    onMarginChanged: scheduleCoverCheck()
    onFreeAreaChanged: scheduleCoverCheck()
    onBandChanged: scheduleCoverCheck()
    Connections {
        target: dock.targetScreen
        enabled: dock.watchingCovers
        ignoreUnknownSignals: true
        function onWidthChanged() { dock.scheduleCoverCheck(); }
        function onHeightChanged() { dock.scheduleCoverCheck(); }
        function onVirtualXChanged() { dock.scheduleCoverCheck(); }
        function onVirtualYChanged() { dock.scheduleCoverCheck(); }
    }
    // Si cambia su pantalla (la barra pasa a otro monitor), la superficie se vuelve a crear
    // allí: una superficie de capa no se puede mover de pantalla. Solo si de verdad es otra
    // pantalla: conectar un monitor también avisa aunque siga siendo la misma.
    property string surfaceScreen: ""
    onTargetScreenChanged: {
        scheduleCoverCheck();
        const name = targetScreen ? targetScreen.name : "";
        if (visible && name !== surfaceScreen) {
            visible = false;
            visible = true;
        }
        surfaceScreen = name;
    }

    // Sitio del Dock en reposo, en coordenadas globales.
    function restRect() {
        const s = targetScreen;
        if (!s) {
            return null;
        }
        const thick = margin + band;
        const x0 = s.virtualX + areaX;
        const y0 = s.virtualY + areaY;
        if (position === "left") {
            return { x: x0, y: y0 + (areaH - restLength) / 2, w: thick, h: restLength };
        }
        if (position === "right") {
            return { x: x0 + areaW - thick, y: y0 + (areaH - restLength) / 2, w: thick, h: restLength };
        }
        return { x: x0 + (areaW - restLength) / 2, y: y0 + areaH - thick, w: restLength, h: thick };
    }

    function windowCovers(idx, r) {
        const roles = TaskManager.AbstractTasksModel;
        if (tasksModel.data(idx, roles.IsWindow) !== true || tasksModel.data(idx, roles.IsMinimized) === true) {
            return false;
        }
        if (tasksModel.data(idx, roles.IsOnAllVirtualDesktops) !== true) {
            const desktops = tasksModel.data(idx, roles.VirtualDesktops);
            if (desktops && desktops.length > 0 && desktops.indexOf(desktopInfo.currentDesktop) < 0) {
                return false;
            }
        }
        const activities = tasksModel.data(idx, roles.Activities);
        if (activities && activities.length > 0 && activities.indexOf(activityInfo.currentActivity) < 0) {
            return false;
        }
        const g = tasksModel.data(idx, roles.Geometry);
        if (!g || !(g.width > 0) || !(g.height > 0)) {
            return false;
        }
        return g.x < r.x + r.w && g.x + g.width > r.x && g.y < r.y + r.h && g.y + g.height > r.y;
    }

    function updateCovered() {
        const r = watchingCovers ? restRect() : null;
        if (!r) {
            covered = false;
            return;
        }
        const rows = tasksModel.rowCount();
        for (let i = 0; i < rows; ++i) {
            const idx = tasksModel.makeModelIndex(i);
            const children = tasksModel.rowCount(idx);
            if (children > 0) {
                for (let j = 0; j < children; ++j) {
                    if (windowCovers(tasksModel.makeModelIndex(i, j), r)) {
                        covered = true;
                        return;
                    }
                }
            } else if (windowCovers(idx, r)) {
                covered = true;
                return;
            }
        }
        covered = false;
    }

    // ---- Reordenar arrastrando ----
    function dragTo(index) {
        const to = Math.min(index, taskCount - 1);   // la papelera no se mueve
        if (index < 0 || to === dragIndex) {
            return;
        }
        if (tasksModel.move(dragIndex, to)) {
            dragIndex = to;
        }
    }

    // Si se abre o se cierra otra app mientras se arrastra, los índices cambian: se termina
    // el arrastre (con lo ya movido) para no mover la app equivocada.
    Connections {
        target: dock.tasksModel
        enabled: dock.dragging
        function onRowsInserted() { dock.endDrag(); }
        function onRowsRemoved() { dock.endDrag(); }
        function onModelReset() { dock.endDrag(); }
    }

    function endDrag() {
        if (dragging) {
            tasksModel.syncLaunchers();  // guarda el orden de las apps fijadas
            schedulePublish();
            suppressClick = true;        // soltar no es un clic
        }
        dragging = false;
        pressIndex = -1;
        dragIndex = -1;
    }

    // ---- Lámpara mágica ----
    // KWin necesita saber dónde está el icono de cada ventana. Plasma 6.8 calcula el
    // rectángulo con la posición del elemento en su padre, así que se usa un elemento sin
    // girar (hijo directo de la ventana) con el rectángulo ya calculado en la ventana.
    // Solo al terminar una animación, cambiar de tamaño o aparecer una ventana. Con un Dock
    // en cada pantalla, cada uno publica las ventanas de su pantalla.
    Item {
        id: geometryProxy
        visible: false
    }

    function onMyScreen(item) {
        if (cfg.screenMode !== 1) {
            return true;                 // un solo Dock: todas las ventanas minimizan hacia él
        }
        const g = item.screenGeometry;
        if (!g || g.width <= 0 || !targetScreen) {
            return primary;
        }
        const cx = g.x + g.width / 2;
        const cy = g.y + g.height / 2;
        return cx >= targetScreen.virtualX && cx < targetScreen.virtualX + targetScreen.width
            && cy >= targetScreen.virtualY && cy < targetScreen.virtualY + targetScreen.height;
    }

    function publishFor(item) {
        if (!item || !item.isWindow || !onMyScreen(item)) {
            return;
        }
        const r = item.mapToItem(null, 0, 0, item.width, item.height);
        geometryProxy.x = r.x;
        geometryProxy.y = r.y;
        geometryProxy.width = r.width;
        geometryProxy.height = r.height;
        tasksModel.requestPublishDelegateGeometry(tasksModel.makeModelIndex(item.index), Qt.rect(r.x, r.y, r.width, r.height), geometryProxy);
    }

    function publishGeometry() {
        for (let i = 0; i < icons.count; ++i) {
            publishFor(icons.itemAt(i));
        }
    }

    // Un temporizador a 0 ms agrupa varias peticiones en una y espera a que las posiciones
    // estén al día. (No Qt.callLater: si el Dock se cierra antes, la llamada quedaría
    // colgando de un objeto ya destruido.)
    Timer {
        id: publishTimer
        interval: 0
        onTriggered: dock.publishGeometry()
    }

    function schedulePublish() {
        publishTimer.restart();
    }

    onWidthChanged: schedulePublish()
    onHeightChanged: schedulePublish()
    onCountChanged: {
        schedulePublish();
        updateHoveredIndex();            // con el cursor quieto no llega otro evento
    }

    // ---- Apps fijadas ----
    function moveTask(index, delta) {
        const to = index + delta;
        if (to < 0 || to >= taskCount) {
            return;
        }
        tasksModel.move(index, to);
        tasksModel.syncLaunchers();
    }

    // ---- Archivos soltados sobre el Dock ----
    function isDesktopFile(url) {
        return String(url).endsWith(".desktop");
    }

    // Direcciones de lo que se suelta. Se leen de text/uri-list: con el portal de
    // transferencia de archivos (Dolphin en Plasma 6.8), drop.urls trae la clave del portal
    // en vez de la ruta.
    function droppedUrls(drop) {
        const list = String(drop.getDataAsString("text/uri-list") || "").split(/\r?\n/)
            .map(line => line.trim())
            .filter(line => line !== "" && !line.startsWith("#"));
        return list.length > 0 ? list : Array.from(drop.urls, url => String(url));
    }

    function dropUrls(urls) {
        const item = itemAt(hoveredIndex);
        const apps = [];
        const files = [];
        const onTrash = item !== null && item.isTrash;
        for (let i = 0; i < urls.length; ++i) {
            // Sobre la papelera, un .desktop también es un archivo que se tira.
            (isDesktopFile(urls[i]) && !onTrash ? apps : files).push(urls[i]);
        }
        // Una app (desde el menú o Dolphin) se fija en el Dock.
        for (const url of apps) {
            tasksModel.requestAddLauncher(url);
        }
        if (files.length === 0 || !item) {
            return;
        }
        if (item.isTrash) {
            item.moveToTrash(files);     // a la papelera
        } else {
            tasksModel.requestOpenUrls(tasksModel.makeModelIndex(item.index), files);  // abrir con esa app
            launchBounce(item.key);
        }
    }

    // ---- Lo que hay detrás, para el cristal líquido ----
    // Una tira desenfocada del fondo de escritorio, solo con ese estilo.
    readonly property var glassBackdrop: backdropLoader.item
    Loader {
        id: backdropLoader
        // La ventana con otro nombre: dentro de GlassBackdrop, `dock` es su propiedad.
        readonly property var window: dock
        active: dock.liquidGlass && dock.targetScreen !== null
        sourceComponent: GlassBackdrop {
            dock: backdropLoader.window
            plasmaScreen: backdropLoader.window.plasmaScreen
            darkTheme: Kirigami.ColorUtils.brightnessForColor(Kirigami.Theme.backgroundColor) === Kirigami.ColorUtils.Dark
        }
    }

    // ---- Escena ----
    // Se dibuja como si el Dock estuviera abajo y se gira para los laterales.
    Item {
        id: stage
        // La ventana con otro nombre: dentro de un componente con una propiedad `dock`,
        // `dock` es esa propiedad.
        readonly property var window: dock
        width: dock.mainLength
        height: dock.crossLength
        x: Math.round((dock.width - width) / 2)
        y: Math.round((dock.height - height) / 2)
        rotation: dock.contentRotation

        Item {
            id: slide
            Kirigami.Theme.inherit: !dock.customBar
            Kirigami.Theme.textColor: dock.darkBar ? "#fcfcfc" : "#232629"
            Kirigami.Theme.backgroundColor: dock.cfg.backgroundColor
            width: parent.width
            height: parent.height
            y: dock.slideOffset
            visible: dock.shown

            // Fondo de la barra, del ancho de la fila aumentada (estilos en DockBackground.qml).
            DockBackground {
                dock: stage.window
                x: dock.baseLeft + dock.rowLeft - dock.pad
                y: dock.bandTop
                width: dock.rowRight - dock.rowLeft + 2 * dock.pad
                height: dock.band
            }

            Repeater {
                id: icons
                // Referencia a la ventana con otro nombre: dentro del delegado, `dock` es su propiedad.
                readonly property var window: dock
                model: dock.tasksModel
                delegate: DockIcon {
                    dock: icons.window
                }
            }

            Loader {
                id: trashLoader
                readonly property var window: dock
                active: dock.showTrash
                sourceComponent: TrashIcon {
                    dock: trashLoader.window
                }
            }

            // Nombre de la app: un solo globo, que sigue al icono bajo el cursor y aparece y
            // desaparece con un fundido (OpacityAnimator: en el hilo de dibujo).
            Item {
                id: label
                readonly property var target: dock.itemAt(dock.hoveredIndex)
                property var shownItem: null
                onTargetChanged: {
                    if (target) {
                        shownItem = target;
                    }
                }
                readonly property bool wanted: dock.showLabels && target !== null && dock.zoom > 0.5 && !dock.menuOpen && !dock.dragging

                // Medidas en el escenario: girado, el globo ocupa su alto a lo largo de la barra.
                width: dock.vertical ? bubble.height : bubble.width
                height: dock.vertical ? bubble.width : bubble.height
                x: shownItem ? Math.round(Math.max(0, Math.min(stage.width - width, shownItem.x + shownItem.width / 2 - width / 2))) : 0
                y: shownItem ? Math.round(shownItem.iconTop() - height - 8) : 0
                opacity: wanted ? 1 : 0       // con 0, Qt Quick no lo dibuja
                Behavior on opacity {
                    OpacityAnimator {
                        duration: dock.animationsEnabled ? Math.round(110 * dock.speed) : 0
                    }
                }

                Rectangle {
                    id: bubble
                    anchors.centerIn: parent
                    rotation: -dock.contentRotation
                    // Medidas pares: el texto queda en píxeles enteros también girado.
                    width: 2 * Math.ceil((name.width + 20) / 2)
                    height: 2 * Math.ceil((name.implicitHeight + 8) / 2)
                    radius: height / 2
                    // Con cristal líquido, el globo también es de cristal (algo más opaco para
                    // que el texto se lea sobre cualquier fondo).
                    readonly property bool glass: dock.cfg.backgroundStyle === 3
                    readonly property bool darkGlass: glass && !dock.cfg.useCustomColor
                        && Kirigami.ColorUtils.brightnessForColor(Kirigami.Theme.backgroundColor) === Kirigami.ColorUtils.Dark
                    color: glass ? (darkGlass ? Qt.rgba(0.11, 0.11, 0.12, 0.78) : Qt.rgba(1, 1, 1, 0.80))
                                 : Qt.rgba(Kirigami.Theme.backgroundColor.r, Kirigami.Theme.backgroundColor.g, Kirigami.Theme.backgroundColor.b, 0.94)
                    border.width: 1
                    border.color: glass ? Qt.rgba(1, 1, 1, darkGlass ? 0.22 : 0.7)
                                        : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.14)

                    Text {
                        id: name
                        anchors.centerIn: parent
                        text: label.shownItem ? label.shownItem.appName : ""
                        color: bubble.glass ? (bubble.darkGlass ? "#f5f5f7" : "#1d1d1f") : Kirigami.Theme.textColor
                        font: Kirigami.Theme.defaultFont
                        elide: Text.ElideRight
                        width: Math.min(implicitWidth, 240)
                    }
                }
            }
        }

        // Soltar sobre el Dock: una app se fija, archivos sobre una app se abren con ella y
        // sobre la papelera van a la papelera. Mientras se arrastra, el Dock se aumenta.
        DropArea {
            anchors.fill: parent
            // Solo archivos y apps: un arrastre de texto o de una pestaña no entra (si no,
            // Qt no lo cuenta como destino, nunca llega onExited y el Dock se quedaría
            // «arrastrando» para siempre).
            keys: ["text/uri-list"]
            onEntered: drag => {
                if (!drag.hasUrls) {
                    drag.accepted = false;
                    return;
                }
                dock.inside = true;
                hideTimer.stop();
                drag.accepted = drag.hasUrls;
                dock.revealWanted = true;
                dock.dropExpanded = dock.expanded;   // se congela el tamaño actual
                dock.dropCross = dock.crossLength;
                dock.dropMain = dock.mainLength;
                dock.dropActive = true;
                dock.updateHover(drag.x, drag.y);
            }
            onPositionChanged: drag => dock.updateHover(drag.x, drag.y)
            onExited: {
                dock.dropActive = false;
                dock.leave();
            }
            onDropped: drop => {
                dock.updateHover(drop.x, drop.y);
                dock.dropUrls(dock.droppedUrls(drop));
                drop.accept(Qt.CopyAction);
                dock.dropActive = false;
                dock.leave();                // tras soltar no siempre llega onExited
            }
        }

        MouseArea {
            id: mouseArea
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
            onEntered: {
                dock.inside = true;
                hideTimer.stop();
                if (dock.autoHide && !dock.revealWanted) {
                    dock.revealAt(mouseX, mouseY);   // el ratón llegó al borde: aparece
                }
            }
            onPressed: mouse => {
                dock.suppressClick = false;
                const item = dock.itemAt(dock.hoveredIndex);
                dock.pressIndex = mouse.button === Qt.LeftButton && item && !item.isTrash ? dock.hoveredIndex : -1;
                dock.pressX = mouse.x;
            }
            onPositionChanged: mouse => {
                // Con un botón pulsado, Wayland sigue mandando movimientos fuera de la
                // ventana: no cuentan como estar dentro.
                if (!containsMouse) {
                    return;
                }
                dock.inside = true;
                if (dock.pressIndex >= 0 && !dock.dragging && Math.abs(mouse.x - dock.pressX) > Qt.styleHints.startDragDistance) {
                    dock.dragging = true;
                    dock.dragIndex = dock.pressIndex;
                }
                dock.updateHover(mouse.x, mouse.y);
            }
            onReleased: {
                dock.endDrag();
                if (!containsMouse) {
                    dock.leave();                // soltado fuera: no llega otro onExited
                }
            }
            onCanceled: dock.endDrag()
            onExited: dock.leave()
            // Rueda sobre un icono: pasar por las ventanas de esa app (un paso por muesca;
            // con panel táctil se acumula el desplazamiento).
            property real wheelAccumulated: 0
            property int wheelIndex: -1
            onWheel: wheel => {
                const item = dock.itemAt(dock.hoveredIndex);
                if (!dock.cfg.wheelCyclesWindows || !item || item.isTrash || !item.isWindow) {
                    wheelAccumulated = 0;
                    wheel.accepted = false;
                    return;
                }
                if (wheelIndex !== dock.hoveredIndex) {
                    wheelIndex = dock.hoveredIndex;   // otro icono: se empieza de cero
                    wheelAccumulated = 0;
                }
                wheelAccumulated += wheel.angleDelta.y !== 0 ? wheel.angleDelta.y : wheel.angleDelta.x;
                // Un paso por evento como mucho: el modelo aún no sabe cuál es la ventana
                // activa tras el paso anterior.
                if (Math.abs(wheelAccumulated) >= 120) {
                    const direction = wheelAccumulated > 0 ? -1 : 1;
                    wheelAccumulated = 0;
                    item.cycleWindows(direction);
                }
            }
            onClicked: mouse => {
                if (dock.suppressClick) {
                    dock.suppressClick = false;
                    return;
                }
                const item = dock.itemAt(dock.hoveredIndex);
                if (mouse.button === Qt.RightButton) {
                    if (dock.hovering) {
                        dock.openMenu(item, mouse.x, mouse.y);
                    }
                    return;
                }
                if (item) {
                    item.activate(mouse.button);
                }
            }
        }
    }

    // ---- Menú contextual (botón derecho) ----
    property var menuItem: null      // icono del menú; null = fondo del Dock
    property var menuWindows: []     // ventanas de la app del menú (como en macOS)

    // Lista de ventanas de una app, con índices persistentes del modelo: siguen apuntando a
    // la misma ventana aunque se abran o cierren otras con el menú abierto.
    function windowsOf(item) {
        const list = [];
        if (!item || item.isTrash || !item.isWindow) {
            return list;
        }
        const parent = tasksModel.makeModelIndex(item.index);
        const children = item.isGroup ? tasksModel.rowCount(parent) : 0;
        const rows = children > 0 ? children : 1;
        for (let i = 0; i < rows; ++i) {
            const idx = children > 0 ? tasksModel.makeModelIndex(item.index, i) : parent;
            let title = String(tasksModel.data(idx, Qt.DisplayRole) ?? "");
            if (title.length > 60) {
                title = title.slice(0, 59) + "…";
            }
            list.push({
                index: children > 0 ? tasksModel.makePersistentModelIndex(item.index, i) : tasksModel.makePersistentModelIndex(item.index),
                title: title || item.appName,
                active: tasksModel.data(idx, TaskManager.AbstractTasksModel.IsActive) === true,
                minimized: tasksModel.data(idx, TaskManager.AbstractTasksModel.IsMinimized) === true
            });
        }
        return list;
    }

    function activateWindow(entry) {
        if (entry && entry.index && entry.index.valid) {
            tasksModel.requestActivate(entry.index);
        }
    }

    function openMenu(item, x, y) {
        menuItem = item;
        menuWindows = windowsOf(item);
        contextMenu.visualParent = mouseArea;
        contextMenu.open(x, y);
    }

    Instantiator {
        model: dock.menuWindows
        delegate: PlasmaExtras.MenuItem {
            required property var modelData
            text: modelData.title
            icon: modelData.minimized ? "window-minimize-symbolic" : (modelData.active ? "checkmark" : "")
            onClicked: dock.activateWindow(modelData)
        }
        onObjectAdded: (index, object) => contextMenu.addMenuItem(object, windowsEnd)
        onObjectRemoved: (index, object) => contextMenu.removeMenuItem(object)
    }

    PlasmaExtras.Menu {
        id: contextMenu
        onStatusChanged: {
            dock.menuOpen = status === PlasmaExtras.Menu.Open || status === PlasmaExtras.Menu.Opening;
            // La lista de ventanas no se vacía al cerrar: el menú se cierra antes de avisar
            // del clic, y la opción elegida aún tiene que existir. Se rehace al abrirlo.
            if (!dock.menuOpen && dock.autoHide && !dock.inside) {
                hideTimer.restart();
            }
        }

        PlasmaExtras.MenuItem {
            section: true
            visible: dock.menuItem !== null
            text: dock.menuItem ? dock.menuItem.appName : ""
        }
        // Aquí se insertan las ventanas de la app (Instantiator de arriba).
        PlasmaExtras.MenuItem {
            id: windowsEnd
            separator: true
            visible: dock.menuWindows.length > 0
        }
        PlasmaExtras.MenuItem {
            visible: dock.menuItem !== null && !dock.menuItem.isTrash
            text: dock.menuItem && dock.menuItem.isWindow ? i18n("Abrir una ventana nueva") : i18n("Abrir")
            icon: "window-new"
            onClicked: if (dock.menuItem) dock.menuItem.newInstance()
        }
        PlasmaExtras.MenuItem {
            visible: dock.menuItem !== null && dock.menuItem.isTrash
            text: i18n("Abrir la papelera")
            icon: "user-trash"
            onClicked: if (dock.menuItem) dock.menuItem.activate(Qt.LeftButton)
        }
        PlasmaExtras.MenuItem {
            visible: dock.menuItem !== null && !dock.menuItem.isTrash && dock.menuItem.launcherUrl !== ""
            text: dock.menuItem && dock.menuItem.pinned ? i18n("Quitar del Dock") : i18n("Mantener en el Dock")
            icon: dock.menuItem && dock.menuItem.pinned ? "window-unpin" : "window-pin"
            onClicked: if (dock.menuItem) dock.menuItem.togglePinned()
        }
        PlasmaExtras.MenuItem {
            visible: dock.menuItem !== null && !dock.menuItem.isTrash
            enabled: dock.menuItem !== null && dock.menuItem.index > 0
            text: dock.vertical ? i18n("Mover arriba") : i18n("Mover a la izquierda")
            icon: dock.vertical ? "go-up" : "go-previous"
            onClicked: if (dock.menuItem) dock.moveTask(dock.menuItem.index, -1)
        }
        PlasmaExtras.MenuItem {
            visible: dock.menuItem !== null && !dock.menuItem.isTrash
            enabled: dock.menuItem !== null && dock.menuItem.index < dock.taskCount - 1
            text: dock.vertical ? i18n("Mover abajo") : i18n("Mover a la derecha")
            icon: dock.vertical ? "go-down" : "go-next"
            onClicked: if (dock.menuItem) dock.moveTask(dock.menuItem.index, 1)
        }
        PlasmaExtras.MenuItem {
            separator: true
            visible: dock.menuItem !== null && dock.menuItem.isWindow
        }
        PlasmaExtras.MenuItem {
            visible: dock.menuItem !== null && dock.menuItem.isWindow
            text: dock.menuItem && dock.menuItem.windowCount > 1 ? i18n("Cerrar todas las ventanas") : i18n("Cerrar")
            icon: "window-close"
            onClicked: if (dock.menuItem) dock.menuItem.close()
        }
        PlasmaExtras.MenuItem {
            separator: true
            visible: dock.menuItem !== null
        }
        PlasmaExtras.MenuItem {
            text: i18n("Configurar el Dock…")
            icon: "configure"
            onClicked: dock.configureRequested()
        }
    }
}
