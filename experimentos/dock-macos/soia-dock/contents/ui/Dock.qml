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
// - Sin desenfoque, sombras ni capas (layer.enabled).
// - Para los bordes izquierdo y derecho se gira la misma escena 90° (los iconos y el texto
//   se giran al revés): un solo código para las tres posiciones.
// - La ventana solo es grande mientras hace falta (aumento, rebote, menú); en reposo mide lo
//   que la barra. Limitación: a los lados de la barra queda una franja transparente que no
//   deja pasar clics (una ventana QML no tiene máscara de entrada).
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.layershell 1.0 as LayerShell
import org.kde.plasma.extras as PlasmaExtras
import "zoom.js" as Zoom

Window {
    id: dock

    required property var tasksModel
    required property var cfg              // Plasmoid.configuration (contents/config/main.xml)

    signal configureRequested()

    // ---- Opciones ----
    readonly property string position: cfg.position === "left" || cfg.position === "right" ? cfg.position : "bottom"
    readonly property bool vertical: position !== "bottom"
    // En el borde derecho la escena gira al revés; se invierte el orden para que la primera
    // app quede arriba, como en el izquierdo.
    readonly property bool reversed: position === "right"
    readonly property int contentRotation: position === "left" ? 90 : (position === "right" ? -90 : 0)
    readonly property int iconSize: Math.max(16, cfg.iconSize)
    readonly property real maxZoom: Math.max(1, cfg.maxZoom)
    readonly property int spacing: 2 * Math.round(Math.max(0, cfg.iconSpacing) / 2)  // par: iconos en píxeles enteros
    readonly property int margin: Math.max(0, cfg.floatingMargin)
    readonly property bool autoHide: cfg.autoHide
    readonly property bool showLabels: cfg.showLabels
    readonly property real speed: Math.max(0.25, cfg.animationSpeed)
    // Si el usuario desactiva las animaciones de Plasma, longDuration vale 0.
    readonly property bool animationsEnabled: Kirigami.Units.longDuration > 0

    // ---- Medidas, en el sistema del escenario (Dock abajo; se gira para los laterales) ----
    readonly property int slot: iconSize + spacing
    readonly property int pad: Math.round(iconSize * 0.18)
    readonly property int band: iconSize + 2 * pad                     // grosor de la barra
    readonly property real radius: slot * Math.max(1, cfg.zoomSpread)  // alcance del aumento
    readonly property int count: icons.count
    readonly property int hopHeight: Math.round(iconSize * cfg.bounceHeight / 100)
    readonly property int raise: Math.max(Math.ceil(iconSize * (maxZoom - 1)), cfg.bounceOnLaunch ? hopHeight : 0)
    readonly property int labelSpace: showLabels ? (vertical ? 280 : 40) : 0
    readonly property int growth: Math.ceil(radius * (maxZoom - 1))
    readonly property int restLength: count * slot + 2 * pad + 8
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
    readonly property real zoomTarget: (hovering || menuOpen) && revealWanted ? 1 : 0

    property bool revealWanted: true // ocultar automáticamente: ¿debe verse?
    property real reveal: 1          // 0 = escondido fuera de la pantalla, 1 = visible

    property string bounceKey: ""    // app que rebota (ver DockIcon.key)
    property real bounceY: 0
    property real bouncePhase: 0     // ms dentro del salto actual
    property real bounceStarted: 0
    readonly property int hopDuration: Math.round(400 * speed)
    readonly property int maxBounceMs: 8000

    // ---- Geometría ----
    readonly property bool shown: !autoHide || revealWanted || reveal > 0.001
    readonly property bool expanded: zoom > 0.001 || zoomTarget > 0 || bounceKey !== "" || menuOpen
    readonly property int crossLength: shown ? margin + band + (expanded ? raise + labelSpace : 0) : hiddenStrip
    // El nombre de las apps de los extremos se desplaza hacia dentro en vez de agrandar la
    // ventana: cuanto menor es la ventana, menos píxeles dibujan Plasma y KWin.
    readonly property int mainLength: expanded ? restLength + growth : restLength

    readonly property real gain: (maxZoom - 1) * zoom
    readonly property real baseLeft: Math.round((mainLength - count * slot) / 2)
    readonly property real rowLeft: Zoom.magnify(0, mouseU, radius, gain)
    readonly property real rowRight: Zoom.magnify(count * slot, mouseU, radius, gain)
    readonly property int bandTop: crossLength - margin - band
    // Desplazamiento hacia el borde mientras aparece o se esconde.
    readonly property real slideOffset: (1 - reveal) * (margin + band + 4)

    color: "transparent"
    visible: true
    transientParent: null
    width: vertical ? crossLength : mainLength
    height: vertical ? mainLength : crossLength

    LayerShell.Window.scope: "soia-dock"
    LayerShell.Window.layer: LayerShell.Window.LayerTop
    LayerShell.Window.anchors: position === "left" ? LayerShell.Window.AnchorLeft
                             : position === "right" ? LayerShell.Window.AnchorRight
                             : LayerShell.Window.AnchorBottom
    // Ocultándose solo no reserva espacio: las ventanas pueden llegar al borde.
    LayerShell.Window.exclusionZone: autoHide ? 0 : margin + band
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
    readonly property bool animating: cursorMoving || zoomMoving || revealMoving || bounceKey !== ""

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
            bounceKey = "";
            bounceY = 0;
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

        if (bounceKey !== "") {
            bouncePhase += dt * 1000;
            if (bouncePhase >= hopDuration) {
                // Como macOS: un salto como mínimo y más mientras la app siga arrancando.
                if (isStarting(bounceKey) && Date.now() - bounceStarted < maxBounceMs) {
                    bouncePhase -= hopDuration;
                } else {
                    bounceKey = "";
                    bouncePhase = 0;
                }
            }
            const t = bouncePhase / hopDuration;
            bounceY = bounceKey === "" ? 0 : -hopHeight * 4 * t * (1 - t);   // parábola
        }

        updateHoveredIndex();
    }

    function startBounce(key) {
        if (!cfg.bounceOnLaunch || !animationsEnabled || key === "") {
            return;
        }
        bounceStarted = Date.now();
        if (bounceKey === key) {
            return;                      // ya está rebotando: sigue el salto en curso
        }
        bounceKey = key;
        bouncePhase = 0;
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

    // ---- Ratón ----
    function slotToIndex(s) {
        return s < 0 ? -1 : (reversed ? count - 1 - s : s);
    }

    function updateHoveredIndex() {
        const s = hovering ? Zoom.indexAt(count, slot, cursorRowX, mouseU, radius, gain) : -1;
        hoveredIndex = slotToIndex(s);
    }

    function updateHover(x, y) {
        cursorRowX = x - baseLeft;
        if (autoHide && !revealWanted) {
            revealWanted = true;         // el ratón tocó la franja del borde: aparece
            return;
        }
        const left = baseLeft + rowLeft - pad;
        const right = baseLeft + rowRight + pad;
        const top = bandTop + slideOffset - raise * zoom;
        const onBar = x >= left && x <= right && y >= top;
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
    }

    function leave() {
        inside = false;
        hovering = false;
        hoveredIndex = -1;
        if (autoHide) {
            hideTimer.restart();
        }
    }

    Timer {
        id: hideTimer
        interval: 600
        onTriggered: {
            if (dock.autoHide && !dock.inside && !dock.menuOpen && dock.bounceKey === "") {
                dock.revealWanted = false;
            }
        }
    }

    onAutoHideChanged: {
        revealWanted = !autoHide || inside;
    }
    Component.onCompleted: {
        revealWanted = !autoHide;
        reveal = revealWanted ? 1 : 0;
    }

    // ---- Lámpara mágica ----
    // KWin necesita saber dónde está el icono de cada ventana. Plasma 6.8 calcula el
    // rectángulo con la posición del elemento en su padre, así que se usa un elemento sin
    // girar (hijo directo de la ventana) con el rectángulo ya calculado en la ventana.
    // Solo al terminar una animación, cambiar de tamaño o aparecer una ventana.
    Item {
        id: geometryProxy
        visible: false
    }

    function publishFor(item) {
        if (!item || !item.isWindow) {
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

    // Qt.callLater agrupa varias peticiones en una y espera a que las posiciones estén al día.
    function schedulePublish() {
        Qt.callLater(publishGeometry);
    }

    onWidthChanged: schedulePublish()
    onHeightChanged: schedulePublish()
    onCountChanged: schedulePublish()

    // ---- Apps fijadas ----
    function moveTask(index, delta) {
        const to = index + delta;
        if (to < 0 || to >= count) {
            return;
        }
        tasksModel.move(index, to);
        tasksModel.syncLaunchers();
    }

    // ---- Escena ----
    // Se dibuja como si el Dock estuviera abajo y se gira para los laterales.
    Item {
        id: stage
        width: dock.mainLength
        height: dock.crossLength
        x: (dock.width - width) / 2
        y: (dock.height - height) / 2
        rotation: dock.contentRotation

        Item {
            id: slide
            width: parent.width
            height: parent.height
            y: dock.slideOffset
            visible: dock.shown

            // Fondo de la barra, del ancho de la fila aumentada.
            Rectangle {
                readonly property color base: dock.cfg.useCustomColor ? dock.cfg.backgroundColor : Kirigami.Theme.backgroundColor
                visible: dock.cfg.backgroundStyle !== 2
                x: dock.baseLeft + dock.rowLeft - dock.pad
                y: dock.bandTop
                width: dock.rowRight - dock.rowLeft + 2 * dock.pad
                height: dock.band
                radius: Math.min(height / 2, Math.round(dock.iconSize * dock.cfg.cornerRadius / 100))
                color: Qt.rgba(base.r, base.g, base.b, dock.cfg.backgroundStyle === 1 ? 1 : dock.cfg.backgroundOpacity / 100)
                border.width: dock.cfg.showBorder ? 1 : 0
                border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.14)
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

            // Nombre de la app: un solo globo, que sigue al icono bajo el cursor y aparece y
            // desaparece con un fundido (OpacityAnimator: en el hilo de dibujo).
            Item {
                id: label
                readonly property var target: dock.hoveredIndex >= 0 ? icons.itemAt(dock.hoveredIndex) : null
                property var shownItem: null
                onTargetChanged: {
                    if (target) {
                        shownItem = target;
                    }
                }
                readonly property bool wanted: dock.showLabels && target !== null && dock.zoom > 0.5 && !dock.menuOpen

                // Medidas en el escenario: girado, el globo ocupa su alto a lo largo de la barra.
                width: dock.vertical ? bubble.height : bubble.width
                height: dock.vertical ? bubble.width : bubble.height
                x: shownItem ? Math.round(Math.max(0, Math.min(stage.width - width, shownItem.x + shownItem.width / 2 - width / 2))) : 0
                y: shownItem ? Math.round(shownItem.iconTop - height - 8) : 0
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
                    color: Qt.rgba(Kirigami.Theme.backgroundColor.r, Kirigami.Theme.backgroundColor.g, Kirigami.Theme.backgroundColor.b, 0.94)
                    border.width: 1
                    border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.14)

                    Text {
                        id: name
                        anchors.centerIn: parent
                        text: label.shownItem ? label.shownItem.appName : ""
                        color: Kirigami.Theme.textColor
                        font: Kirigami.Theme.defaultFont
                        elide: Text.ElideRight
                        width: Math.min(implicitWidth, 240)
                    }
                }
            }
        }

        // Arrastrar una app (p. ej. desde el menú) la fija en el Dock.
        DropArea {
            anchors.fill: parent
            onEntered: drag => {
                if (dock.autoHide) {
                    dock.revealWanted = true;
                }
                drag.accepted = drag.hasUrls;
            }
            onDropped: drop => {
                for (let i = 0; i < drop.urls.length; ++i) {
                    dock.tasksModel.requestAddLauncher(drop.urls[i]);
                }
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
                if (dock.autoHide) {
                    dock.revealWanted = true;   // el ratón llegó al borde: aparece
                }
            }
            onPositionChanged: mouse => {
                dock.inside = true;
                dock.updateHover(mouse.x, mouse.y);
            }
            onExited: dock.leave()
            onClicked: mouse => {
                const item = icons.itemAt(dock.hoveredIndex);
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

    function openMenu(item, x, y) {
        menuItem = item;
        contextMenu.visualParent = mouseArea;
        contextMenu.open(x, y);
    }

    PlasmaExtras.Menu {
        id: contextMenu
        onStatusChanged: {
            dock.menuOpen = status === PlasmaExtras.Menu.Open || status === PlasmaExtras.Menu.Opening;
            if (!dock.menuOpen && dock.autoHide && !dock.inside) {
                hideTimer.restart();
            }
        }

        PlasmaExtras.MenuItem {
            section: true
            visible: dock.menuItem !== null
            text: dock.menuItem ? dock.menuItem.appName : ""
        }
        PlasmaExtras.MenuItem {
            visible: dock.menuItem !== null
            text: dock.menuItem && dock.menuItem.isWindow ? i18n("Abrir una ventana nueva") : i18n("Abrir")
            icon: "window-new"
            onClicked: dock.menuItem.newInstance()
        }
        PlasmaExtras.MenuItem {
            visible: dock.menuItem !== null && dock.menuItem.launcherUrl !== ""
            text: dock.menuItem && dock.menuItem.pinned ? i18n("Quitar del Dock") : i18n("Mantener en el Dock")
            icon: dock.menuItem && dock.menuItem.pinned ? "window-unpin" : "window-pin"
            onClicked: dock.menuItem.togglePinned()
        }
        PlasmaExtras.MenuItem {
            visible: dock.menuItem !== null
            enabled: dock.menuItem !== null && dock.menuItem.index > 0
            text: dock.vertical ? i18n("Mover arriba") : i18n("Mover a la izquierda")
            icon: dock.vertical ? "go-up" : "go-previous"
            onClicked: dock.moveTask(dock.menuItem.index, -1)
        }
        PlasmaExtras.MenuItem {
            visible: dock.menuItem !== null
            enabled: dock.menuItem !== null && dock.menuItem.index < dock.count - 1
            text: dock.vertical ? i18n("Mover abajo") : i18n("Mover a la derecha")
            icon: dock.vertical ? "go-down" : "go-next"
            onClicked: dock.moveTask(dock.menuItem.index, 1)
        }
        PlasmaExtras.MenuItem {
            separator: true
            visible: dock.menuItem !== null && dock.menuItem.isWindow
        }
        PlasmaExtras.MenuItem {
            visible: dock.menuItem !== null && dock.menuItem.isWindow
            text: dock.menuItem && dock.menuItem.windowCount > 1 ? i18n("Cerrar todas las ventanas") : i18n("Cerrar")
            icon: "window-close"
            onClicked: dock.menuItem.close()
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
