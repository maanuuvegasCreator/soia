// Rutinas (f6-automatizaciones): lo que el asistente hace solo cada día, semana o mes. Se
// crean pidiéndoselo al asistente (con confirmación); aquí se ven y se quitan. Lo que ya
// hicieron está en el Historial, con «Deshacer».
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.ScrollablePage {
    id: page

    property var rutinas: []
    property string aviso: ""

    title: i18n("Rutinas")

    Component.onCompleted: client.requestRoutines()

    AgentClient {
        id: client

        onReplied: reply => {
            page.aviso = reply.error ? reply.respuesta : "";
            if (reply.rutinas !== undefined)
                page.rutinas = reply.rutinas;
            else if (!reply.error)
                client.requestRoutines(); // tras quitar una, se vuelve a leer
        }
        onFailed: message => page.aviso = message
    }

    header: Kirigami.InlineMessage {
        visible: page.aviso.length > 0
        type: Kirigami.MessageType.Error
        text: page.aviso
    }

    ListView {
        id: lista

        model: page.rutinas

        delegate: QQC2.ItemDelegate {
            id: fila

            required property var modelData

            width: ListView.view.width
            contentItem: RowLayout {
                spacing: Kirigami.Units.largeSpacing

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0

                    QQC2.Label {
                        Layout.fillWidth: true
                        text: fila.modelData.nombre
                        textFormat: Text.PlainText
                        font.bold: true
                        wrapMode: Text.Wrap
                    }
                    QQC2.Label {
                        Layout.fillWidth: true
                        text: i18n("%1. Próxima vez: %2", fila.modelData.cuando, Qt.formatDateTime(new Date(fila.modelData.proxima), Qt.DefaultLocaleShortDate))
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        opacity: 0.7
                    }
                }

                QQC2.Button {
                    text: i18n("Quitar")
                    icon.name: "edit-delete-remove"
                    enabled: !client.busy
                    Accessible.description: i18n("Quitar la rutina %1", fila.modelData.nombre)
                    onClicked: client.removeRoutine(fila.modelData.id)
                }
            }
        }

        Kirigami.PlaceholderMessage {
            anchors.centerIn: parent
            width: parent.width - Kirigami.Units.gridUnit * 4
            visible: lista.count === 0 && !client.busy
            icon.name: "view-calendar-tasks"
            text: i18n("No hay rutinas")
            explanation: i18n("Pídeme algo que se repita («cada viernes a las 18:00, limpia Descargas»): te pediré permiso y aparecerá aquí. Cada vez que se haga quedará en el Historial y lo podrás deshacer.")
        }
    }
}
