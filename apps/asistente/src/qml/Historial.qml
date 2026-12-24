// Historial de acciones del asistente (f4-historial): qué ha cambiado, cuándo y si se puede
// deshacer. Vive solo en este equipo (~/.local/state/soia/historial.json) y se puede borrar.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.ScrollablePage {
    id: page

    property var entradas: []
    property string aviso: ""

    title: i18n("Historial de acciones")

    function estadoTexto(estado) {
        switch (estado) {
        case "hecho":
            return i18n("Hecho");
        case "deshecho":
            return i18n("Deshecho");
        case "fallo":
            return i18n("Falló");
        default:
            return i18n("A medias");
        }
    }

    Component.onCompleted: client.requestHistory()

    actions: [
        Kirigami.Action {
            text: i18n("Actualizar")
            icon.name: "view-refresh"
            enabled: !client.busy
            onTriggered: client.requestHistory()
        },
        Kirigami.Action {
            text: i18n("Borrar historial")
            icon.name: "edit-delete"
            enabled: !client.busy && page.entradas.length > 0
            onTriggered: borrar.open()
        }
    ]

    AgentClient {
        id: client

        onReplied: reply => {
            page.aviso = reply.error ? reply.respuesta : "";
            if (reply.historial !== undefined)
                page.entradas = reply.historial;
            else if (!reply.error)
                client.requestHistory(); // tras deshacer o borrar, se vuelve a leer
        }
        onFailed: message => page.aviso = message
    }

    Kirigami.PromptDialog {
        id: borrar

        title: i18n("¿Borrar el historial?")
        subtitle: i18n("Se olvidan todas las acciones anotadas y ya no se podrán deshacer desde aquí. Los cambios hechos no se deshacen.")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        onAccepted: client.clearHistory()
    }

    header: Kirigami.InlineMessage {
        visible: page.aviso.length > 0
        type: Kirigami.MessageType.Error
        text: page.aviso
    }

    ListView {
        id: lista

        model: page.entradas
        // Se recorre con ↑ y ↓; con Tab se llega a los botones de cada una.
        activeFocusOnTab: true
        Accessible.role: Accessible.List
        Accessible.name: page.title

        delegate: QQC2.ItemDelegate {
            id: fila

            required property var modelData

            width: ListView.view.width
            highlighted: activeFocus
            Accessible.name: fila.modelData.resumen
            Accessible.description: detalle.text
            contentItem: RowLayout {
                spacing: Kirigami.Units.largeSpacing

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0

                    QQC2.Label {
                        Layout.fillWidth: true
                        text: fila.modelData.resumen
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                    }
                    QQC2.Label {
                        id: detalle

                        Layout.fillWidth: true
                        text: i18n("%1 · %2 · %3", new Date(fila.modelData.fecha).toLocaleString(Qt.locale(), Locale.ShortFormat), page.estadoTexto(fila.modelData.estado), fila.modelData.herramienta)
                        font: Kirigami.Theme.smallFont
                        opacity: 0.75
                        wrapMode: Text.Wrap
                    }
                }

                QQC2.Button {
                    visible: fila.modelData.se_puede_deshacer && fila.modelData.estado !== "deshecho"
                    Accessible.description: fila.modelData.resumen
                    text: i18n("Deshacer")
                    icon.name: "edit-undo"
                    enabled: !client.busy
                    onClicked: client.undo(fila.modelData.id)
                }
            }
        }

        Kirigami.PlaceholderMessage {
            anchors.centerIn: parent
            width: parent.width - Kirigami.Units.gridUnit * 4
            visible: lista.count === 0 && !client.busy
            icon.name: "view-history"
            text: i18n("Todavía no hay acciones")
            explanation: i18n("Aquí aparecerá cada cambio que haga el asistente, con la opción de deshacerlo. Este historial no sale nunca del equipo.")
        }
    }
}
