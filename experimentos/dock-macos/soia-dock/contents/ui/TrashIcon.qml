// Papelera al final del Dock, tras una línea de separación (como en macOS).
//
// - Clic: abre la papelera en el gestor de archivos predeterminado (`kioclient exec trash:/`:
//   KIO sabe que es una carpeta; Qt.openUrlExternally no, y pregunta con qué abrirla).
// - Soltar archivos encima: van a la papelera con `kioclient move` (KIO hace el trabajo y
//   guarda lo necesario para restaurarlos). Solo se aceptan archivos locales y cada ruta va
//   entre comillas simples escapadas: un nombre de archivo nunca se interpreta como orden.
// - El icono cambia a "llena" con un FolderListModel sobre ~/.local/share/Trash/files: lo
//   vigila el sistema de archivos (inotify), sin sondear.
// No vacía la papelera: eso se hace desde el gestor de archivos, que pide confirmación.
import QtQuick
import QtCore
import Qt.labs.folderlistmodel
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support
import "zoom.js" as Zoom

Item {
    id: cell

    required property var dock

    readonly property int index: dock.taskCount
    readonly property int slotIndex: dock.reversed ? dock.count - 1 - index : index
    readonly property real cellX: Zoom.magnify(slotIndex * dock.slot, dock.mouseU, dock.radius, dock.gain)
    readonly property real cellW: Zoom.magnify((slotIndex + 1) * dock.slot, dock.mouseU, dock.radius, dock.gain) - cellX
    readonly property real magnification: cellW / dock.slot
    readonly property int maxIcon: Math.ceil(dock.iconSize * dock.maxZoom)
    function iconTop() {
        return dock.bandTop + dock.band - dock.pad - dock.iconSize * magnification;
    }

    x: dock.baseLeft + cellX
    y: dock.bandTop
    width: cellW
    height: dock.band

    readonly property bool isTrash: true
    readonly property bool isWindow: false
    readonly property string key: ""
    readonly property string launcherUrl: ""
    readonly property string appName: i18n("Papelera")
    readonly property bool full: trashFiles.count > 0

    function activate(button) {
        if (button !== undefined && button !== Qt.LeftButton) {
            return;                      // el clic central no hace nada en la papelera
        }
        run("kioclient exec 'trash:/'");
    }

    // DataSource no repite una orden idéntica mientras la anterior sigue en marcha: se le
    // añade un comentario de shell distinto cada vez.
    property int runCount: 0
    function run(command) {
        runCount += 1;
        executable.connectSource(command + " # " + runCount);
    }

    // Comillas simples para sh: ' se escribe '\''.
    function shellQuote(text) {
        return "'" + String(text).replace(/'/g, "'\\''") + "'";
    }

    // Una sola orden para todos (un solo diálogo si hay conflictos).
    function moveToTrash(urls) {
        const quoted = [];
        for (let i = 0; i < urls.length; ++i) {
            const url = String(urls[i]);
            if (url.startsWith("file:")) {
                quoted.push(shellQuote(url));   // solo archivos locales
            }
        }
        if (quoted.length > 0) {
            run("kioclient move " + quoted.join(" ") + " 'trash:/'");
        }
    }

    P5Support.DataSource {
        id: executable
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => {
            disconnectSource(sourceName);
            // Si la carpeta de la papelera no existía (nunca se había tirado nada), el
            // modelo no la vigilaba: se vuelve a asignar para que la encuentre.
            trashFiles.folder = "";
            trashFiles.folder = cell.trashFolder;
        }
    }

    readonly property url trashFolder: StandardPaths.writableLocation(StandardPaths.GenericDataLocation) + "/Trash/files"

    FolderListModel {
        id: trashFiles
        folder: cell.trashFolder
        showDirs: true
        showHidden: true
        showDotAndDotDot: false
        sortField: FolderListModel.Unsorted   // solo importa si hay algo: no ordena miles de archivos
    }

    // Una carpeta que no existe no se vigila. En una cuenta nueva (sin papelera aún), KIO la
    // crea al listarla, con sus permisos; después onNewData vuelve a asignar la carpeta.
    Component.onCompleted: {
        const path = decodeURIComponent(String(trashFolder).replace(/^file:\/\//, ""));
        run("test -d " + shellQuote(path) + " || kioclient ls 'trash:/' >/dev/null 2>&1");
    }

    // Destino al soltar archivos (el Dock no se aumenta mientras se arrastra desde otra app)
    // y, si se quiere, el icono bajo el cursor (como en los demás iconos).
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

    // Línea entre las apps y la papelera, en el centro del hueco que las separa.
    Rectangle {
        x: cell.dock.reversed ? cell.width - 1 : 0
        width: 1
        height: Math.round(cell.dock.band * 0.62)
        anchors.verticalCenter: parent.verticalCenter
        color: Kirigami.Theme.textColor
        opacity: 0.25
    }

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
            rotation: -cell.dock.contentRotation
            source: cell.full ? "user-trash-full" : "user-trash"
            roundToIconSize: false
            animated: false
            active: false
            smooth: true
        }
    }
}
