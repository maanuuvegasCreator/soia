// Búsqueda de documentos (decisión 56): no viene descargada ni mira nada por su cuenta. Aquí se
// ve cuánto ocupa, se activa con un botón y se eligen las carpetas en las que busca; también se
// quitan (y se borra lo leído de ellas) y se desactiva (y se borra su modelo).
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.ScrollablePage {
    id: page

    // El control de la búsqueda de la ventana (uno para toda la app).
    required property SearchControl busqueda
    property string aviso: ""
    property bool avisoError: false

    readonly property var estado: busqueda.status
    readonly property bool leido: estado.activada !== undefined
    readonly property var modelo: estado.busqueda || {}
    readonly property var indice: estado.indice || {}
    readonly property var carpetas: indice.carpetas || []
    readonly property bool activada: estado.activada === true
    readonly property bool lista: activada && modelo.instalada === true && estado.ia_apagada !== true
    readonly property bool descargando: activada && modelo.instalada !== true
    readonly property int pendientes: indice.pendientes || 0
    readonly property int documentos: indice.documentos || 0

    // Cómo va la lectura de las carpetas.
    function lectura() {
        if (pendientes > 0)
            return i18np("Leídos: %2. Queda 1 documento por leer.", "Leídos: %2. Quedan %1 documentos por leer.", pendientes, documentos);
        if (documentos === 0)
            return i18n("En estas carpetas no hay documentos que pueda leer (texto, Markdown, LibreOffice, Word y PDF).");
        return i18np("1 documento leído. Ya puedes preguntar por él en la conversación.", "%1 documentos leídos. Ya puedes preguntar por ellos en la conversación.", documentos);
    }

    title: i18n("Búsqueda")

    Component.onCompleted: busqueda.refresh()

    // Al acabar la descarga, el aviso de que está en marcha ya no es verdad. Solo si se había
    // avisado de algo: al abrir la página con la búsqueda ya lista no se dice nada.
    onListaChanged: {
        if (lista && aviso.length > 0 && !avisoError)
            aviso = i18n("La búsqueda ya está lista.");
    }

    Connections {
        target: page.busqueda

        function onNotice(message, error) {
            page.aviso = message;
            page.avisoError = error;
        }
    }

    // Mientras se descarga o quedan documentos por leer, se mira cada 5 s cómo va.
    Timer {
        interval: 5000
        repeat: true
        running: page.visible && (page.descargando || (page.lista && page.pendientes > 0))
        onTriggered: page.busqueda.refresh()
    }

    FolderDialog {
        id: elegir

        title: i18n("Elige una carpeta en la que buscar")
        onAccepted: page.busqueda.addFolder(selectedFolder)
    }

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: i18n("El asistente puede buscar en tus documentos por lo que dicen, no solo por su nombre: «¿dónde apunté cuándo toca vacunar al perro?». Solo mira en las carpetas que añadas aquí. Lo que lee se guarda en un índice privado de tu carpeta personal y nada sale de este equipo.")
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: text.length > 0
            type: page.avisoError ? Kirigami.MessageType.Error : Kirigami.MessageType.Information
            text: page.aviso
            Accessible.role: Accessible.AlertMessage
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.estado.ia_apagada === true
            type: Kirigami.MessageType.Warning
            text: i18n("La IA está apagada. Enciéndela para usar la búsqueda.")
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.descargando && page.estado.red_medida === true
            type: Kirigami.MessageType.Warning
            text: i18n("Estás conectado a una red con límite de datos: la búsqueda se descargará cuando te conectes a una red sin límite.")
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: !page.leido
            wrapMode: Text.Wrap
            text: page.busqueda.unavailable ? i18n("No se ha podido comprobar la búsqueda en este sistema.") : i18n("Comprobando…")
        }

        // No cabe en el equipo: se dice por qué.
        QQC2.Label {
            Layout.fillWidth: true
            visible: page.leido && !page.modelo.nivel
            wrapMode: Text.Wrap
            text: i18n("La búsqueda no cabe en este equipo: %1", page.modelo.motivo || "")
        }

        RowLayout {
            Layout.fillWidth: true
            visible: page.descargando && page.estado.red_medida !== true && page.estado.ia_apagada !== true
            spacing: Kirigami.Units.smallSpacing

            QQC2.BusyIndicator {
                running: parent.visible
            }

            QQC2.Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: i18n("Descargando la búsqueda (%1 MiB) en segundo plano. Puedes seguir usando el asistente y cerrar esta ventana.", page.modelo.tamano_mib || 0)
            }
        }

        QQC2.Button {
            visible: page.leido && !page.activada && !!page.modelo.nivel
            enabled: !page.busqueda.changing && page.estado.ia_apagada !== true
            text: i18n("Activar la búsqueda (descarga %1 MiB)", page.modelo.tamano_mib || 0)
            icon.name: "search"
            onClicked: page.busqueda.activate()
        }

        Kirigami.Heading {
            Layout.fillWidth: true
            Layout.topMargin: Kirigami.Units.largeSpacing
            visible: page.activada || page.carpetas.length > 0
            level: 3
            text: i18n("Carpetas en las que busca")
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: page.activada && page.leido && page.carpetas.length === 0
            wrapMode: Text.Wrap
            text: i18n("Ninguna todavía. Añade una para empezar, por ejemplo Documentos.")
        }

        Repeater {
            model: page.carpetas

            delegate: RowLayout {
                id: fila

                required property string modelData

                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Kirigami.Icon {
                    source: "folder"
                    implicitWidth: Kirigami.Units.iconSizes.smallMedium
                    implicitHeight: Kirigami.Units.iconSizes.smallMedium
                }

                QQC2.Label {
                    Layout.fillWidth: true
                    text: fila.modelData
                    textFormat: Text.PlainText
                    elide: Text.ElideMiddle
                }

                QQC2.Button {
                    text: i18n("Quitar")
                    icon.name: "list-remove"
                    enabled: !page.busqueda.changing
                    onClicked: page.busqueda.removeFolder(fila.modelData)
                    Accessible.name: i18n("Quitar %1 de la búsqueda", fila.modelData)
                }
            }
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: page.lista && page.carpetas.length > 0
            wrapMode: Text.Wrap
            opacity: 0.8
            text: page.lectura()
        }

        QQC2.Button {
            visible: page.activada
            enabled: !page.busqueda.changing
            text: i18n("Añadir carpeta…")
            icon.name: "folder-new"
            onClicked: elegir.open()
        }

        QQC2.Button {
            Layout.topMargin: Kirigami.Units.largeSpacing
            visible: page.activada
            enabled: !page.busqueda.changing
            text: i18n("Desactivar la búsqueda y borrar su modelo")
            icon.name: "edit-delete"
            onClicked: page.busqueda.deactivate()
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: page.leido && !!page.modelo.atribucion
            wrapMode: Text.Wrap
            opacity: 0.8
            text: i18n("Créditos: %1", page.modelo.atribucion || "")
        }
    }
}
