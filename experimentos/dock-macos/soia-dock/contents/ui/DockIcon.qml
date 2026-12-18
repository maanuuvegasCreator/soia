// Un icono del Dock (lanzador o aplicación abierta).
//
// La celda ocupa el hueco de la barra en reposo (es lo que se publica a KWin para la
// Lámpara mágica); el icono sobresale hacia fuera del borde al aumentar. El icono se
// rasteriza una vez a tamaño máximo y se escala con `scale` (transformación en GPU).
// Todo está en el sistema del escenario de Dock.qml (Dock abajo); en los laterales el
// escenario se gira y aquí solo se gira el dibujo del icono al revés.
import QtQuick
import org.kde.kirigami as Kirigami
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
    readonly property real iconTop: dock.bandTop + dock.band - dock.pad - dock.iconSize * magnification

    // Al cambiar de hueco (reordenar, abrir o cerrar otra app) el icono se desliza desde
    // donde estaba en vez de saltar. Solo anima en ese momento.
    property real shift: 0
    property int previousSlot: -1
    onSlotIndexChanged: {
        if (previousSlot >= 0 && dock.animationsEnabled) {
            shift += (previousSlot - slotIndex) * dock.slot;
            slide.restart();
        }
        previousSlot = slotIndex;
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
    Component.onCompleted: {
        previousSlot = slotIndex;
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
            newInstance();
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

    // Destino al soltar archivos (el Dock no se aumenta mientras se arrastra desde otra app).
    Rectangle {
        visible: cell.dock.dropActive && cell.dock.hoveredIndex === cell.index
        anchors.fill: parent
        anchors.margins: 2
        radius: Math.round(cell.dock.iconSize * 0.2)
        color: Kirigami.Theme.highlightColor
        opacity: 0.35
    }

    Item {
        id: hop
        width: cell.width
        height: cell.height
        y: cell.dock.bounceKey !== "" && cell.dock.bounceKey === cell.key ? cell.dock.bounceY : 0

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

    // Punto bajo las apps abiertas; naranja si una de sus ventanas pide atención.
    Rectangle {
        visible: cell.demanding || (cell.dock.cfg.showIndicators && cell.model.IsLauncher !== true && !cell.starting)
        width: cell.demanding ? 7 : 5
        height: width
        radius: width / 2
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Math.max(1, Math.round(cell.dock.pad / 2) - 3)
        color: cell.demanding ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.textColor
        opacity: cell.demanding || cell.model.IsActive === true ? 0.9 : 0.5
    }
}
