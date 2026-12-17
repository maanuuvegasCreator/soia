// Ventana del Asistente SOIA (f2-app-chat). Solo muestra y envía preguntas al agente:
// no ejecuta nada ni habla con la red (principios 2 y 3).
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.ApplicationWindow {
    id: root

    title: i18n("Asistente SOIA")
    width: Kirigami.Units.gridUnit * 32
    height: Kirigami.Units.gridUnit * 38
    minimumWidth: Kirigami.Units.gridUnit * 20
    minimumHeight: Kirigami.Units.gridUnit * 20

    function send() {
        const text = input.text.trim();
        if (text.length === 0 || agent.busy)
            return;
        conversation.append({ autor: "usuario", texto: text, detalle: "" });
        input.text = "";
        agent.ask(text);
    }

    function addReply(reply) {
        const acciones = reply.acciones || [];
        let detalle = "";
        if (acciones.length > 0)
            detalle = i18n("Ha consultado: %1", acciones.map(a => a.herramienta).join(", "));
        if (reply.error)
            detalle = (detalle ? detalle + "\n" : "") + i18n("Detalle: %1", reply.error);
        conversation.append({ autor: reply.error ? "error" : "asistente", texto: reply.respuesta || "", detalle: detalle });
        // Los cambios en el sistema llegan con la fase 4 (permisos, confirmar y deshacer).
        if (reply.pendiente)
            conversation.append({
                autor: "aviso",
                texto: i18n("Propone un cambio: %1. Esta versión todavía no aplica cambios; llegará con la confirmación y el deshacer.", reply.pendiente.resumen),
                detalle: ""
            });
    }

    AgentClient {
        id: agent

        onReplied: reply => root.addReply(reply)
        onFailed: message => conversation.append({ autor: "error", texto: message, detalle: "" })
        onBusyChanged: {
            if (!busy)
                input.forceActiveFocus();
        }
    }

    ListModel {
        id: conversation
    }

    pageStack.initialPage: Kirigami.ScrollablePage {
        title: i18n("Asistente")

        actions: [
            Kirigami.Action {
                text: i18n("Nueva conversación")
                icon.name: "edit-clear-history"
                enabled: conversation.count > 0 && !agent.busy
                onTriggered: conversation.clear()
            }
        ]

        ListView {
            id: list

            model: conversation
            spacing: Kirigami.Units.largeSpacing
            topMargin: Kirigami.Units.largeSpacing
            bottomMargin: Kirigami.Units.largeSpacing
            onCountChanged: Qt.callLater(list.positionViewAtEnd)

            delegate: Mensaje {
                width: ListView.view.width
            }

            Kirigami.PlaceholderMessage {
                anchors.centerIn: parent
                width: parent.width - Kirigami.Units.gridUnit * 4
                visible: list.count === 0
                icon.name: "dialog-messages"
                text: i18n("Pregunta lo que quieras sobre tu equipo")
                explanation: i18n("Por ejemplo: «¿Por qué va lento?» o «¿Cuánto espacio me queda?». La IA funciona en este equipo: nada de lo que escribes sale de él.")
            }
        }

        footer: QQC2.ToolBar {
            contentItem: RowLayout {
                spacing: Kirigami.Units.smallSpacing

                QQC2.TextField {
                    id: input

                    Layout.fillWidth: true
                    placeholderText: agent.busy ? i18n("Pensando…") : i18n("Escribe tu pregunta…")
                    enabled: !agent.busy
                    maximumLength: 4000
                    focus: true
                    onAccepted: root.send()
                    Accessible.name: i18n("Pregunta para el asistente")
                }

                QQC2.BusyIndicator {
                    running: agent.busy
                    visible: running
                    implicitWidth: input.implicitHeight
                    implicitHeight: input.implicitHeight
                }

                QQC2.Button {
                    text: agent.busy ? i18n("Cancelar") : i18n("Enviar")
                    icon.name: agent.busy ? "dialog-cancel" : "document-send"
                    enabled: agent.busy || input.text.trim().length > 0
                    onClicked: agent.busy ? agent.cancel() : root.send()
                }
            }
        }
    }
}
