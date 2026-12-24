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
    // los botones: propuesta (pendiente de confirmar) o entrada (se puede deshacer). Si son
    // varios cambios, los ids van separados por espacios, como los espera el agente.
    function add(autor, texto, detalle, propuesta, entrada) {
        const mensaje = {
            autor: autor,
            texto: texto,
            detalle: detalle || "",
            propuesta: propuesta || "",
            entrada: entrada || ""
        };
        if (enCurso >= 0) {
            // La respuesta definitiva ocupa el sitio de la que se estaba escribiendo.
            conversation.set(enCurso, mensaje);
            enCurso = -1;
        } else {
            conversation.append(mensaje);
        }
    }

    // La respuesta se ve según se escribe (decisión 58): su lugar en la conversación, o -1.
    property int enCurso: -1
    // Qué está haciendo mientras no hay texto («Medir el espacio libre de los discos…») y,
    // en cuanto lo sabe, los datos: no hay que esperar a que la IA los redacte.
    property string estado: ""
    // Hay una respuesta en pantalla: la pregunta siguiente puede referirse a ella.
    property bool siguiendo: false
    // Lo que se está esperando es una respuesta (y no un cambio ya confirmado).
    property bool preguntando: false

    function showWriting(texto) {
        if (enCurso >= 0) {
            conversation.setProperty(enCurso, "texto", texto);
        } else {
            add("asistente", texto);
            enCurso = conversation.count - 1;
        }
    }

    function cancel() {
        const escrito = enCurso >= 0 ? conversation.get(enCurso).texto : "";
        agent.abort();
        if (preguntando)
            add("asistente", escrito || i18n("De acuerdo, lo dejo."), escrito ? i18n("Respuesta cancelada.") : "");
        else
            add("asistente", i18n("Dejo de esperar, pero lo que ya estaba en marcha puede terminar de hacerse. Míralo en el Historial."));
    }

    function send() {
        const text = input.text.trim();
        if (text.length === 0 || agent.busy)
            return;
        input.text = "";
        ask(text);
    }

    function ask(text) {
        add("usuario", text);
        preguntando = true;
        agent.ask(text, siguiendo);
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

    // Los cambios de cada propuesta que lleva varios, por si se piden de uno en uno, y los ids
    // de los que ya se han pedido así.
    property var grupos: ({})
    property var separados: []

    function addProposal(pendiente, despues) {
        const detalle = [proposalDetail(pendiente), afterwards(despues)].filter(l => l);
        add("propuesta", proposalText(pendiente), detalle.join("\n"), pendiente.id);
    }

    // Lo que se hará al contestar: abrir un programa antes taparía la pregunta.
    function afterwards(despues) {
        return despues ? i18n("Cuando contestes: %1", despues) : "";
    }

    function addProposals(pendientes, despues) {
        const ids = pendientes.map(p => p.id).join(" ");
        grupos[ids] = pendientes;
        const avisos = pendientes.filter(p => p.aviso).map(p => i18n("Atención: %1", p.aviso));
        const detalle = [...avisos, i18n("Cada uno se puede deshacer después, junto con los demás o por separado."), afterwards(despues)].filter(l => l);
        add("propuesta", pendientes.map(proposalText).join("\n\n"), detalle.join("\n"), ids);
    }

    function addReply(reply) {
        if (preguntando && !reply.error)
            siguiendo = true;
        if (reply.hecho) {
            const puede = reply.hecho.se_puede_deshacer;
            add("asistente", reply.respuesta, "", "", puede ? reply.hecho.id : "");
            return;
        }
        if (reply.hechos) {
            const deshacibles = reply.hechos.filter(h => h.se_puede_deshacer).map(h => h.id);
            add(reply.hechos.length > 0 ? "asistente" : "error", reply.respuesta, "", "", deshacibles.join(" "));
            return;
        }
        if (reply.deshecho || reply.deshechos) {
            add("asistente", reply.respuesta);
            return;
        }
        const acciones = reply.acciones || [];
        let detalle = "";
        if (acciones.length > 0)
            detalle = i18n("Consultas: %1", acciones.map(a => a.resumen || a.herramienta).join(" "));
        if (reply.error)
            detalle = (detalle ? detalle + "\n" : "") + i18n("Detalle: %1", reply.error);
        const varios = reply.pendientes || [];
        if (reply.pendiente || varios.length > 0) {
            // Lo que ya está contestado de la misma petición («abre Firefox y baja el volumen»).
            if (reply.contado)
                add("asistente", reply.contado, detalle);
            if (reply.pendiente)
                addProposal(reply.pendiente, reply.despues);
            else
                addProposals(varios, reply.despues);
            // Con teclado (o lector de pantalla) se llega a la propuesta sin ratón: Espacio la
            // confirma y Tab pasa a «No». Intro no confirma nada por accidente.
            Qt.callLater(focusLastMessage);
            return;
        }
        add(reply.error ? "error" : "asistente", reply.respuesta || "", detalle);
        if (!reply.error && voice.readAloud)
            voice.speak(reply.respuesta || "");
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

    // Crea todas las páginas, una detrás de otra: así la construcción detecta un error en
    // cualquiera de ellas (soia-asistente --comprobar).
    function checkPages() {
        for (const pagina of [historyPage, routinesPage, memoryPage, voicePage, searchPage, updatesPage, privacyPage, centerPage]) {
            root.pageStack.push(pagina);
            root.pageStack.pop();
        }
        showCenter();
        showWelcome();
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

    // De uno en uno: el foco va al primero que falte por contestar, y al contestarlo, al siguiente.
    function focusNextProposal() {
        for (let i = 0; i < conversation.count; ++i) {
            if (separados.includes(conversation.get(i).propuesta)) {
                list.positionViewAtIndex(i, ListView.Contain);
                const item = list.itemAtIndex(i);
                return item !== null && item.enfocar();
            }
        }
        return false;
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
        preguntando = false;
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
            ocupado: agent.busy
            onTerminada: root.closeWelcome()
            onPedida: texto => {
                root.closeWelcome();
                root.ask(texto);
            }
        }
    }

    AgentClient {
        id: agent

        onWriting: text => root.showWriting(text)
        onConsulting: summary => root.estado = summary.replace(/\.$/, "") + "…"
        onConsulted: data => root.estado = data
        onReplied: reply => root.addReply(reply)
        onFailed: message => root.add("error", message)
        onBusyChanged: {
            root.estado = "";
            if (!busy) {
                slowTimer.slow = false;
                input.forceActiveFocus();
                Qt.callLater(root.focusNextProposal);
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

    // En un equipo lento, la primera pregunta tras un rato sin uso carga la IA y tarda
    // minutos (decisión 50): a los 20 s se dice para que no parezca colgada.
    Timer {
        id: slowTimer

        property bool slow: false

        interval: 20000
        running: agent.busy && root.enCurso < 0
        // Al dispararse, el Timer se para solo: el aviso se quita al acabar (onBusyChanged).
        onTriggered: slow = agent.busy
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
                enabled: conversation.count > 0 && !agent.busy
                onTriggered: {
                    conversation.clear();
                    root.siguiendo = false;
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

        ListView {
            id: list

            model: conversation
            spacing: Kirigami.Units.largeSpacing
            topMargin: Kirigami.Units.largeSpacing
            bottomMargin: Kirigami.Units.largeSpacing
            onCountChanged: {
                alFinal = true;
                Qt.callLater(list.positionViewAtEnd);
            }

            // Mientras se escribe la respuesta, la vista la sigue; si la persona sube a leer
            // otra cosa, se queda donde está.
            property bool alFinal: true

            onMovementEnded: alFinal = atYEnd
            onContentHeightChanged: {
                if (alFinal)
                    Qt.callLater(list.positionViewAtEnd);
            }

            footer: RowLayout {
                width: list.width
                height: visible ? implicitHeight + Kirigami.Units.largeSpacing : 0
                visible: agent.busy && root.enCurso < 0
                spacing: Kirigami.Units.smallSpacing

                QQC2.BusyIndicator {
                    running: parent.visible
                    Layout.alignment: Qt.AlignTop
                    Layout.leftMargin: Kirigami.Units.largeSpacing
                    implicitWidth: Kirigami.Units.iconSizes.medium
                    implicitHeight: Kirigami.Units.iconSizes.medium
                }

                QQC2.Label {
                    Layout.fillWidth: true
                    Layout.rightMargin: Kirigami.Units.largeSpacing
                    text: root.estado || (root.preguntando ? i18n("Pensando…") : i18n("Un momento…"))
                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap
                    maximumLineCount: 8
                    elide: Text.ElideRight
                    opacity: 0.75
                    Accessible.role: Accessible.AlertMessage
                    Accessible.name: text
                }
            }
            // Con Tab, la lista pasa el foco a los botones del mensaje más reciente que los
            // tenga («Hacerlo» / «No» o «Deshacer»): sin esto no se llega a ellos sin ratón.
            onActiveFocusChanged: {
                if (!activeFocus)
                    return;
                // Con la conversación vacía, Tab lleva al primer ejemplo.
                if (conversation.count === 0) {
                    list.headerItem.enfocar();
                    return;
                }
                if (root.focusNextProposal())
                    return;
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

                function enfocar() {
                    examples.enfocar();
                }

                width: list.width
                spacing: Kirigami.Units.smallSpacing
                visible: conversation.count === 0

                Preparacion {
                    Layout.fillWidth: true
                    Layout.maximumWidth: Kirigami.Units.gridUnit * 40
                    Layout.alignment: Qt.AlignHCenter
                    Layout.margins: Kirigami.Units.gridUnit
                    visible: conversation.count === 0 && readiness.pending
                    preparacion: readiness
                }

                Ejemplos {
                    id: examples

                    visible: conversation.count === 0
                    Layout.fillWidth: true
                    Layout.maximumWidth: Kirigami.Units.gridUnit * 40
                    Layout.alignment: Qt.AlignHCenter
                    // Centrados en el hueco cuando no hay nada más que enseñar.
                    Layout.topMargin: Math.max(Kirigami.Units.gridUnit, root.sugerencias.length > 0 || readiness.pending ? 0 : (list.height - implicitHeight) / 3)
                    Layout.bottomMargin: Kirigami.Units.gridUnit
                    Layout.leftMargin: Kirigami.Units.gridUnit
                    Layout.rightMargin: Kirigami.Units.gridUnit
                    ocupado: agent.busy || readiness.pending
                    onElegido: texto => root.ask(texto)
                }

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
                    root.preguntando = false;
                    root.answered(index);
                    agent.confirm(id);
                }
                onSeparar: {
                    const cambios = root.grupos[propuesta];
                    root.answered(index);
                    conversation.remove(index);
                    cambios.forEach(cambio => root.addProposal(cambio));
                    root.separados = cambios.map(c => c.id);
                    Qt.callLater(root.focusNextProposal);
                }
                onRechazar: {
                    const id = propuesta;
                    root.preguntando = false;
                    root.answered(index);
                    agent.reject(id);
                }
                onDeshacer: {
                    const id = entrada;
                    root.preguntando = false;
                    conversation.setProperty(index, "entrada", "");
                    agent.undo(id);
                }
            }

        }

        header: Kirigami.InlineMessage {
            visible: slowTimer.slow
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
                        placeholderText: agent.busy && root.preguntando ? i18n("Pensando…") : i18n("Escribe tu pregunta…")
                        enabled: !agent.busy
                        maximumLength: 4000
                        focus: true
                        onAccepted: root.send()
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
                        enabled: !agent.busy && !voice.changing
                        highlighted: voice.listening
                        onClicked: root.microphone()
                        QQC2.ToolTip.text: text
                        QQC2.ToolTip.visible: hovered || visualFocus
                        QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                        Accessible.name: text
                    }

                    QQC2.Button {
                        text: agent.busy ? i18n("Cancelar") : i18n("Enviar")
                        icon.name: agent.busy ? "dialog-cancel" : "document-send"
                        enabled: agent.busy || input.text.trim().length > 0
                        onClicked: agent.busy ? root.cancel() : root.send()
                    }
                }
            }
        }
    }
}
