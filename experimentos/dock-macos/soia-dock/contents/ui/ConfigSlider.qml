// Deslizador de los ajustes: valores redondos, el valor al lado y, si se quiere, los
// extremos con palabras («Pequeño» … «Grande»).
//
// El valor viene de fuera (value) y lo que mueve el usuario sale por edited(): así un
// estilo rápido puede cambiar el valor y el deslizador lo sigue.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

RowLayout {
    id: root

    property real value: 0
    property real from: 0
    property real to: 100
    property real stepSize: 1
    property string valueText: String(value)
    property string fromText: ""
    property string toText: ""
    property string accessibleName: ""

    signal edited(real value)

    spacing: Kirigami.Units.smallSpacing

    // Ancho fijo para los extremos: los deslizadores quedan alineados uno bajo otro.
    QQC2.Label {
        visible: root.fromText !== ""
        text: root.fromText
        font: Kirigami.Theme.smallFont
        opacity: 0.7
        horizontalAlignment: Text.AlignRight
        elide: Text.ElideRight
        Layout.preferredWidth: Kirigami.Units.gridUnit * 4.5
    }

    QQC2.Slider {
        id: slider
        from: root.from
        to: root.to
        // Sin stepSize: Breeze dibujaría una regla de marcas. Se redondea al mover.
        value: root.value
        Layout.preferredWidth: Kirigami.Units.gridUnit * 12
        Accessible.name: root.accessibleName
        // La rueda del ratón desplaza la página, no cambia el valor por accidente.
        wheelEnabled: false
        onMoved: {
            const v = root.from + Math.round((value - root.from) / root.stepSize) * root.stepSize;
            root.edited(Math.round(v * 1000) / 1000);
            value = Qt.binding(() => root.value);
        }
    }

    QQC2.Label {
        visible: root.toText !== ""
        text: root.toText
        font: Kirigami.Theme.smallFont
        opacity: 0.7
        elide: Text.ElideRight
        Layout.preferredWidth: Kirigami.Units.gridUnit * 4.5
    }

    QQC2.Label {
        text: root.valueText
        Layout.minimumWidth: Kirigami.Units.gridUnit * 3
    }
}
