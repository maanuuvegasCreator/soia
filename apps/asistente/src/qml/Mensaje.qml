// Un mensaje de la conversación: del usuario (a la derecha), del asistente, una propuesta de
// cambio (con «Hacerlo» / «No»; si son varios, también «De uno en uno»), algo de la persona que
// ofrece recordar («Recordarlo» / «No») o un error. Tras un cambio hecho, ofrece «Deshacer».
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Item {
    id: mensaje

    required property int index
    required property string autor
    required property string texto
    required property string detalle
    required property string propuesta
    required property string entrada
    property bool ocupado: false
    // Varios cambios en una petición: se aprueban juntos o de uno en uno.
    readonly property bool varios: propuesta.indexOf(" ") > 0

    signal confirmar
    signal separar
    signal rechazar
    signal deshacer
    // ↑ y ↓: al mensaje anterior (-1) o al siguiente (1).
    signal mover(int pasos)

    // Pone el foco en el primer botón visible (para teclado y lectores de pantalla).
    function enfocar() {
        for (const boton of [hacerlo, deshacerBoton, copiar]) {
            if (boton.visible && boton.enabled) {
                boton.forceActiveFocus(Qt.TabFocusReason);
                return true;
            }
        }
        return false;
    }

    readonly property bool recuerdo: autor === "recuerdo"
    readonly property bool propio: autor === "usuario"
    // Solo las respuestas llevan formato (listas, negrita, código); el resto es texto tal cual.
    readonly property bool conFormato: autor === "asistente"
    readonly property string leido: conFormato ? RichText.plain(texto) : texto
    readonly property string quien: propio ? i18n("Tú: ") : i18n("Asistente: ")
    readonly property real margen: Kirigami.Units.largeSpacing
    readonly property real anchoMaximo: width * 0.8
    readonly property bool copiable: conFormato && texto.length > 0
    readonly property bool conBotones: propuesta.length > 0 || entrada.length > 0 || copiable

    implicitHeight: burbuja.height

    // La conversación se recorre entera con el teclado, y con ella el lector de pantalla.
    Accessible.role: Accessible.ListItem
    Accessible.name: quien + [encabezado.visible ? encabezado.text : "", leido, detalle].filter(t => t).join("\n")
    Accessible.focusable: true
    Accessible.focused: activeFocus
    Keys.onUpPressed: mover(-1)
    Keys.onDownPressed: mover(1)

    Rectangle {
        anchors.fill: burbuja
        anchors.margins: -border.width
        visible: mensaje.activeFocus
        radius: burbuja.radius + border.width
        color: "transparent"
        border.width: 2
        border.color: Kirigami.Theme.focusColor
    }

    Rectangle {
        id: burbuja

        x: mensaje.propio ? mensaje.width - width - mensaje.margen : mensaje.margen
        width: Math.min(Math.max(textoLabel.implicitWidth, detalleLabel.visible ? detalleLabel.implicitWidth : 0, mensaje.conBotones ? botones.implicitWidth : 0), mensaje.anchoMaximo) + 2 * mensaje.margen
        height: columna.implicitHeight + 2 * mensaje.margen
        radius: Kirigami.Units.largeSpacing
        border.width: mensaje.autor === "propuesta" || mensaje.recuerdo ? 1 : 0
        border.color: mensaje.recuerdo ? Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.highlightColor, 0.5) : Kirigami.Theme.neutralTextColor
        color: {
            switch (mensaje.autor) {
            case "usuario":
                return Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.highlightColor, 0.25);
            case "error":
                return Kirigami.Theme.negativeBackgroundColor;
            case "propuesta":
                return Kirigami.Theme.neutralBackgroundColor;
            default:
                return Kirigami.Theme.alternateBackgroundColor;
            }
        }

        Column {
            id: columna

            x: mensaje.margen
            y: mensaje.margen
            width: burbuja.width - 2 * mensaje.margen
            spacing: Kirigami.Units.smallSpacing

            QQC2.Label {
                id: encabezado

                width: parent.width
                visible: mensaje.autor === "propuesta" || mensaje.recuerdo
                text: {
                    if (mensaje.recuerdo)
                        return i18n("¿Quieres que recuerde esto de ti?");
                    if (mensaje.propuesta.length === 0)
                        return i18n("Propuesta:");
                    return mensaje.varios ? i18n("Propone estos cambios (no se hacen hasta que los confirmes):") : i18n("Propone este cambio (no se hace hasta que lo confirmes):");
                }
                font.bold: true
                wrapMode: Text.Wrap
            }

            QQC2.Label {
                id: textoLabel

                width: parent.width
                // RichText.html escapa el texto del modelo: no deja pasar enlaces ni imágenes.
                text: mensaje.conFormato ? RichText.html(mensaje.texto) : mensaje.texto
                textFormat: mensaje.conFormato ? Text.RichText : Text.PlainText
                wrapMode: Text.Wrap
                Accessible.name: mensaje.quien + mensaje.leido
            }

            QQC2.Label {
                id: detalleLabel

                width: parent.width
                visible: mensaje.detalle.length > 0
                text: mensaje.detalle
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                font: Kirigami.Theme.smallFont
                opacity: 0.75
            }

            RowLayout {
                id: botones

                visible: mensaje.conBotones
                spacing: Kirigami.Units.smallSpacing

                QQC2.Button {
                    id: hacerlo

                    visible: mensaje.propuesta.length > 0
                    text: mensaje.varios ? i18n("Hacer todo") : mensaje.recuerdo ? i18n("Recordarlo") : i18n("Hacerlo")
                    // Al llegar la propuesta el foco viene aquí: se oye qué se va a hacer.
                    Accessible.description: [encabezado.text, mensaje.texto, mensaje.detalle].filter(t => t).join("\n")
                    icon.name: "dialog-ok-apply"
                    enabled: !mensaje.ocupado
                    onClicked: mensaje.confirmar()
                }
                QQC2.Button {
                    visible: mensaje.varios
                    text: i18n("De uno en uno")
                    icon.name: "view-list-details"
                    enabled: !mensaje.ocupado
                    onClicked: mensaje.separar()
                }
                QQC2.Button {
                    visible: mensaje.propuesta.length > 0
                    text: i18n("No")
                    icon.name: "dialog-cancel"
                    enabled: !mensaje.ocupado
                    onClicked: mensaje.rechazar()
                }
                QQC2.Button {
                    id: deshacerBoton

                    visible: mensaje.entrada.length > 0
                    text: mensaje.entrada.indexOf(" ") > 0 ? i18n("Deshacer todo") : i18n("Deshacer")
                    icon.name: "edit-undo"
                    enabled: !mensaje.ocupado
                    onClicked: mensaje.deshacer()
                }
                QQC2.ToolButton {
                    id: copiar

                    visible: mensaje.copiable
                    text: copiado.running ? i18n("Copiado") : i18n("Copiar")
                    icon.name: copiado.running ? "dialog-ok-apply" : "edit-copy"
                    icon.width: Kirigami.Units.iconSizes.small
                    icon.height: Kirigami.Units.iconSizes.small
                    display: QQC2.AbstractButton.IconOnly
                    opacity: hovered || visualFocus || copiado.running ? 1 : 0.6
                    enabled: !mensaje.ocupado
                    Accessible.name: text
                    QQC2.ToolTip.text: text
                    QQC2.ToolTip.visible: hovered || visualFocus
                    QQC2.ToolTip.delay: copiado.running ? 0 : Kirigami.Units.toolTipDelay
                    onClicked: {
                        RichText.copy(mensaje.texto);
                        copiado.restart();
                    }

                    Timer {
                        id: copiado

                        interval: 2000
                    }
                }
            }
        }
    }
}
