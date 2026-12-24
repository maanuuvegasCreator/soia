// Lo que el asistente recuerda de la persona (f4-memoria-preferencias, decisión 33). Solo se
// guarda lo que la persona confirma; vive solo en este equipo y aquí se ve y se borra entero.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.ScrollablePage {
    id: page

    property var cosas: []
    property bool ofrecer: true
    property string aviso: ""

    title: i18n("Lo que recuerdo")

    Component.onCompleted: client.requestMemory()

    actions: [
        Kirigami.Action {
            text: i18n("Olvidarlo todo")
            icon.name: "edit-delete"
            enabled: !client.busy && page.cosas.length > 0
            onTriggered: olvidarTodo.open()
        }
    ]

    AgentClient {
        id: client

        onReplied: reply => {
            page.aviso = reply.error ? reply.respuesta : "";
            if (reply.memoria !== undefined) {
                page.cosas = reply.memoria;
                page.ofrecer = reply.ofrecer_recordar !== false;
            } else if (!reply.error) {
                client.requestMemory(); // tras olvidar o cambiar el ajuste, se vuelve a leer
            }
        }
        onFailed: message => page.aviso = message
    }

    Kirigami.PromptDialog {
        id: olvidarTodo

        title: i18n("¿Olvidarlo todo?")
        subtitle: i18n("El asistente dejará de tener en cuenta todo lo que te ha recordado. No se puede deshacer.")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        onAccepted: client.clearMemory()
    }

    header: ColumnLayout {
        spacing: 0

        QQC2.Switch {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.smallSpacing
            text: i18n("Ofrecerme recordar lo que cuente de mí")
            checked: page.ofrecer
            enabled: !client.busy
            Accessible.description: i18n("Si dices «soy profesora» al pedir algo, te preguntará si quieres que lo recuerde. Nada se guarda sin tu permiso.")
            onToggled: {
                client.setOffersMemories(checked);
                checked = Qt.binding(() => page.ofrecer);
            }

            QQC2.ToolTip.text: Accessible.description
            QQC2.ToolTip.visible: hovered || visualFocus
            QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.aviso.length > 0
            type: Kirigami.MessageType.Error
            text: page.aviso
        }
    }

    ListView {
        id: lista

        model: page.cosas
        // Se recorre con ↑ y ↓; con Tab se llega a los botones de cada una.
        activeFocusOnTab: true
        Accessible.role: Accessible.List
        Accessible.name: page.title

        delegate: QQC2.ItemDelegate {
            id: fila

            required property var modelData

            width: ListView.view.width
            highlighted: activeFocus
            Accessible.name: fila.modelData.texto
            contentItem: RowLayout {
                spacing: Kirigami.Units.largeSpacing

                QQC2.Label {
                    Layout.fillWidth: true
                    text: fila.modelData.texto
                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap
                }

                QQC2.Button {
                    text: i18n("Olvidar")
                    Accessible.description: fila.modelData.texto
                    icon.name: "edit-delete-remove"
                    enabled: !client.busy
                    onClicked: client.forget(fila.modelData.id)
                }
            }
        }

        Kirigami.PlaceholderMessage {
            anchors.centerIn: parent
            width: parent.width - Kirigami.Units.gridUnit * 4
            visible: lista.count === 0 && !client.busy
            icon.name: "user-identity"
            text: i18n("No recuerdo nada de ti todavía")
            explanation: i18n("Lo que me pidas recordar («recuerda que prefiero respuestas cortas») aparecerá aquí, siempre con tu permiso. Nunca sale de este equipo y lo puedes olvidar cuando quieras.")
        }
    }
}
