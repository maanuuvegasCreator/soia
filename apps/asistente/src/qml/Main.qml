// Ventana del Asistente SOIA (f2-app-chat). Muestra la conversación y envía al agente lo que
// escribe el usuario y los botones que pulsa (confirmar, no, deshacer). No ejecuta nada ni
// habla con la red (principios 2 y 3): todo cambio lo hace el agente tras la confirmación.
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

    // Cada mensaje: autor (usuario|asistente|propuesta|error), texto, detalle, y los ids para
    // los botones: propuesta (pendiente de confirmar) o entrada (se puede deshacer).
    function add(autor, texto, detalle, propuesta, entrada) {
        conversation.append({
            autor: autor,
            texto: texto,
            detalle: detalle || "",
            propuesta: propuesta || "",
            entrada: entrada || ""
        });
    }

    function send() {
        const text = input.text.trim();
        if (text.length === 0 || agent.busy)
            return;
        add("usuario", text);
        input.text = "";
        agent.ask(text);
    }

    function proposalText(pendiente) {
        let lines = [pendiente.resumen];
        for (const cambio of pendiente.cambios || [])
            lines.push("• " + cambio);
        return lines.join("\n");
    }

    function proposalDetail(pendiente) {
        let lines = [];
        if (pendiente.aviso)
            lines.push(i18n("Atención: %1", pendiente.aviso));
        if (pendiente.deshacer)
            lines.push(i18n("Cómo se deshace: %1", pendiente.deshacer));
        return lines.join("\n");
    }

    function addReply(reply) {
        if (reply.hecho) {
            const puede = reply.hecho.se_puede_deshacer;
            add("asistente", reply.respuesta, "", "", puede ? reply.hecho.id : "");
            return;
        }
        if (reply.deshecho) {
            add("asistente", reply.respuesta);
            return;
        }
        const acciones = reply.acciones || [];
        let detalle = "";
        if (acciones.length > 0)
            detalle = i18n("Ha consultado: %1", acciones.map(a => a.herramienta).join(", "));
        if (reply.error)
            detalle = (detalle ? detalle + "\n" : "") + i18n("Detalle: %1", reply.error);
        if (reply.pendiente) {
            add("propuesta", proposalText(reply.pendiente), proposalDetail(reply.pendiente), reply.pendiente.id);
            // Con teclado (o lector de pantalla) se llega a la propuesta sin ratón: Espacio la
            // confirma y Tab pasa a «No». Intro no confirma nada por accidente.
            Qt.callLater(focusLastMessage);
            return;
        }
        add(reply.error ? "error" : "asistente", reply.respuesta || "", detalle);
    }

    // El usuario ha contestado a una propuesta: se quitan los botones para no contestar dos veces.
    function answered(index) {
        conversation.setProperty(index, "propuesta", "");
        input.forceActiveFocus();
    }

    function focusLastMessage() {
        list.positionViewAtEnd();
        const item = list.itemAtIndex(conversation.count - 1);
        if (!item || !item.enfocar())
            input.forceActiveFocus();
    }

    // Sugerencias aprendidas del uso (f6-sugerencias-uso): las calcula el agente en local. Se
    // enseñan con la conversación vacía; «Crear rutina» solo trae la propuesta, que hay que
    // confirmar como cualquier otra.
    property var sugerencias: []
    property bool sugerenciasActivadas: true

    function acceptSuggestion(sugerencia) {
        if (agent.busy)
            return;
        sugerencias = sugerencias.filter(s => s.id !== sugerencia.id);
        add("usuario", i18n("Sí, crea la rutina «%1» (%2).", sugerencia.nombre, sugerencia.cuando));
        agent.acceptSuggestion(sugerencia.id);
    }

    function dismissSuggestion(sugerencia) {
        sugerencias = sugerencias.filter(s => s.id !== sugerencia.id);
        suggestionClient.dismissSuggestion(sugerencia.id);
        input.forceActiveFocus();
    }

    // Al abrir la ventana (también con Meta+I) se puede escribir directamente.
    Component.onCompleted: {
        suggestionClient.requestSuggestions();
        Qt.callLater(() => input.forceActiveFocus());
    }

    AgentClient {
        id: agent

        onReplied: reply => root.addReply(reply)
        onFailed: message => root.add("error", message)
        onBusyChanged: {
            if (!busy)
                input.forceActiveFocus();
        }
    }

    // Otro cliente para las sugerencias: no ocupa al de la conversación.
    AgentClient {
        id: suggestionClient

        onReplied: reply => {
            if (reply.sugerencias !== undefined) {
                root.sugerencias = reply.sugerencias;
                root.sugerenciasActivadas = reply.sugerencias_activadas;
            } else if (!reply.error) {
                suggestionClient.requestSuggestions(); // tras activar o descartar
            }
        }
    }

    ListModel {
        id: conversation
    }

    Component {
        id: historyPage

        Historial {}
    }

    Component {
        id: memoryPage

        Memoria {}
    }

    Component {
        id: routinesPage

        Rutinas {}
    }

    pageStack.initialPage: Kirigami.ScrollablePage {
        title: i18n("Asistente")

        actions: [
            Kirigami.Action {
                text: i18n("Historial")
                icon.name: "view-history"
                onTriggered: root.pageStack.push(historyPage)
            },
            Kirigami.Action {
                text: i18n("Lo que recuerdo")
                icon.name: "user-identity"
                onTriggered: root.pageStack.push(memoryPage)
            },
            Kirigami.Action {
                text: i18n("Rutinas")
                icon.name: "view-calendar-tasks"
                onTriggered: root.pageStack.push(routinesPage)
            },
            Kirigami.Action {
                text: i18n("Nueva conversación")
                icon.name: "edit-clear-history"
                enabled: conversation.count > 0 && !agent.busy
                onTriggered: {
                    conversation.clear();
                    suggestionClient.requestSuggestions();
                }
            },
            Kirigami.Action {
                text: i18n("Sugerencias según mi uso")
                icon.name: "games-hint"
                checkable: true
                checked: root.sugerenciasActivadas
                displayHint: Kirigami.DisplayHint.AlwaysHide
                tooltip: i18n("El asistente mira en tu historial lo que sueles hacer y te propone hacerlo solo. Se calcula en este equipo.")
                onTriggered: suggestionClient.setSuggestionsEnabled(checked)
            }
        ]

        ListView {
            id: list

            model: conversation
            spacing: Kirigami.Units.largeSpacing
            topMargin: Kirigami.Units.largeSpacing
            bottomMargin: Kirigami.Units.largeSpacing
            onCountChanged: Qt.callLater(list.positionViewAtEnd)
            // Con Tab, la lista pasa el foco a los botones del mensaje más reciente que los
            // tenga («Hacerlo» / «No» o «Deshacer»): sin esto no se llega a ellos sin ratón.
            onActiveFocusChanged: {
                if (!activeFocus)
                    return;
                // Con la conversación vacía, Tab lleva a la primera sugerencia.
                if (conversation.count === 0 && list.headerItem && suggestionCards.count > 0) {
                    suggestionCards.itemAt(0).enfocar();
                    return;
                }
                for (let i = conversation.count - 1; i >= 0; --i) {
                    const item = list.itemAtIndex(i);
                    if (item && item.enfocar()) {
                        list.positionViewAtIndex(i, ListView.Contain);
                        return;
                    }
                }
            }

            header: ColumnLayout {
                id: suggestionsBox

                width: list.width
                spacing: Kirigami.Units.smallSpacing
                visible: conversation.count === 0 && root.sugerencias.length > 0

                Repeater {
                    id: suggestionCards

                    model: conversation.count === 0 ? root.sugerencias : []

                    // Botones normales (no InlineMessage): se llega a los dos con Tab y se ve
                    // el foco, también con lector de pantalla.
                    delegate: QQC2.Frame {
                        id: sugerencia

                        required property var modelData
                        required property int index

                        function enfocar() {
                            crear.forceActiveFocus(Qt.TabFocusReason);
                        }

                        Layout.fillWidth: true
                        Layout.leftMargin: Kirigami.Units.largeSpacing
                        Layout.rightMargin: Kirigami.Units.largeSpacing
                        Accessible.role: Accessible.Grouping
                        Accessible.name: i18n("Sugerencia")
                        Accessible.description: sugerencia.modelData.texto
                        background: Rectangle {
                            radius: Kirigami.Units.cornerRadius
                            color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.12)
                            border.color: Kirigami.Theme.highlightColor
                        }

                        contentItem: ColumnLayout {
                            spacing: Kirigami.Units.smallSpacing

                            RowLayout {
                                spacing: Kirigami.Units.smallSpacing

                                Kirigami.Icon {
                                    source: "games-hint"
                                    implicitWidth: Kirigami.Units.iconSizes.smallMedium
                                    implicitHeight: Kirigami.Units.iconSizes.smallMedium
                                    Layout.alignment: Qt.AlignTop
                                }

                                QQC2.Label {
                                    Layout.fillWidth: true
                                    text: sugerencia.modelData.texto
                                    textFormat: Text.PlainText
                                    wrapMode: Text.Wrap
                                }
                            }

                            RowLayout {
                                Layout.alignment: Qt.AlignRight
                                spacing: Kirigami.Units.smallSpacing

                                QQC2.Button {
                                    id: crear

                                    text: i18n("Crear rutina")
                                    icon.name: "view-calendar-tasks"
                                    enabled: !agent.busy
                                    onClicked: root.acceptSuggestion(sugerencia.modelData)
                                }

                                QQC2.Button {
                                    text: i18n("No, gracias")
                                    icon.name: "dialog-cancel"
                                    onClicked: root.dismissSuggestion(sugerencia.modelData)
                                }
                            }
                        }
                    }
                }
            }

            delegate: Mensaje {
                width: ListView.view.width
                ocupado: agent.busy
                onConfirmar: {
                    const id = propuesta;
                    root.answered(index);
                    agent.confirm(id);
                }
                onRechazar: {
                    const id = propuesta;
                    root.answered(index);
                    agent.reject(id);
                }
                onDeshacer: {
                    const id = entrada;
                    conversation.setProperty(index, "entrada", "");
                    agent.undo(id);
                }
            }

            Kirigami.PlaceholderMessage {
                anchors.centerIn: parent
                width: parent.width - Kirigami.Units.gridUnit * 4
                visible: list.count === 0 && root.sugerencias.length === 0
                icon.name: "dialog-messages"
                text: i18n("Pregunta lo que quieras sobre tu equipo")
                explanation: i18n("Por ejemplo: «¿Por qué va lento?» o «¿Cuánto espacio me queda?». La IA funciona en este equipo: nada de lo que escribes sale de él. Si propone un cambio, no se hace hasta que lo confirmes, y se puede deshacer.")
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
                    onClicked: agent.busy ? agent.abort() : root.send()
                }
            }
        }
    }
}
