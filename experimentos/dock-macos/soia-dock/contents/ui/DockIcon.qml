// Un icono del Dock (lanzador o aplicación abierta).
//
// La celda ocupa el hueco de la barra en reposo (es lo que se publica a KWin para la
// Lámpara mágica); el icono sobresale hacia fuera del borde al aumentar. El icono se
// rasteriza una vez a tamaño máximo y se escala con `scale` (transformación en GPU).
// Todo está en el sistema del escenario de Dock.qml (Dock abajo); en los laterales el
// escenario se gira y aquí solo se gira el dibujo del icono al revés.
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager
import "zoom.js" as Zoom

Item {
    id: cell

    required property int index
    required property var model
    required property var dock

    // Hueco que ocupa en la fila (en el borde derecho el orden va al revés).
    readonly property int slotIndex: dock.reversed ? dock.count - 1 - index : index
    readonly property real cellX: Zoom.magnify(slotIndex * dock.slot, dock.mouseU, dock.radius, dock.gain)
    readonly property real cellW: Zoom.magnify((slotIndex + 1) * dock.slot, dock.mouseU, dock.radius, dock.gain) - cellX
    readonly property real magnification: cellW / dock.slot          // 1 … maxZoom
    readonly property int maxIcon: Math.ceil(dock.iconSize * dock.maxZoom)
    // Borde exterior del icono aumentado, en el escenario (para colocar el nombre encima).
    // Es una función: solo la usa el globo del nombre, que la vuelve a evaluar solo para el
    // icono que lo muestra (como propiedad, se recalcularía en cada icono y fotograma).
    function iconTop() {
        return dock.bandTop + dock.band - dock.pad - dock.iconSize * magnification;
    }

    // Al reordenar, el icono se desliza desde donde estaba en vez de saltar. Solo si cambió
    // su posición en la lista: si solo cambió el número de iconos (en el borde derecho eso
    // mueve todos los huecos), no se anima, porque se deslizaría hacia el lado contrario.
    property real shift: 0
    property int previousSlot: -1
    property int previousIndex: -1
    onSlotIndexChanged: {
        if (previousSlot >= 0 && previousIndex !== index && dock.animationsEnabled) {
            shift += (previousSlot - slotIndex) * dock.slot;
            slide.restart();
        }
        previousSlot = slotIndex;
        previousIndex = index;
    }
    NumberAnimation {
        id: slide
        target: cell
        property: "shift"
        to: 0
        duration: Math.round(180 * cell.dock.speed)
        easing.type: Easing.OutCubic
    }

    x: dock.baseLeft + cellX + shift
    y: dock.bandTop
    width: cellW
    height: dock.band

    // Identifica la aplicación aunque el icono cambie (lanzador → arranque → ventana).
    readonly property string key: String(model.LauncherUrlWithoutIcon ?? "") || String(model.AppId ?? "")
    readonly property string launcherUrl: String(model.LauncherUrlWithoutIcon ?? "")
    readonly property string appName: model.AppName || model.display || ""
    readonly property bool isTrash: false
    readonly property bool starting: model.IsStartup === true
    readonly property bool isWindow: model.IsWindow === true
    readonly property bool isGroup: model.IsGroupParent === true
    readonly property bool demanding: model.IsDemandingAttention === true
    readonly property bool pinned: model.HasLauncher === true || model.IsLauncher === true
    readonly property int windowCount: isGroup ? Math.max(1, model.ChildCount ?? 1) : (isWindow ? 1 : 0)
    readonly property var screenGeometry: model.ScreenGeometry

    // Una app que arranca desde otro sitio (menú, terminal…) también rebota.
    onStartingChanged: {
        if (starting) {
            dock.launchBounce(key);
        }
    }
    onDemandingChanged: {
        if (demanding) {
            dock.attentionBounce(key);
        }
    }
    onIsWindowChanged: dock.schedulePublish()
    // Una ventana que cambia de pantalla minimiza hacia el Dock de su nueva pantalla.
    onScreenGeometryChanged: dock.schedulePublish()
    Component.onCompleted: {
        previousSlot = slotIndex;
        previousIndex = index;
        if (starting) {
            dock.launchBounce(key);
        }
        if (isWindow) {
            dock.schedulePublish();
        }
    }

    function modelIndex() {
        return dock.tasksModel.makeModelIndex(index);
    }

    function activate(button) {
        const tasks = dock.tasksModel;
        if (button === Qt.MiddleButton) {
            // Opción middleClickAction: 0 abrir otra ventana, 1 cerrar, 2 nada.
            if (dock.cfg.middleClickAction === 0) {
                newInstance();
            } else if (dock.cfg.middleClickAction === 1 && isWindow) {
                close();
            }
            return;
        }
        if (model.IsLauncher === true) {
            tasks.requestActivate(modelIndex());
            dock.launchBounce(key);
            return;
        }
        if (model.IsActive === true && dock.cfg.clickMinimizes) {
            // Clic en la app que está delante: minimizar (en un grupo, todas sus ventanas).
            // Antes se publica la posición actual del icono (el Dock está aumentado).
            dock.publishFor(cell);
            tasks.requestToggleMinimized(modelIndex());
        } else if (isGroup) {
            // Plasma no activa un grupo: se trae la primera de sus ventanas.
            tasks.requestActivate(tasks.makeModelIndex(index, 0));
        } else {
            tasks.requestActivate(modelIndex());
        }
    }

    // Rueda del ratón: activa la ventana siguiente (direction 1) o anterior (-1) de la app.
    function cycleWindows(direction) {
        const tasks = dock.tasksModel;
        if (!isGroup) {
            tasks.requestActivate(modelIndex());
            return;
        }
        const n = tasks.rowCount(modelIndex());
        if (n <= 0) {
            return;
        }
        let current = -1;
        for (let i = 0; i < n; ++i) {
            if (tasks.data(tasks.makeModelIndex(index, i), TaskManager.AbstractTasksModel.IsActive) === true) {
                current = i;
                break;
            }
        }
        const next = current < 0 ? 0 : (current + direction + n) % n;
        tasks.requestActivate(tasks.makeModelIndex(index, next));
    }

    function newInstance() {
        dock.tasksModel.requestNewInstance(modelIndex());
        dock.launchBounce(key);
    }

    function togglePinned() {
        if (launcherUrl === "") {
            return;
        }
        if (pinned) {
            dock.tasksModel.requestRemoveLauncher(launcherUrl);
        } else {
            dock.tasksModel.requestAddLauncher(launcherUrl);
        }
    }

    function close() {
        dock.tasksModel.requestClose(modelIndex());
    }

    // Destino al soltar archivos (el Dock no se aumenta mientras se arrastra desde otra app)
    // y, si se quiere, el icono bajo el cursor: un recuadro detrás del icono aumentado.
    // Solo existe en el icono resaltado (Loader): los demás no recalculan su tamaño en cada
    // fotograma del aumento.
    Loader {
        readonly property bool dropTarget: cell.dock.dropActive && cell.dock.hoveredIndex === cell.index
        active: dropTarget || (cell.dock.cfg.hoverHighlight && cell.dock.hovering && cell.dock.hoveredIndex === cell.index && !cell.dock.dragging)
        anchors.fill: parent
        sourceComponent: Item {
            Rectangle {
                readonly property real side: cell.dock.iconSize * cell.magnification + cell.dock.pad
                width: Math.min(cell.width, side)
                height: side
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: Math.round(cell.dock.pad / 2)
                radius: Math.round(side * 0.22)
                color: cell.dock.dropActive ? Kirigami.Theme.highlightColor : Kirigami.Theme.textColor
                opacity: cell.dock.dropActive ? 0.35 : 0.12
            }
        }
    }

    Item {
        id: hop
        width: cell.width
        height: cell.height
        y: {
            const offset = cell.dock.bounceY[cell.key];
            if (offset === undefined) {
                return 0;
            }
            const b = cell.dock.bounceState[cell.key];
            return !b || !b.attention || cell.demanding ? offset : 0;
        }

        Item {
            width: cell.maxIcon
            height: cell.maxIcon
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: cell.dock.pad
            transformOrigin: Item.Bottom
            scale: cell.magnification / cell.dock.maxZoom
            // El icono que se arrastra para reordenar se ve un poco transparente.
            opacity: cell.dock.dragging && cell.dock.dragIndex === cell.index ? 0.6 : 1

            Kirigami.Icon {
                anchors.fill: parent
                rotation: -cell.dock.contentRotation     // de pie también en los laterales
                source: cell.model.decoration
                roundToIconSize: false
                animated: false
                active: false
                smooth: true
            }
        }
    }

    // Indicador de app abierta (opciones indicatorStyle e indicatorColor): punto, raya o un
    // punto por ventana (hasta 3). Naranja y algo mayor si una de sus ventanas pide atención.
    Row {
        id: indicator
        readonly property bool open: cell.model.IsLauncher !== true && !cell.starting && cell.windowCount > 0
        readonly property int style: cell.dock.cfg.indicatorStyle
        readonly property color baseColor: cell.dock.cfg.indicatorColor === 1 ? Kirigami.Theme.highlightColor
                                         : cell.dock.cfg.indicatorColor === 2 ? cell.dock.cfg.indicatorCustomColor
                                         : Kirigami.Theme.textColor
        visible: cell.demanding || (cell.dock.cfg.showIndicators && open)
        spacing: 3
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Math.max(1, Math.round(cell.dock.pad / 2) - 3)
        opacity: cell.demanding || cell.model.IsActive === true ? 0.95 : 0.55

        Repeater {
            model: indicator.style === 2 && !cell.demanding ? Math.min(3, Math.max(1, cell.windowCount)) : 1
            delegate: Rectangle {
                readonly property bool line: indicator.style === 1 && !cell.demanding
                width: cell.demanding ? 7 : (line ? Math.round(cell.dock.iconSize * 0.32) : 5)
                height: cell.demanding ? 7 : (line ? 3 : 5)
                radius: height / 2
                color: cell.demanding ? Kirigami.Theme.neutralTextColor : indicator.baseColor
            }
        }
    }
}
