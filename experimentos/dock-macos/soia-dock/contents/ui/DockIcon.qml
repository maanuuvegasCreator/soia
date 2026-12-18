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

    x: dock.baseLeft + cellX
    y: dock.bandTop
    width: cellW
    height: dock.band

    // Identifica la aplicación aunque el icono cambie (lanzador → arranque → ventana).
    readonly property string key: String(model.LauncherUrlWithoutIcon ?? "") || String(model.AppId ?? "")
    readonly property string launcherUrl: String(model.LauncherUrlWithoutIcon ?? "")
    readonly property string appName: model.AppName || model.display || ""
    readonly property bool starting: model.IsStartup === true
    readonly property bool isWindow: model.IsWindow === true
    readonly property bool pinned: model.HasLauncher === true || model.IsLauncher === true
    readonly property int windowCount: model.IsGroupParent === true ? Math.max(1, model.ChildCount ?? 1) : (isWindow ? 1 : 0)

    // Una app que arranca desde otro sitio (menú, terminal…) también rebota.
    onStartingChanged: {
        if (starting) {
            dock.startBounce(key);
        }
    }
    onIsWindowChanged: dock.schedulePublish()
    Component.onCompleted: {
        if (starting) {
            dock.startBounce(key);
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
            dock.startBounce(key);
            return;
        }
        if (model.IsActive === true && dock.cfg.clickMinimizes) {
            // Clic en la app que está delante: minimizar (en un grupo, todas sus ventanas).
            // Antes se publica la posición actual del icono (el Dock está aumentado).
            dock.publishFor(cell);
            tasks.requestToggleMinimized(modelIndex());
        } else if (model.IsGroupParent === true) {
            // Plasma no activa un grupo: se trae la primera de sus ventanas.
            tasks.requestActivate(tasks.makeModelIndex(index, 0));
        } else {
            tasks.requestActivate(modelIndex());
        }
    }

    function newInstance() {
        dock.tasksModel.requestNewInstance(modelIndex());
        dock.startBounce(key);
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

    // Punto bajo las apps abiertas.
    Rectangle {
        visible: cell.dock.cfg.showIndicators && cell.model.IsLauncher !== true && cell.model.IsStartup !== true
        width: 5
        height: 5
        radius: 2.5
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Math.max(1, Math.round(cell.dock.pad / 2) - 3)
        color: Kirigami.Theme.textColor
        opacity: cell.model.IsActive === true ? 0.9 : 0.5
    }
}
