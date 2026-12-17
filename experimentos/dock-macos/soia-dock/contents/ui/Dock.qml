// Ventana del Dock: superficie layer-shell anclada abajo, con aumento de iconos.
//
// Qué la hace ligera (ver docs/dock-macos.md, "Dock propio"):
// - No hay temporizadores ni animaciones en reposo: sin ratón encima, el Dock no hace nada
//   y la escena no se vuelve a dibujar.
// - El aumento se calcula en zoom.js (forma cerrada: dos senos por icono y evento de ratón,
//   sin crear objetos). Solo se redibuja cuando el cursor se mueve encima del Dock.
// - Los iconos se rasterizan UNA vez al tamaño máximo y la GPU los escala (propiedad
//   `scale`): aumentar no vuelve a dibujar ningún SVG.
// - El aumento y el rebote avanzan por fotogramas dibujados, con un paso máximo: un
//   fotograma que llega tarde no provoca saltos. Solo corren mientras hay animación.
// - El rebote es una sola animación de la ventana (no una por icono), y solo corre
//   mientras una aplicación arranca.
// - Sin desenfoque, sombras ni capas (layer.enabled): un rectángulo translúcido.
// - La ventana solo es alta mientras el cursor está encima o un icono rebota; en reposo mide
//   lo que la barra. Limitación: a los lados de la barra queda una franja transparente que no
//   deja pasar clics (una ventana QML no tiene máscara de entrada).
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.layershell 1.0 as LayerShell
import "zoom.js" as Zoom

Window {
    id: dock

    required property var tasksModel
    property int iconSize: 48
    property real maxZoom: 2.0

    // Medidas derivadas (píxeles lógicos).
    readonly property int spacing: Math.round(iconSize * 0.25)
    readonly property int slot: iconSize + spacing
    readonly property int pad: Math.round(iconSize * 0.18)
    readonly property int band: iconSize + 2 * pad          // alto de la barra en reposo
    readonly property int margin: 6                          // separación del borde (flotante)
    readonly property int labelSpace: 36                     // sitio para el nombre de la app
    readonly property int raise: Math.ceil(iconSize * (maxZoom - 1))
    readonly property real radius: slot * 2.5                // alcance del aumento (~2,5 iconos)
    readonly property int count: icons.count

    // Estado del aumento.
    property real zoom: 0          // intensidad 0..1 (se anima al entrar y salir)
    property real mouseU: 0        // cursor en coordenadas de la fila sin aumentar
    property bool hovering: false
    property int hoveredIndex: -1
    // La ventana crece mientras hay aumento o un icono rebota (si no, se cortaría).
    readonly property bool expanded: hovering || zoom > 0 || bounceKey !== ""

    // Geometría de la fila. Cada icono calcula su hueco con Zoom.magnify (DockIcon.qml).
    readonly property real gain: (maxZoom - 1) * zoom
    readonly property real baseLeft: (width - count * slot) / 2
    readonly property real rowLeft: Zoom.magnify(0, mouseU, radius, gain)
    readonly property real rowRight: Zoom.magnify(count * slot, mouseU, radius, gain)
    readonly property int bandTop: height - margin - band

    color: "transparent"
    visible: true
    transientParent: null
    // Ancho fijo: la fila más lo que crece como máximo (g·R) y un margen.
    width: count * slot + Math.ceil(radius * (maxZoom - 1)) + 2 * pad + 8
    height: margin + band + (expanded ? raise + labelSpace : 0)

    LayerShell.Window.scope: "soia-dock"
    LayerShell.Window.layer: LayerShell.Window.LayerTop
    LayerShell.Window.anchors: LayerShell.Window.AnchorBottom
    LayerShell.Window.exclusionZone: margin + band
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone

    // Duraciones de Plasma: si el usuario desactiva las animaciones, valen 0.
    readonly property int zoomInDuration: Kirigami.Units.longDuration
    readonly property int zoomOutDuration: Math.round(Kirigami.Units.longDuration * 1.25)

    // --- Animaciones guiadas por fotogramas ---
    // El aumento y el rebote avanzan una vez por fotograma (FrameAnimation, al ritmo de la
    // pantalla) y como mucho maxStepMs por fotograma. Si un fotograma llega tarde (al crecer
    // la ventana, o por la gráfica), la animación se retrasa una pizca en vez de dar un salto.
    // FrameAnimation solo corre mientras hay algo animándose.
    readonly property int maxStepMs: 20

    property real zoomFrom: 0
    property real zoomTo: 0
    property real zoomProgress: 1        // 0..1; 1 = sin animación de aumento en curso
    property int zoomDuration: 0

    // --- Rebote al abrir una aplicación ---
    // Vive en la ventana y no en el icono: Plasma sustituye el lanzador por la app que
    // arranca y luego por su ventana (cada paso es un icono nuevo), y el rebote debe seguir.
    property string bounceKey: ""
    property real bounceY: 0
    property real bouncePhase: 0         // ms dentro del salto actual
    property real bounceStarted: 0
    readonly property int hopHeight: Math.round(iconSize * 0.6)
    readonly property int hopDuration: Kirigami.Units.longDuration > 0 ? 400 : 0
    readonly property int maxBounceMs: 8000

    readonly property bool animating: zoomProgress < 1 || bounceKey !== ""

    function startZoom(target) {
        const full = target > zoom ? zoomInDuration : zoomOutDuration;
        // Si se invierte a medias, solo se recorre lo que falta.
        const duration = Math.round(full * Math.abs(target - zoom));
        if (duration <= 0) {
            zoom = target;
            zoomProgress = 1;
            schedulePublish();
            return;
        }
        zoomFrom = zoom;
        zoomTo = target;
        zoomDuration = duration;
        zoomProgress = 0;
    }

    function startBounce(key) {
        if (hopDuration <= 0 || key === "") {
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

    // Un paso de animación por fotograma; elapsedMs es el tiempo desde el anterior.
    function step(elapsedMs) {
        const dt = Math.min(elapsedMs, maxStepMs);

        if (zoomProgress < 1) {
            zoomProgress = Math.min(1, zoomProgress + dt / zoomDuration);
            const p = zoomProgress;
            // Entrada: arranca rápido y frena (responde al instante). Salida: suave en los
            // dos extremos.
            const eased = zoomTo > zoomFrom ? 1 - (1 - p) * (1 - p)
                                            : (p < 0.5 ? 2 * p * p : 1 - 2 * (1 - p) * (1 - p));
            zoom = zoomFrom + (zoomTo - zoomFrom) * eased;
            if (zoomProgress >= 1) {
                schedulePublish();
            }
        }

        if (bounceKey !== "") {
            bouncePhase += dt;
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
    }

    FrameAnimation {
        running: dock.animating          // en reposo no se ejecuta nada por fotograma
        onTriggered: dock.step(frameTime * 1000)
    }

    onHoveringChanged: startZoom(hovering ? 1 : 0)
    onHeightChanged: schedulePublish()
    onCountChanged: schedulePublish()

    // Posición de cada icono para la Lámpara mágica (KWin la lee relativa a esta ventana).
    // Solo al terminar el aumento, cambiar de tamaño o aparecer una ventana: nunca en cada
    // fotograma. Qt.callLater agrupa varias peticiones en una y espera a que las posiciones
    // estén al día.
    function schedulePublish() {
        Qt.callLater(publishGeometry);
    }

    function publishGeometry() {
        for (let i = 0; i < icons.count; ++i) {
            const item = icons.itemAt(i);
            if (item) {
                item.publishGeometry();
            }
        }
    }

    function updateHover(x, y) {
        const left = baseLeft + rowLeft - pad;
        const right = baseLeft + rowRight + pad;
        const top = bandTop - raise * zoom;
        const inside = x >= left && x <= right && y >= top;
        if (inside) {
            mouseU = x - baseLeft;
            hoveredIndex = Zoom.indexAt(count, slot, mouseU, mouseU, radius, gain);
        } else {
            hoveredIndex = -1;
        }
        hovering = inside;
    }

    // Fondo: rectángulo translúcido con el ancho de la fila aumentada.
    Rectangle {
        x: dock.baseLeft + dock.rowLeft - dock.pad
        y: dock.bandTop
        width: dock.rowRight - dock.rowLeft + 2 * dock.pad
        height: dock.band
        radius: Math.round(dock.iconSize * 0.35)
        color: Qt.rgba(Kirigami.Theme.backgroundColor.r, Kirigami.Theme.backgroundColor.g, Kirigami.Theme.backgroundColor.b, 0.78)
        border.width: 1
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

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        onPositionChanged: mouse => dock.updateHover(mouse.x, mouse.y)
        onExited: {
            dock.hoveredIndex = -1;
            dock.hovering = false;
        }
        onClicked: mouse => {
            const item = icons.itemAt(dock.hoveredIndex);
            if (item) {
                item.activate(mouse.button);
            }
        }
    }
}
