// Con la conversación vacía: qué se le puede pedir al asistente, con ejemplos que se pulsan
// (f9-asistente). Pulsar uno es lo mismo que escribirlo y enviarlo.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

ColumnLayout {
    id: ejemplos

    property bool ocupado: false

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
            icono: "drive-harddisk",
            texto: i18n("¿Cuánto espacio me queda?")
        },
        {
            icono: "preferences-desktop-theme-global",
            texto: i18n("Pon el modo oscuro")
        },
        {
            icono: "view-calendar-tasks",
            texto: i18n("Cada viernes a las 18:00, limpia Descargas")
        },
        {
            icono: "install",
            texto: i18n("Instala GIMP para retocar fotos")
        },
        {
            icono: "document-edit",
            texto: i18n("Escríbeme un correo para cambiar una cita")
        }
    ]

    spacing: Kirigami.Units.largeSpacing

    Kirigami.Heading {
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

            delegate: QQC2.Button {
                id: boton

                required property var modelData

                Layout.fillWidth: true
                Layout.fillHeight: true
                enabled: !ejemplos.ocupado
                text: modelData.texto
                padding: Kirigami.Units.largeSpacing
                onClicked: ejemplos.elegido(modelData.texto)

                contentItem: RowLayout {
                    spacing: Kirigami.Units.largeSpacing

                    Kirigami.Icon {
                        source: boton.modelData.icono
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
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.largeSpacing
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        opacity: 0.75
        text: i18n("Funciona en este equipo: nada de lo que escribes sale de él. Antes de cambiar algo te pregunta, y se puede deshacer.")
    }
}
