// Con la conversación vacía: qué se le puede pedir al asistente, con ejemplos que se pulsan
// (f9-asistente). Pulsar uno es lo mismo que escribirlo y enviarlo.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

ColumnLayout {
    id: ejemplos

    property bool ocupado: false
    // Solo los ejemplos: el título y la explicación los pone quien los enseña.
    property bool breve: false

    signal elegido(string texto)

    // Lleva el foco al primer ejemplo (para llegar con el teclado).
    function enfocar() {
        botones.itemAt(0).forceActiveFocus(Qt.TabFocusReason);
    }

    readonly property var peticiones: [
        {
            icono: "speedometer",
            texto: i18n("¿Por qué va lento el ordenador?")
        },
        {
            icono: "drive-harddisk-symbolic",
            texto: i18n("¿Cuánto espacio me queda?")
        },
        {
            icono: "weather-clear-night-symbolic",
            texto: i18n("Pon el modo oscuro")
        },
        {
            icono: "view-calendar-tasks",
            texto: i18n("Cada viernes a las 18:00, limpia Descargas")
        },
        {
            icono: "install-symbolic",
            texto: i18n("Instala GIMP para retocar fotos")
        },
        {
            icono: "mail-message-new-symbolic",
            texto: i18n("Escríbeme un correo para cambiar una cita")
        }
    ]

    spacing: Kirigami.Units.largeSpacing

    Kirigami.Heading {
        visible: !ejemplos.breve
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        level: 1
        text: i18n("¿En qué te ayudo?")
    }

    GridLayout {
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.largeSpacing
        // Dos columnas si caben; en una ventana estrecha, una.
        columns: ejemplos.width > Kirigami.Units.gridUnit * 26 ? 2 : 1
        uniformCellWidths: true
        columnSpacing: Kirigami.Units.largeSpacing
        rowSpacing: Kirigami.Units.largeSpacing

        Repeater {
            id: botones

            model: ejemplos.peticiones

            // No es un QQC2.Button: el estilo de KDE pinta su texto en el fondo, en una sola línea.
            delegate: QQC2.AbstractButton {
                id: boton

                required property var modelData

                Layout.fillWidth: true
                Layout.fillHeight: true
                enabled: !ejemplos.ocupado
                text: modelData.texto
                hoverEnabled: true
                focusPolicy: Qt.StrongFocus
                opacity: enabled ? 1 : 0.5
                padding: Kirigami.Units.largeSpacing + Kirigami.Units.smallSpacing
                Accessible.role: Accessible.Button
                Accessible.name: text
                onClicked: ejemplos.elegido(modelData.texto)

                background: Rectangle {
                    radius: Kirigami.Units.cornerRadius * 2
                    color: boton.down || boton.hovered ? Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.alternateBackgroundColor, Kirigami.Theme.focusColor, boton.down ? 0.25 : 0.12) : Kirigami.Theme.alternateBackgroundColor
                    border.width: boton.visualFocus ? 2 : 1
                    border.color: boton.visualFocus ? Kirigami.Theme.focusColor : Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.textColor, 0.12)
                }

                contentItem: RowLayout {
                    spacing: Kirigami.Units.largeSpacing

                    Kirigami.Icon {
                        source: boton.modelData.icono
                        isMask: true
                        color: Kirigami.Theme.focusColor
                        implicitWidth: Kirigami.Units.iconSizes.smallMedium
                        implicitHeight: Kirigami.Units.iconSizes.smallMedium
                    }

                    QQC2.Label {
                        Layout.fillWidth: true
                        text: boton.text
                        wrapMode: Text.Wrap
                    }
                }
            }
        }
    }

    QQC2.Label {
        visible: !ejemplos.breve
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.largeSpacing
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        opacity: 0.75
        text: i18n("Funciona en este equipo: nada de lo que escribes sale de él. Antes de cambiar algo te pregunta, y se puede deshacer.")
    }
}
