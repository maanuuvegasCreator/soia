// Un recuadro con lo que va junto (f9-centro): mismo fondo y mismas esquinas en todo el Centro.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

QQC2.Frame {
    id: tarjeta

    default property alias contenido: columna.data
    property alias separacion: columna.spacing
    property real margen: Kirigami.Units.largeSpacing * 1.5

    Layout.fillWidth: true
    Layout.maximumWidth: Kirigami.Units.gridUnit * 40
    Layout.alignment: Qt.AlignHCenter
    padding: margen

    background: Rectangle {
        radius: Kirigami.Units.cornerRadius * 2
        color: Kirigami.Theme.alternateBackgroundColor
        border.color: Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.textColor, 0.12)
    }

    contentItem: ColumnLayout {
        id: columna

        spacing: Kirigami.Units.largeSpacing
    }
}
