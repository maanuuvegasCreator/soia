// Tarjeta de los ajustes para elegir una opción viéndola: un dibujo y un nombre (estilos,
// posición, fondo). Se elige con un clic o con el teclado (Tab y Espacio).
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

QQC2.AbstractButton {
    id: card

    property string title
    property string subtitle
    property bool selected: false
    default property alias previewContent: previewArea.data
    property real previewHeight: Kirigami.Units.gridUnit * 3

    function tinted(c, a) {
        return Qt.rgba(c.r, c.g, c.b, a);
    }

    implicitWidth: Kirigami.Units.gridUnit * 7
    implicitHeight: layout.implicitHeight + 2 * Kirigami.Units.smallSpacing
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.role: Accessible.RadioButton
    Accessible.name: title
    Accessible.description: subtitle
    Accessible.checked: selected

    background: Rectangle {
        radius: Kirigami.Units.cornerRadius
        color: card.selected ? card.tinted(Kirigami.Theme.highlightColor, 0.14)
             : card.hovered ? card.tinted(Kirigami.Theme.textColor, 0.06) : "transparent"
        border.width: card.selected || card.visualFocus ? 2 : 1
        border.color: card.selected || card.visualFocus ? Kirigami.Theme.highlightColor
                                                       : card.tinted(Kirigami.Theme.textColor, 0.18)
    }

    contentItem: ColumnLayout {
        id: layout
        spacing: Kirigami.Units.smallSpacing

        Item {
            id: previewArea
            Layout.fillWidth: true
            Layout.preferredHeight: card.previewHeight
            Layout.topMargin: Kirigami.Units.smallSpacing
            clip: true
        }

        QQC2.Label {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: card.title
            font.weight: card.selected ? Font.DemiBold : Font.Normal
            elide: Text.ElideRight
        }

        QQC2.Label {
            visible: card.subtitle !== ""
            Layout.fillWidth: true
            Layout.bottomMargin: Kirigami.Units.smallSpacing
            horizontalAlignment: Text.AlignHCenter
            text: card.subtitle
            font: Kirigami.Theme.smallFont
            opacity: 0.7
            wrapMode: Text.WordWrap
        }
    }
}
