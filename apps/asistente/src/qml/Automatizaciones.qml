// Automatizaciones del asistente (f6-automatizaciones). Rutinas locales que solo usan
// herramientas del catálogo cerrado; cada ejecución queda en el Historial y se puede deshacer.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.ScrollablePage {
    id: page

    property var rutinas: []
    property string aviso: ""
    property string info: ""

    title: i18n("Automatizaciones")

    Component.onCompleted: client.requestAutomations()

    actions: [
        Kirigami.Action {
            text: i18n("Actualizar")
            icon.name: "view-refresh"
            enabled: !client.busy
            onTriggered: client.requestAutomations()
        },
        Kirigami.Action {
            text: i18n("Borrar todas")
            icon.name: "edit-delete"
            enabled: !client.busy && page.rutinas.length > 0
            onTriggered: borrarTodas.open()
        }
    ]

    AgentClient {
        id: client

        onReplied: reply => {
            page.aviso = reply.error ? reply.respuesta : "";
            if (reply.automatizaciones !== undefined) {
                page.rutinas = reply.automatizaciones;
            } else if (!reply.error) {
                if (reply.hecho)
                    page.info = reply.respuesta;
                client.requestAutomations();
            }
        }
        onFailed: message => page.aviso = message
    }

    Kirigami.PromptDialog {
        id: borrarTodas

        title: i18n("¿Borrar todas las automatizaciones?")
        subtitle: i18n("Se eliminarán todas tus rutinas guardadas. No se puede deshacer.")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        onAccepted: client.clearAutomations()
    }

    header: ColumnLayout {
        spacing: 0

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.aviso.length > 0
            type: Kirigami.MessageType.Error
            text: page.aviso
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.info.length > 0 && page.aviso.length === 0
            type: Kirigami.MessageType.Positive
            text: page.info
            showCloseButton: true
            onVisibleChanged: {
                if (!visible)
                    page.info = "";
            }
        }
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
                    spacing: Kirigami.Units.smallSpacing / 2

                    QQC2.Label {
                        Layout.fillWidth: true
                        text: fila.modelData.nombre
                        font.bold: true
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                    }

                    QQC2.Label {
                        Layout.fillWidth: true
                        text: i18n("%1 · %2", fila.modelData.cuando, fila.modelData.herramienta)
                        opacity: 0.75
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                    }

                    QQC2.Label {
                        Layout.fillWidth: true
                        visible: Boolean(fila.modelData.ultimo_error || fila.modelData.ultimo_resultado)
                        text: fila.modelData.ultimo_error
                            ? i18n("Último error: %1", fila.modelData.ultimo_error)
                            : i18n("Última ejecución: %1", fila.modelData.ultimo_resultado)
                        opacity: 0.65
                        font: Kirigami.Theme.smallFont
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                    }
                }

                QQC2.Switch {
                    checked: Boolean(fila.modelData.activa)
                    enabled: !client.busy
                    Accessible.name: i18n("Activar o pausar %1", fila.modelData.nombre)
                    onToggled: {
                        if (checked)
                            client.enableAutomation(fila.modelData.id);
                        else
                            client.pauseAutomation(fila.modelData.id);
                    }
                }

                QQC2.Button {
                    text: i18n("Ejecutar")
                    icon.name: "media-playback-start"
                    enabled: !client.busy
                    onClicked: client.runAutomation(fila.modelData.id)
                }

                QQC2.Button {
                    text: i18n("Borrar")
                    icon.name: "edit-delete-remove"
                    enabled: !client.busy
                    onClicked: client.deleteAutomation(fila.modelData.id)
                }
            }
        }

        Kirigami.PlaceholderMessage {
            anchors.centerIn: parent
            width: parent.width - Kirigami.Units.gridUnit * 4
            visible: lista.count === 0 && !client.busy
            icon.name: "chronometer"
            text: i18n("No tienes automatizaciones todavía")
            explanation: i18n("Pide al asistente una rutina (por ejemplo: «todos los días a las 21:00 pon el tema oscuro»). Solo se guarda si la confirmas y cada ejecución aparece en el Historial para poder deshacerla.")
        }
    }
}
