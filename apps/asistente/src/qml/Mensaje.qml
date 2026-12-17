// Un mensaje de la conversación: del usuario (a la derecha), del asistente, un aviso o un error.
import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

Item {
    id: mensaje

    required property string autor
    required property string texto
    required property string detalle

    readonly property bool propio: autor === "usuario"
    readonly property real margen: Kirigami.Units.largeSpacing
    readonly property real anchoMaximo: width * 0.8

    implicitHeight: burbuja.height

    Rectangle {
        id: burbuja

        x: mensaje.propio ? mensaje.width - width - mensaje.margen : mensaje.margen
        width: Math.min(Math.max(textoLabel.implicitWidth, detalleLabel.visible ? detalleLabel.implicitWidth : 0), mensaje.anchoMaximo) + 2 * mensaje.margen
        height: columna.implicitHeight + 2 * mensaje.margen
        radius: Kirigami.Units.largeSpacing
        color: {
            switch (mensaje.autor) {
            case "usuario":
                return Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.highlightColor, 0.25);
            case "error":
                return Kirigami.Theme.negativeBackgroundColor;
            case "aviso":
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
                id: textoLabel

                width: parent.width
                text: mensaje.texto
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                Accessible.name: (mensaje.propio ? i18n("Tú: ") : i18n("Asistente: ")) + mensaje.texto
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
        }
    }
}
