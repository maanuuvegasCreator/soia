// Un icono del Dock (lanzador o aplicación abierta).
//
// La celda ocupa el hueco de la barra en reposo (es lo que se publica a KWin para la
// Lámpara mágica); el icono sobresale por arriba al aumentar. El icono se rasteriza una
// vez a tamaño máximo y se escala con `scale` (transformación en GPU).
import QtQuick
import org.kde.kirigami as Kirigami
import "zoom.js" as Zoom

Item {
    id: cell

    required property int index
    required property var model
    required property var dock

    readonly property real cellX: Zoom.magnify(index * dock.slot, dock.mouseU, dock.radius, dock.gain)
    readonly property real cellW: Zoom.magnify((index + 1) * dock.slot, dock.mouseU, dock.radius, dock.gain) - cellX
    readonly property real magnification: cellW / dock.slot          // 1 … maxZoom
    readonly property int maxIcon: Math.round(dock.iconSize * dock.maxZoom)
    readonly property real iconTop: height - dock.pad - dock.iconSize * magnification

    x: dock.baseLeft + cellX
    y: dock.bandTop
    width: cellW
    height: dock.band

    // Identifica la aplicación aunque el icono cambie (lanzador → arranque → ventana).
    readonly property string key: String(model.LauncherUrlWithoutIcon ?? "") || String(model.AppId ?? "")
    readonly property bool starting: model.IsStartup === true
    readonly property bool isWindow: model.IsWindow === true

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

    // Publica dónde está este icono para que la ventana se minimice hacia él.
    function publishGeometry() {
        if (!isWindow) {
            return;
        }
        // Firma de Plasma 6.8 (índice, rectángulo, delegado); el backend de Wayland
        // calcula la posición en la superficie a partir del delegado.
        const rect = Qt.rect(x, y, width, height);
        dock.tasksModel.requestPublishDelegateGeometry(dock.tasksModel.makeModelIndex(index), rect, cell);
    }

    function activate(button) {
        const tasks = dock.tasksModel;
        const modelIndex = tasks.makeModelIndex(index);
        if (button === Qt.MiddleButton) {
            tasks.requestNewInstance(modelIndex);
            dock.startBounce(key);
            return;
        }
        if (model.IsLauncher === true) {
            tasks.requestActivate(modelIndex);
            dock.startBounce(key);
            return;
        }
        if (model.IsActive === true) {
            // Clic en la app que está delante: minimizar (en un grupo, todas sus ventanas).
            // Antes se publica la posición actual del icono (el Dock está aumentado).
            publishGeometry();
            tasks.requestToggleMinimized(modelIndex);
        } else if (model.IsGroupParent === true) {
            // Plasma no activa un grupo: se trae la primera de sus ventanas.
            tasks.requestActivate(tasks.makeModelIndex(index, 0));
        } else {
            tasks.requestActivate(modelIndex);
        }
    }

    Item {
        id: hop
        width: cell.width
        height: cell.height
        y: cell.dock.bounceKey !== "" && cell.dock.bounceKey === cell.key ? cell.dock.bounceY : 0

        Kirigami.Icon {
            width: cell.maxIcon
            height: cell.maxIcon
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: cell.dock.pad
            transformOrigin: Item.Bottom
            scale: cell.magnification / cell.dock.maxZoom
            source: cell.model.decoration
            roundToIconSize: false
            animated: false
            active: false
            smooth: true
        }
    }

    // Punto bajo las apps abiertas.
    Rectangle {
        visible: cell.model.IsLauncher !== true && cell.model.IsStartup !== true
        width: 5
        height: 5
        radius: 2.5
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Math.max(1, Math.round(cell.dock.pad / 2) - 3)
        color: Kirigami.Theme.textColor
        opacity: cell.model.IsActive === true ? 0.9 : 0.5
    }

    // Nombre de la app sobre el icono aumentado (solo existe en pantalla el del icono bajo el cursor).
    Rectangle {
        visible: cell.dock.hoveredIndex === cell.index && cell.dock.zoom > 0.6
        anchors.horizontalCenter: parent.horizontalCenter
        y: cell.iconTop - height - 6
        width: name.implicitWidth + 20
        height: name.implicitHeight + 8
        radius: height / 2
        color: Qt.rgba(Kirigami.Theme.backgroundColor.r, Kirigami.Theme.backgroundColor.g, Kirigami.Theme.backgroundColor.b, 0.92)
        border.width: 1
        border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.14)

        Text {
            id: name
            anchors.centerIn: parent
            // Nombre de la aplicación, no el título de la ventana.
            text: cell.model.AppName || cell.model.display || ""
            color: Kirigami.Theme.textColor
            font: Kirigami.Theme.defaultFont
        }
    }
}
