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

    function ask(text) {
        chat.ask(text);
    }

    function send() {
        const text = input.text.trim();
        if (text.length === 0 || chat.ocupado)
            return;
        input.text = "";
        ask(text);
    }

    // Sigue aquí lo que se ha hablado en la barra rápida (soia-asistente --seguir).
    function resume(nombre) {
        root.pageStack.layers.clear();
        while (root.pageStack.depth > 1)
            root.pageStack.pop();
        chat.resume(nombre);
    }

    // Lo último que ha dicho la voz sobre el micrófono («No he oído nada»…); se borra solo.
    property string avisoVoz: ""

    function microphone() {
        if (voice.listening) {
            voice.cancelListening();
        } else if (voice.listenReady) {
            avisoVoz = "";
            voice.startListening();
        } else {
            // Sin escucha descargada: se enseña dónde activarla (decisión 51).
            root.pageStack.push(voicePage);
        }
    }

    function refreshCenter() {
        voice.refresh();
        search.refresh();
        updates.refresh();
        privacy.refresh();
    }

    // La bienvenida ocupa la ventana entera, encima de la conversación (f9-bienvenida).
    function showWelcome() {
        if (root.pageStack.layers.depth === 1)
            root.pageStack.layers.push(welcomePage);
    }

    function closeWelcome() {
        root.pageStack.layers.clear();
        while (root.pageStack.depth > 1)
            root.pageStack.pop();
        input.forceActiveFocus();
    }

    // El Centro de S.O.I.A. se abre desde el menú de inicio (f9-centro); por debajo queda la
    // conversación, con la flecha de volver.
    function showCenter() {
        root.pageStack.layers.clear();
        while (root.pageStack.depth > 1)
            root.pageStack.pop();
        root.pageStack.push(centerPage);
    }

    // Enseña lo que hay que comprobar, por turnos, y dice qué es; "" cuando no queda nada. Así la
    // construcción detecta un error en cualquier página (soia-asistente --comprobar).
    function checkPage(turno) {
        const paginas = [["Historial", historyPage], ["Rutinas", routinesPage], ["Lo que recuerdo", memoryPage], ["Voz", voicePage], ["Búsqueda", searchPage], ["Actualizaciones", updatesPage], ["Privacidad", privacyPage], ["Centro", centerPage]];
        root.pageStack.layers.clear();
        while (root.pageStack.depth > 1)
            root.pageStack.pop();
        if (turno === 0)
            return "Al empezar";
        if (turno === 1) {
            const cambio = id => ({id: id, resumen: "Un cambio.", cambios: [], deshacer: "Se deshace."});
            chat.addReply({hecho: {id: "h", se_puede_deshacer: true}, respuesta: "Hecho."});
            chat.addReply({respuesta: "**Hola**", recordar: {id: "r", argumentos: {preferencia: "Es profesora."}}});
            chat.addReply({pendientes: [cambio("a"), cambio("b")]});
            chat.addReply({respuesta: "No se ha podido.", error: "detalle"});
            return "Conversación";
        }
        if (turno < paginas.length + 2) {
            root.pageStack.push(paginas[turno - 2][1]);
            return paginas[turno - 2][0];
        }
        showWelcome();
        const bienvenida = root.pageStack.layers.currentItem;
        const paso = turno - paginas.length - 2;
        if (paso >= bienvenida.pasos)
            return "";
        bienvenida.paso = paso;
        return "Bienvenida " + (paso + 1);
    }

    // Sugerencias aprendidas del uso (f6-sugerencias-uso): las calcula el agente en local. Se
    // enseñan con la conversación vacía; «Crear rutina» solo trae la propuesta, que hay que
    // confirmar como cualquier otra.
    property var sugerencias: []
    property bool sugerenciasActivadas: true

    function acceptSuggestion(sugerencia) {
        if (chat.ocupado)
            return;
        sugerencias = sugerencias.filter(s => s.id !== sugerencia.id);
        chat.accept(sugerencia.id, i18n("Sí, crea la rutina «%1» (%2).", sugerencia.nombre, sugerencia.cuando));
    }

    function dismissSuggestion(sugerencia) {
        sugerencias = sugerencias.filter(s => s.id !== sugerencia.id);
        suggestionClient.dismissSuggestion(sugerencia.id);
        input.forceActiveFocus();
    }

    // Al abrir la ventana (también con Meta+I) se puede escribir directamente.
    Component.onCompleted: {
        preparer.prepare();
        suggestionClient.requestSuggestions();
        voice.refresh();
        readiness.refresh();
        Qt.callLater(() => input.forceActiveFocus());
    }

    // Solo para avisar de que se va a usar la IA; su respuesta no se enseña.
    AgentClient {
        id: preparer
    }

    // Cuánto falta para poder usar la IA en un equipo recién instalado (f9-bienvenida), y su
    // interruptor (f9-centro).
    PreparationControl {
        id: readiness

        property bool eraPendiente: false

        // Al terminar la descarga, el agente se entera sin esperar a la primera pregunta.
        onChanged: {
            if (eraPendiente && !pending)
                preparer.prepare();
            eraPendiente = pending;
        }
        onNotice: root.refreshCenter()
    }

    Component {
        id: welcomePage

        Bienvenida {
            preparacion: readiness
            voz: voice
            busqueda: search
            ocupado: chat.ocupado
            onTerminada: root.closeWelcome()
            onPedida: texto => {
                root.closeWelcome();
                root.ask(texto);
            }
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

    // Voz (decisión 51): micrófono, leer en voz alta y la página para activarla.
    VoiceControl {
        id: voice

        // Lo dicho va al cuadro de texto: la persona lo revisa y lo envía (no se envía solo).
        onHeard: text => {
            input.text = text;
            input.forceActiveFocus();
        }
        onNotice: message => root.avisoVoz = message
    }

    Timer {
        interval: 8000
        running: root.avisoVoz.length > 0
        onTriggered: root.avisoVoz = ""
    }

    // Esc para de escuchar o de leer en voz alta, esté donde esté el foco.
    Shortcut {
        sequences: [StandardKey.Cancel]
        enabled: voice.listening || voice.speaking
        onActivated: {
            voice.cancelListening();
            voice.stopSpeaking();
            input.forceActiveFocus();
        }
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
        id: voicePage

        Voz {
            voz: voice
        }
    }

    // Búsqueda de documentos (decisión 56): activarla y elegir sus carpetas.
    SearchControl {
        id: search
    }

    Component {
        id: searchPage

        Busqueda {
            busqueda: search
        }
    }

    // Versiones del sistema (decisión 66): ver cuál hay y volver a la anterior.
    UpdateControl {
        id: updates
    }

    Component {
        id: updatesPage

        Actualizaciones {
            versiones: updates
        }
    }

    // Quién usa la red y si la IA sigue aislada (decisión 71).
    PrivacyControl {
        id: privacy
    }

    Component {
        id: privacyPage

        Privacidad {
            privacidad: privacy
        }
    }

    // Cómo está algo que se activa: «Activada», «Descargando…»… o nada si aún no se sabe.
    function optionalState(status, posible, lista) {
        if (status.activada === undefined)
            return "";
        if (!posible)
            return i18n("No cabe en este equipo");
        if (status.activada !== true)
            return i18n("Sin activar");
        if (lista)
            return i18n("Activada");
        return status.red_medida === true ? i18n("Esperando otra red") : i18n("Descargando…");
    }

    function voiceState() {
        const status = voice.status;
        const posible = !!(status.voz && status.voz.nivel) || !!(status.escucha && status.escucha.nivel);
        const listo = parte => !parte || !parte.nivel || parte.instalada === true;
        return optionalState(status, posible, listo(status.voz) && listo(status.escucha));
    }

    function searchState() {
        const modelo = search.status.busqueda || {};
        const indice = search.status.indice;
        const estado = optionalState(search.status, !!modelo.nivel, modelo.instalada === true);
        // Activada pero sin carpetas no busca en ningún sitio: es lo que hay que saber.
        return modelo.instalada === true && search.status.activada === true && indice && indice.carpetas.length === 0 ? i18n("Falta elegir carpetas") : estado;
    }

    function privacyState() {
        const piezas = privacy.status.ia || [];
        if (piezas.some(p => p.aislada === false))
            return i18n("Hay algo que mirar");
        return piezas.length > 0 && piezas.every(p => p.aislada === true) ? i18n("La IA no tiene internet") : "";
    }

    function updatesState() {
        const status = updates.status;
        if (status.cambia === true)
            return i18n("Cambia al reiniciar");
        if (status.preparada)
            return i18n("Hay una nueva: reinicia");
        return (status.pausa_hasta || 0) > 0 ? i18n("En pausa") : "";
    }

    Component {
        id: centerPage

        Centro {
            ia: readiness
            apartados: [
                {
                    titulo: i18n("Privacidad"),
                    explicacion: i18n("Quién usa la red ahora mismo y qué hace el equipo solo"),
                    icono: "security-high-symbolic",
                    estado: () => root.privacyState(),
                    pagina: privacyPage
                },
                {
                    titulo: i18n("Actualizaciones"),
                    explicacion: i18n("Qué versión tienes y cómo volver a la anterior"),
                    icono: "system-software-update",
                    estado: () => root.updatesState(),
                    pagina: updatesPage
                },
                {
                    titulo: i18n("Voz"),
                    explicacion: i18n("Hablarle al asistente y oír sus respuestas"),
                    icono: "audio-speakers-symbolic",
                    estado: () => root.voiceState(),
                    pagina: voicePage
                },
                {
                    titulo: i18n("Búsqueda"),
                    explicacion: i18n("Buscar en tus documentos y elegir en qué carpetas"),
                    icono: "search",
                    estado: () => root.searchState(),
                    pagina: searchPage
                },
                {
                    titulo: i18n("Lo que recuerdo"),
                    explicacion: i18n("Lo que el asistente sabe de ti: verlo y borrarlo"),
                    icono: "user-identity",
                    pagina: memoryPage
                },
                {
                    titulo: i18n("Bienvenida"),
                    explicacion: i18n("Volver a ver lo que puede hacer el asistente"),
                    icono: "help-about-symbolic",
                    accion: () => root.showWelcome()
                }
            ]
            onAbrir: pagina => root.pageStack.push(pagina)

            // Al encender o apagar la IA cambia también lo demás. En el arranque se piden todos.
            Component.onCompleted: root.refreshCenter()
        }
    }

    Component {
        id: routinesPage

        Rutinas {
            sugerenciasActivadas: root.sugerenciasActivadas
            onSugerenciasCambiadas: activadas => {
                root.sugerenciasActivadas = activadas;
                suggestionClient.setSuggestionsEnabled(activadas);
            }
        }
    }

    // Atajo de «Nueva conversación», con el foco en cualquier parte de la ventana.
    Shortcut {
        sequences: [StandardKey.New]
        enabled: newConversationAction.enabled
        onActivated: newConversationAction.trigger()
    }

    pageStack.initialPage: Kirigami.ScrollablePage {
        title: i18n("Asistente")

        // Todas las acciones se quedan siempre en la barra (KeepVisible: si no caben, solo con
        // el icono). El menú de desbordamiento (⋮) de Kirigami no responde a las flechas ni a
        // Intro (f2-menu-teclado; bugs.kde.org 453591 y 464160), así que no se usa.
        actions: [
            Kirigami.Action {
                id: newConversationAction

                text: i18n("Nueva conversación")
                icon.name: "edit-clear-history"
                displayHint: Kirigami.DisplayHint.KeepVisible
                tooltip: i18n("Empezar de cero (Ctrl+N). Lo que recuerdo se mantiene.")
                enabled: !chat.vacia && !chat.ocupado
                onTriggered: {
                    chat.clear();
                    suggestionClient.requestSuggestions();
                    input.forceActiveFocus();
                }
            },
            Kirigami.Action {
                text: i18n("Historial")
                icon.name: "view-history"
                displayHint: Kirigami.DisplayHint.KeepVisible
                tooltip: i18n("Lo que ha cambiado el asistente, y deshacerlo")
                onTriggered: root.pageStack.push(historyPage)
            },
            Kirigami.Action {
                text: i18n("Rutinas")
                icon.name: "view-calendar-tasks"
                displayHint: Kirigami.DisplayHint.KeepVisible
                tooltip: i18n("Lo que se hace solo y los recordatorios")
                onTriggered: root.pageStack.push(routinesPage)
            },
            Kirigami.Action {
                text: i18n("Centro")
                icon.name: "settings-configure"
                displayHint: Kirigami.DisplayHint.KeepVisible
                tooltip: i18n("Centro de S.O.I.A.: encender o apagar la IA, privacidad, actualizaciones, voz y búsqueda")
                onTriggered: root.pageStack.push(centerPage)
            }
        ]

        Conversacion {
            id: chat

            enVozAlta: voice.readAloud && voice.speechReady
            onTerminado: input.forceActiveFocus()
            onContestado: texto => {
                if (voice.readAloud)
                    voice.speak(texto);
            }

            header: ColumnLayout {
                id: suggestionsBox

                function enfocar() {
                    examples.enfocar();
                }

                width: chat.width
                spacing: Kirigami.Units.smallSpacing
                visible: chat.vacia

                Preparacion {
                    Layout.fillWidth: true
                    Layout.maximumWidth: Kirigami.Units.gridUnit * 40
                    Layout.alignment: Qt.AlignHCenter
                    Layout.margins: Kirigami.Units.gridUnit
                    visible: chat.vacia && readiness.pending
                    preparacion: readiness
                }

                Ejemplos {
                    id: examples

                    visible: chat.vacia
                    Layout.fillWidth: true
                    Layout.maximumWidth: Kirigami.Units.gridUnit * 40
                    Layout.alignment: Qt.AlignHCenter
                    // Centrados en el hueco cuando no hay nada más que enseñar.
                    Layout.topMargin: Math.max(Kirigami.Units.gridUnit, root.sugerencias.length > 0 || readiness.pending ? 0 : (chat.height - implicitHeight) / 3)
                    Layout.bottomMargin: Kirigami.Units.gridUnit
                    Layout.leftMargin: Kirigami.Units.gridUnit
                    Layout.rightMargin: Kirigami.Units.gridUnit
                    ocupado: chat.ocupado || readiness.pending
                    onElegido: texto => root.ask(texto)
                }

                Repeater {
                    id: suggestionCards

                    model: chat.vacia ? root.sugerencias : []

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
                            color: Qt.rgba(Kirigami.Theme.focusColor.r, Kirigami.Theme.focusColor.g, Kirigami.Theme.focusColor.b, 0.12)
                            border.color: Kirigami.Theme.focusColor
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
                                    enabled: !chat.ocupado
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

        }

        header: Kirigami.InlineMessage {
            visible: chat.lenta
            type: Kirigami.MessageType.Information
            text: i18n("Sigue pensando. Si llevabas un rato sin usarla, la IA se está cargando: en un equipo modesto puede tardar unos minutos. Puedes cancelar cuando quieras.")
        }

        footer: QQC2.ToolBar {
            padding: Kirigami.Units.largeSpacing
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.smallSpacing

                // Mientras graba se ve siempre (y lo anuncia el lector de pantalla).
                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: voice.listening || voice.speaking || root.avisoVoz.length > 0
                    type: voice.listening ? Kirigami.MessageType.Positive : Kirigami.MessageType.Information
                    icon.source: voice.listening ? "audio-input-microphone" : "audio-speakers-symbolic"
                    text: voice.listening ? i18n("%1 (Esc para cancelar)", voice.listenState) : voice.speaking ? i18n("Leyendo la respuesta en voz alta (Esc para parar).") : root.avisoVoz
                    Accessible.role: Accessible.AlertMessage
                    actions: [
                        Kirigami.Action {
                            visible: voice.listening || voice.speaking
                            text: voice.listening ? i18n("Cancelar") : i18n("Parar")
                            icon.name: "dialog-cancel"
                            onTriggered: {
                                voice.cancelListening();
                                voice.stopSpeaking();
                                input.forceActiveFocus();
                            }
                        }
                    ]
                }

                RowLayout {
                    spacing: Kirigami.Units.smallSpacing

                    QQC2.TextField {
                        id: input

                        Layout.fillWidth: true
                        placeholderText: chat.ocupado && chat.preguntando ? i18n("Pensando…") : i18n("Escribe tu pregunta…")
                        // Mientras piensa se puede ir escribiendo. Desactivarlo se llevaría el foco.
                        maximumLength: 4000
                        focus: true
                        onAccepted: root.send()
                        Keys.onPressed: event => chat.moveWithKeys(event)
                        // La ventana puede llevar un rato abierta y la IA, descargada: se carga
                        // ya, mientras se escribe la pregunta.
                        onTextEdited: {
                            if (text.length === 1)
                                preparer.prepare();
                        }
                        Accessible.name: i18n("Pregunta para el asistente")
                    }

                    QQC2.ToolButton {
                        icon.name: voice.listening ? "media-record" : "audio-input-microphone"
                        display: QQC2.AbstractButton.IconOnly
                        text: voice.listening ? i18n("Dejar de escuchar") : voice.listenReady ? i18n("Hablar en vez de escribir") : i18n("Activar la voz para poder hablar")
                        enabled: !chat.ocupado && !voice.changing
                        highlighted: voice.listening
                        onClicked: root.microphone()
                        QQC2.ToolTip.text: text
                        QQC2.ToolTip.visible: hovered || visualFocus
                        QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                        Accessible.name: text
                    }

                    QQC2.Button {
                        text: chat.ocupado ? i18n("Cancelar") : i18n("Enviar")
                        icon.name: chat.ocupado ? "dialog-cancel" : "document-send"
                        enabled: chat.ocupado || input.text.trim().length > 0
                        onClicked: chat.ocupado ? chat.cancel() : root.send()
                    }
                }
            }
        }
    }
}
