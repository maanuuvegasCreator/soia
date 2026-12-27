// Ayuda con el texto seleccionado en otra ventana (f11-texto, decisión 80): resumirlo, corregirlo,
// traducirlo o explicarlo. Va en la barra rápida. Se enseña qué texto es, porque la selección
// puede ser de hace un rato, y no se manda al agente hasta que se pulsa un botón. El resultado
// solo se enseña: para usarlo, la persona lo copia y lo pega. No entra en la conversación.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

ColumnLayout {
    id: panel

    // Lo seleccionado, tal cual; vacío si no hay nada que ofrecer.
    property string texto: ""
    // El que la persona ha quitado con la cruz: no se vuelve a ofrecer.
    property string descartado: ""
    // La acción pedida («corregir»…); vacía mientras solo se ofrece.
    property string accion: ""
    property string resultado: ""
    // Hay un resultado que se puede copiar (y no un aviso o un error).
    property bool listo: false
    // Al corregir: lo que cambia, como lo manda el agente.
    property var cambios: []
    property bool viendoCambios: true
    property bool copiado: false
    // Mientras el asistente contesta otra cosa no se puede pedir.
    property bool permitido: true
    property real altoMaximo: Kirigami.Units.gridUnit * 20

    readonly property bool ocupado: agent.busy
    readonly property bool lento: slowTimer.slow
    readonly property bool largo: seleccion.tooLong(texto)
    // El resultado puede ocupar el sitio del texto.
    readonly property bool sustituye: accion === "corregir" || accion === "traducir"

    readonly property var acciones: [
        { accion: "resumir", idioma: "", nombre: i18n("Resumir"), icono: "view-list-text" },
        { accion: "corregir", idioma: "", nombre: i18n("Corregir"), icono: "tools-check-spelling" },
        { accion: "explicar", idioma: "", nombre: i18n("Explicar"), icono: "help-hint" },
        { accion: "traducir", idioma: "español", nombre: i18n("Traducir al español"), icono: "translate" },
        { accion: "traducir", idioma: "inglés", nombre: i18n("Traducir al inglés"), icono: "translate" }
    ]

    signal terminado

    // Mira si hay algo seleccionado; solo funciona con el teclado en la ventana.
    function look() {
        seleccion.read();
    }

    function offer(nuevo) {
        if (ocupado || nuevo === texto || nuevo === descartado)
            return;
        // Ya no hay nada seleccionado, pero el resultado sigue valiendo.
        if (nuevo.length === 0 && resultado.length > 0)
            return;
        clear();
        texto = nuevo;
    }

    function start(cual, idioma) {
        resultado = "";
        listo = false;
        cambios = [];
        viendoCambios = true;
        copiado = false;
        accion = cual;
        agent.helpWithText(texto, cual, idioma);
    }

    function cancel() {
        agent.abort();
        accion = "";
        resultado = "";
        terminado();
    }

    function clear() {
        texto = "";
        accion = "";
        resultado = "";
        listo = false;
        cambios = [];
        copiado = false;
    }

    // No lo vuelve a ofrecer mientras siga seleccionado.
    function discard() {
        if (texto.length > 0)
            descartado = texto;
        clear();
    }

    // Empieza de cero: se puede volver a ofrecer lo que se descartó.
    function reset() {
        clear();
        descartado = "";
    }

    function show(respuesta, vale, lista) {
        resultado = respuesta;
        listo = vale;
        cambios = lista;
        terminado();
        if (vale)
            copiar.forceActiveFocus(Qt.TabFocusReason); // así se ve cuál pulsa Intro
    }

    visible: texto.length > 0
    spacing: Kirigami.Units.smallSpacing

    SelectedText {
        id: seleccion

        onFound: text => panel.offer(text)
    }

    AgentClient {
        id: agent

        onWriting: text => panel.resultado = text
        onReplied: reply => panel.show(reply.respuesta || "", reply.listo === true, reply.cambios || [])
        onFailed: message => panel.show(message, false, [])
        onBusyChanged: {
            if (!busy)
                slowTimer.slow = false;
        }
    }

    // Igual que en la conversación: a los 20 s sin nada escrito se dice que se está cargando.
    Timer {
        id: slowTimer

        property bool slow: false

        interval: 20000
        running: agent.busy && panel.resultado.length === 0
        onTriggered: slow = agent.busy
    }

    RowLayout {
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.gridUnit
        Layout.rightMargin: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            Layout.fillWidth: true
            text: i18n("Texto seleccionado: «%1»", panel.texto.slice(0, 300).replace(/\s+/g, " ").trim())
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
            opacity: 0.8
        }

        QQC2.ToolButton {
            text: i18n("No usar este texto")
            icon.name: "dialog-close"
            display: QQC2.AbstractButton.IconOnly
            visible: !panel.ocupado
            QQC2.ToolTip.text: text
            QQC2.ToolTip.visible: hovered || visualFocus
            QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
            onClicked: {
                panel.discard();
                panel.terminado();
            }
        }
    }

    QQC2.Label {
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.gridUnit
        Layout.rightMargin: Kirigami.Units.gridUnit
        Layout.bottomMargin: Kirigami.Units.largeSpacing
        visible: panel.largo
        text: i18n("Es demasiado texto para mí de una vez. Selecciona un trozo más corto.")
        wrapMode: Text.Wrap
    }

    Flow {
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.gridUnit
        Layout.rightMargin: Kirigami.Units.largeSpacing
        Layout.bottomMargin: Kirigami.Units.smallSpacing
        visible: !panel.largo && !panel.ocupado
        spacing: Kirigami.Units.smallSpacing

        Repeater {
            model: panel.acciones

            QQC2.Button {
                required property var modelData

                text: modelData.nombre
                icon.name: modelData.icono
                enabled: panel.permitido
                onClicked: panel.start(modelData.accion, modelData.idioma)
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.gridUnit
        Layout.rightMargin: Kirigami.Units.largeSpacing
        Layout.bottomMargin: Kirigami.Units.smallSpacing
        visible: panel.ocupado
        spacing: Kirigami.Units.smallSpacing

        QQC2.BusyIndicator {
            running: parent.visible
            implicitWidth: Kirigami.Units.iconSizes.medium
            implicitHeight: Kirigami.Units.iconSizes.medium
        }

        QQC2.Label {
            Layout.fillWidth: true
            text: panel.resultado.length > 0 ? i18n("Escribiendo…") : i18n("Leyendo el texto…")
            opacity: 0.75
            Accessible.role: Accessible.AlertMessage
            Accessible.name: text
        }

        QQC2.ToolButton {
            text: i18n("Cancelar")
            icon.name: "dialog-cancel"
            onClicked: panel.cancel()
        }
    }

    Kirigami.Separator {
        Layout.fillWidth: true
        visible: panel.resultado.length > 0
    }

    QQC2.ScrollView {
        id: hoja

        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(resultadoLabel.implicitHeight, panel.altoMaximo)
        visible: panel.resultado.length > 0
        contentWidth: availableWidth

        QQC2.Label {
            id: resultadoLabel

            readonly property bool conCambios: panel.cambios.length > 0 && panel.viendoCambios

            width: hoja.availableWidth
            padding: Kirigami.Units.largeSpacing
            leftPadding: Kirigami.Units.gridUnit
            rightPadding: Kirigami.Units.gridUnit
            // Lo escribe un modelo a partir de un texto de cualquiera: nunca se interpreta. Con los
            // cambios marcados, RichText.changes lo escapa entero.
            text: conCambios ? RichText.changes(panel.cambios, "" + Kirigami.Theme.negativeTextColor, "" + Kirigami.Theme.positiveTextColor) : panel.resultado
            textFormat: conCambios ? Text.RichText : Text.PlainText
            wrapMode: Text.Wrap
            Accessible.name: panel.resultado
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.gridUnit
        Layout.rightMargin: Kirigami.Units.largeSpacing
        Layout.bottomMargin: Kirigami.Units.smallSpacing
        visible: panel.listo
        spacing: Kirigami.Units.smallSpacing

        QQC2.Label {
            Layout.fillWidth: true
            text: {
                if (panel.copiado)
                    return panel.sustituye ? i18n("Copiado. Vuelve a tu texto y pégalo con Ctrl+V: ocupa el sitio de lo que sigue seleccionado.") : i18n("Copiado.");
                if (panel.accion !== "corregir")
                    return i18n("Puede equivocarse: repásalo. No se guarda.");
                if (panel.cambios.length === 0)
                    return i18n("No he visto nada que corregir.");
                return panel.viendoCambios ? i18n("Tachado, lo que quita; subrayado, lo que pone. Puede equivocarse: repásalo.") : i18n("Puede equivocarse: repásalo. No se guarda.");
            }
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
            font: Kirigami.Theme.smallFont
            opacity: 0.8
            Accessible.role: Accessible.AlertMessage
            Accessible.name: text
        }

        QQC2.ToolButton {
            visible: panel.cambios.length > 0
            text: panel.viendoCambios ? i18n("Ver cómo queda") : i18n("Ver los cambios")
            icon.name: panel.viendoCambios ? "view-preview" : "vcs-diff"
            onClicked: panel.viendoCambios = !panel.viendoCambios
        }

        QQC2.Button {
            id: copiar

            text: i18n("Copiar")
            icon.name: "edit-copy"
            // Los botones de KDE solo responden al espacio.
            Keys.onReturnPressed: copiar.click()
            Keys.onEnterPressed: copiar.click()
            onClicked: {
                seleccion.copy(panel.resultado);
                panel.copiado = true;
            }
        }
    }
}
