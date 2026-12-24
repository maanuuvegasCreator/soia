// La conversación con el agente: los mensajes, las propuestas con sus botones y lo que está
// haciendo. La usan la ventana del Asistente y la barra rápida (f11-barra-rapida). No ejecuta
// nada: todo cambio lo hace el agente, y solo tras la confirmación (principio 3).
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

ListView {
    id: list

    readonly property bool vacia: conversation.count === 0
    readonly property bool ocupado: agent.busy
    // Sigue sin contestar nada después de un buen rato.
    readonly property bool lenta: slowTimer.slow
    // Lo que se está esperando es una respuesta (y no un cambio ya confirmado).
    property bool preguntando: false
    // El agente lleva una conversación por ventana y las distingue por el nombre (decisión 76).
    property string nombre: newName()

    // Una respuesta que se puede leer en voz alta.
    signal contestado(string texto)
    // Toca escribir: el foco vuelve al cuadro de texto.
    signal terminado

    // Las respuestas (no los cambios ni los errores) ya se leen en voz alta: no se dicen dos veces.
    property bool enVozAlta: false
    // Lo que ha llegado y falta por decir al lector de pantalla.
    property string porDecir: ""

    Accessible.role: Accessible.List
    Accessible.name: i18n("Conversación")

    // Lo dice el lector de pantalla sin mover el foco. Después de que se coloque el foco, que
    // corta lo que se esté diciendo.
    function say(texto) {
        if (repasando || !texto)
            return;
        porDecir += (porDecir ? "\n" : "") + RichText.plain(texto);
        Qt.callLater(sayNow);
    }

    function sayNow() {
        if (porDecir)
            list.Accessible.announce(porDecir, Accessible.Polite);
        porDecir = "";
    }

    // De un mensaje a otro con el teclado; después del último, el cuadro de texto.
    function read(desde, pasos) {
        const index = desde + pasos;
        if (index >= conversation.count) {
            alFinal = true;
            list.positionViewAtEnd();
            terminado();
        } else if (index >= 0) {
            alFinal = index === conversation.count - 1;
            list.positionViewAtIndex(index, ListView.Contain);
            const item = list.itemAtIndex(index);
            if (item)
                item.forceActiveFocus(Qt.TabFocusReason);
        }
    }

    // Desde el cuadro de texto: ↑ va al último mensaje; Re Pág y Av Pág pasan páginas.
    function readLast() {
        if (!vacia)
            read(conversation.count, -1);
    }

    function turnPage(paginas) {
        const primero = list.originY - list.topMargin;
        const ultimo = list.originY + list.contentHeight + list.bottomMargin - list.height;
        list.contentY = Math.max(primero, Math.min(list.contentY + paginas * list.height * 0.9, ultimo));
        alFinal = list.atYEnd;
    }

    function moveWithKeys(event) {
        if (vacia || event.modifiers !== Qt.NoModifier)
            return;
        if (event.key === Qt.Key_Up)
            readLast();
        else if (event.key === Qt.Key_PageUp || event.key === Qt.Key_PageDown)
            turnPage(event.key === Qt.Key_PageUp ? -1 : 1);
        else
            return;
        event.accepted = true;
    }

    // Cada mensaje: autor (usuario|asistente|propuesta|recuerdo|error), texto, detalle, y los ids para
    // los botones: propuesta (pendiente de confirmar) o entrada (se puede deshacer). Si son
    // varios cambios, los ids van separados por espacios, como los espera el agente.
    function addMessage(autor, texto, detalle, propuesta, entrada) {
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
    // La conversación de otra ventana que hay que traer en cuanto se pueda.
    property string porSeguir: ""
    // La que se ha pedido ya.
    property string pedida: ""
    // Se está enseñando lo que ya se vio en otra ventana.
    property bool repasando: false

    function newName() {
        return "v" + Date.now().toString(36) + Math.floor(Math.random() * 1e9).toString(36);
    }

    function ask(text) {
        addMessage("usuario", text);
        preguntando = true;
        agent.ask(text, siguiendo, nombre);
    }

    // Aceptar una sugerencia solo trae la propuesta de la rutina: hay que confirmarla.
    function accept(sugerencia, texto) {
        preguntando = false;
        addMessage("usuario", texto);
        agent.acceptSuggestion(sugerencia);
    }

    function cancel() {
        const escrito = enCurso >= 0 ? conversation.get(enCurso).texto : "";
        agent.abort();
        if (preguntando)
            addMessage("asistente", escrito || i18n("De acuerdo, lo dejo."), escrito ? i18n("Respuesta cancelada.") : "");
        else
            addMessage("asistente", i18n("Dejo de esperar, pero lo que ya estaba en marcha puede terminar de hacerse. Míralo en el Historial."));
    }

    // Empieza de cero.
    function clear() {
        conversation.clear();
        siguiendo = false;
        nombre = newName();
    }

    // Sigue aquí la conversación de otra ventana, con sus propuestas sin contestar.
    function resume(otra) {
        if (agent.busy) {
            porSeguir = otra;
            return;
        }
        porSeguir = "";
        pedida = otra;
        preguntando = false;
        agent.requestConversation(otra);
    }

    function addSeen(vistas) {
        repasando = true;
        for (const vista of vistas) {
            if (vista.peticion)
                addMessage("usuario", vista.peticion);
            addReply(vista);
        }
        repasando = false;
        // Si no hay nada (el agente se ha reiniciado), se sigue con la que había.
        if (vistas.length > 0) {
            nombre = pedida;
            siguiendo = true;
        }
    }

    function hasProposal() {
        for (let i = 0; i < conversation.count; ++i) {
            if (conversation.get(i).propuesta.length > 0)
                return true;
        }
        return false;
    }

    function showWriting(texto) {
        if (enCurso >= 0) {
            conversation.setProperty(enCurso, "texto", texto);
        } else {
            addMessage("asistente", texto);
            enCurso = conversation.count - 1;
        }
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
        addMessage("propuesta", proposalText(pendiente), detalle.join("\n"), pendiente.id);
    }

    // Lo que se hará al contestar: abrir un programa antes taparía la pregunta.
    function afterwards(despues) {
        return despues ? i18n("Cuando contestes: %1", despues) : "";
    }

    function addProposals(pendientes, despues) {
        if (pendientes.length === 1) {
            addProposal(pendientes[0], despues);
            return;
        }
        const ids = pendientes.map(p => p.id).join(" ");
        grupos[ids] = pendientes;
        const avisos = pendientes.filter(p => p.aviso).map(p => i18n("Atención: %1", p.aviso));
        const detalle = [...avisos, i18n("Cada uno se puede deshacer después, junto con los demás o por separado."), afterwards(despues)].filter(l => l);
        addMessage("propuesta", pendientes.map(proposalText).join("\n\n"), detalle.join("\n"), ids);
    }

    function addReply(reply) {
        if (reply.conversacion) {
            addSeen(reply.conversacion);
            return;
        }
        if (preguntando && !reply.error)
            siguiendo = true;
        if (reply.hecho) {
            const puede = reply.hecho.se_puede_deshacer;
            addMessage("asistente", reply.respuesta, "", "", puede ? reply.hecho.id : "");
            say(reply.respuesta);
            return;
        }
        if (reply.hechos) {
            const deshacibles = reply.hechos.filter(h => h.se_puede_deshacer).map(h => h.id);
            addMessage(reply.hechos.length > 0 ? "asistente" : "error", reply.respuesta, "", "", deshacibles.join(" "));
            say(reply.respuesta);
            return;
        }
        if (reply.deshecho || reply.deshechos) {
            addMessage("asistente", reply.respuesta);
            say(reply.respuesta);
            return;
        }
        const acciones = reply.acciones || [];
        let detalle = "";
        if (acciones.length > 0)
            detalle = i18n("Consultas: %1", acciones.map(a => a.resumen || a.herramienta).join(" "));
        if (reply.error)
            detalle = (detalle ? detalle + "\n" : "") + i18n("Detalle: %1", reply.error);
        const pendientes = reply.pendiente ? [reply.pendiente] : reply.pendientes || [];
        const contestados = reply.contestados || [];
        if (pendientes.length > 0 || contestados.length > 0) {
            // Lo que ya está contestado de la misma petición («abre Firefox y baja el volumen»).
            if (reply.contado) {
                addMessage("asistente", reply.contado, detalle);
                say(reply.contado);
            }
            for (const cambio of contestados)
                addMessage("propuesta", proposalText(cambio));
            if (pendientes.length === 0)
                return;
            addProposals(pendientes, reply.despues);
            // Con teclado (o lector de pantalla) se llega a la propuesta sin ratón: Espacio la
            // confirma y Tab pasa a «No». Intro no confirma nada por accidente.
            Qt.callLater(focusLastMessage);
            return;
        }
        addMessage(reply.error ? "error" : "asistente", reply.respuesta || "", detalle);
        if (reply.error || !enVozAlta)
            say(reply.respuesta);
        if (!reply.error && !repasando)
            contestado(reply.respuesta || "");
        // Ha contado algo de sí. No lo ha pedido: se ofrece sin llevarse el foco.
        if (reply.recordar) {
            const recuerdo = reply.recordar.argumentos.preferencia;
            addMessage("recuerdo", recuerdo, i18n("Se guarda solo en este equipo y puedes borrarlo cuando quieras."), reply.recordar.id);
            say(i18n("¿Quieres que recuerde esto de ti?") + " " + recuerdo);
        }
    }

    // El usuario ha contestado a una propuesta: se quitan los botones para no contestar dos veces.
    function answered(index) {
        conversation.setProperty(index, "propuesta", "");
        terminado();
    }

    function focusLastMessage() {
        list.positionViewAtEnd();
        const item = list.itemAtIndex(conversation.count - 1);
        if (!item || !item.enfocar())
            terminado();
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

    ListModel {
        id: conversation
    }

    AgentClient {
        id: agent

        onWriting: text => list.showWriting(text)
        onConsulting: summary => list.estado = summary.replace(/\.$/, "") + "…"
        onConsulted: data => list.estado = data
        onReplied: reply => list.addReply(reply)
        onFailed: message => {
            list.addMessage("error", message);
            list.say(message);
        }
        onBusyChanged: {
            list.estado = "";
            if (busy)
                return;
            slowTimer.slow = false;
            list.terminado();
            Qt.callLater(list.focusNextProposal);
            if (list.porSeguir.length > 0)
                Qt.callLater(list.resume, list.porSeguir);
        }
    }

    // En un equipo lento, la primera pregunta tras un rato sin uso carga la IA y tarda
    // minutos (decisión 50): a los 20 s se dice para que no parezca colgada.
    Timer {
        id: slowTimer

        property bool slow: false

        interval: 20000
        running: agent.busy && list.enCurso < 0
        // Al dispararse, el Timer se para solo: el aviso se quita al acabar (onBusyChanged).
        onTriggered: slow = agent.busy
    }

    // Las órdenes claras se contestan al momento; si tarda, se dice que está en ello.
    Timer {
        interval: 1500
        running: agent.busy
        onTriggered: list.say(list.preguntando ? i18n("Pensando…") : i18n("Un momento…"))
    }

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
        visible: agent.busy && list.enCurso < 0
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
            text: list.estado || (list.preguntando ? i18n("Pensando…") : i18n("Un momento…"))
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
        // Con la conversación vacía, Tab lleva a la cabecera (los ejemplos).
        if (vacia) {
            if (list.headerItem)
                list.headerItem.enfocar();
            return;
        }
        if (list.focusNextProposal())
            return;
        for (let i = conversation.count - 1; i >= 0; --i) {
            const item = list.itemAtIndex(i);
            if (item && item.enfocar()) {
                list.positionViewAtIndex(i, ListView.Contain);
                return;
            }
        }
    }

    delegate: Mensaje {
        width: ListView.view.width
        ocupado: agent.busy
        onMover: pasos => list.read(index, pasos)
        onConfirmar: {
            const id = propuesta;
            list.preguntando = false;
            list.answered(index);
            agent.confirm(id);
        }
        onSeparar: {
            const cambios = list.grupos[propuesta];
            list.answered(index);
            conversation.remove(index);
            cambios.forEach(cambio => list.addProposal(cambio));
            list.separados = cambios.map(c => c.id);
            Qt.callLater(list.focusNextProposal);
        }
        onRechazar: {
            const id = propuesta;
            list.preguntando = false;
            list.answered(index);
            agent.reject(id);
        }
        onDeshacer: {
            const id = entrada;
            list.preguntando = false;
            conversation.setProperty(index, "entrada", "");
            agent.undo(id);
        }
    }
}
