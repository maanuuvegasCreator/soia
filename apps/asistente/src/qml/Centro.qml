// Centro de S.O.I.A. (f9-centro, decisión 71): todo lo propio de S.O.I.A. en un solo sitio y sin
// terminal. Arriba, el interruptor de la IA; debajo, cada apartado con cómo está ahora mismo. Se
// abre desde el menú de inicio («Centro de S.O.I.A.») o con «Centro» en el Asistente.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.ScrollablePage {
    id: page

    required property PreparationControl ia
    // Lo que se puede abrir, de la ventana: [{titulo, explicacion, icono, estado, pagina}].
    // «estado» es una función que dice en dos palabras cómo está; en lugar de la página puede
    // llevar una acción.
    required property var apartados

    property string aviso: ""

    readonly property bool sabido: ia.phase.length > 0
    readonly property bool encendida: sabido && ia.phase !== "apagada"

    signal abrir(Component pagina)

    function tituloIa() {
        if (ia.switching)
            return encendida ? i18n("Apagando la IA…") : i18n("Encendiendo la IA…");
        switch (ia.phase) {
        case "":
            return i18n("Comprobando la IA…");
        case "apagada":
            return i18n("La IA está apagada");
        case "lista":
            return i18n("La IA está encendida");
        case "no_cabe":
            return i18n("La IA no cabe en este equipo");
        default:
            return i18n("La IA se está preparando");
        }
    }

    title: i18n("Centro de S.O.I.A.")

    Component.onCompleted: {
        ia.refresh();
        Qt.callLater(() => interruptor.forceActiveFocus());
    }

    // El interruptor no acepta el foco hasta que se sabe cómo está la IA.
    onSabidoChanged: interruptor.forceActiveFocus()

    Connections {
        target: page.ia

        function onNotice(message) {
            page.aviso = message;
        }
    }

    ColumnLayout {
        spacing: Kirigami.Units.gridUnit

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 40
            Layout.alignment: Qt.AlignHCenter
            visible: text.length > 0
            type: Kirigami.MessageType.Error
            text: page.aviso
            Accessible.role: Accessible.AlertMessage
        }

        Tarjeta {
            RowLayout {
                spacing: Kirigami.Units.largeSpacing * 2

                Kirigami.Icon {
                    Layout.alignment: Qt.AlignTop
                    source: "dialog-messages"
                    isMask: true
                    color: page.encendida ? Kirigami.Theme.focusColor : Kirigami.Theme.disabledTextColor
                    implicitWidth: Kirigami.Units.iconSizes.medium
                    implicitHeight: Kirigami.Units.iconSizes.medium
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0

                    QQC2.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        font.bold: true
                        text: page.tituloIa()
                    }

                    QQC2.Label {
                        Layout.fillWidth: true
                        // Mientras se prepara, lo que falta lo dice el aviso de debajo.
                        visible: page.ia.phase === "lista" || page.ia.phase === "apagada"
                        wrapMode: Text.Wrap
                        opacity: 0.8
                        text: page.encendida ? i18n("Funciona entera en este equipo: lo que le dices no sale de él.") : i18n("No responde ni gasta memoria. Lo que recuerda de ti sigue guardado y el resto del equipo funciona igual.")
                    }
                }

                QQC2.BusyIndicator {
                    visible: page.ia.switching
                    running: visible
                    implicitWidth: Kirigami.Units.iconSizes.medium
                    implicitHeight: Kirigami.Units.iconSizes.medium
                }

                QQC2.Switch {
                    id: interruptor

                    visible: page.ia.phase !== "no_cabe"
                    // Mientras cambia no se desactiva: perdería el foco de quien usa el teclado.
                    enabled: page.sabido
                    checked: page.encendida
                    Accessible.name: i18n("IA encendida")
                    Accessible.description: i18n("Encender o apagar la IA. Pide la contraseña de administrador.")
                    onToggled: {
                        page.aviso = "";
                        if (checked)
                            page.ia.turnOn();
                        else
                            page.ia.turnOff();
                        // Enseña cómo está de verdad, no lo que se ha pulsado.
                        checked = Qt.binding(() => page.encendida);
                    }

                    QQC2.ToolTip.text: Accessible.description
                    QQC2.ToolTip.visible: hovered || visualFocus
                    QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                }
            }

            Preparacion {
                Layout.fillWidth: true
                visible: page.ia.pending && page.encendida
                preparacion: page.ia
            }
        }

        Tarjeta {
            margen: Kirigami.Units.smallSpacing
            separacion: 0

            Repeater {
                model: page.apartados

                delegate: ColumnLayout {
                    id: fila

                    required property var modelData
                    required property int index

                    Layout.fillWidth: true
                    spacing: 0

                    Kirigami.Separator {
                        Layout.fillWidth: true
                        Layout.leftMargin: Kirigami.Units.largeSpacing
                        Layout.rightMargin: Kirigami.Units.largeSpacing
                        visible: fila.index > 0
                        opacity: 0.6
                    }

                    QQC2.ItemDelegate {
                        id: apartado

                        readonly property string estado: fila.modelData.estado ? fila.modelData.estado() : ""

                        Layout.fillWidth: true
                        // Estas filas no aceptan el foco por defecto: están pensadas para listas.
                        focusPolicy: Qt.StrongFocus
                        Accessible.name: fila.modelData.titulo
                        Accessible.description: estado.length > 0 ? i18nc("cómo está. qué es", "%1. %2", estado, fila.modelData.explicacion) : fila.modelData.explicacion
                        onClicked: fila.modelData.accion ? fila.modelData.accion() : page.abrir(fila.modelData.pagina)
                        // Con el teclado: Tab o las flechas para moverse, e Intro o Espacio para entrar.
                        Keys.onReturnPressed: clicked()
                        Keys.onEnterPressed: clicked()
                        Keys.onDownPressed: nextItemInFocusChain(true).forceActiveFocus(Qt.TabFocusReason)
                        Keys.onUpPressed: nextItemInFocusChain(false).forceActiveFocus(Qt.BacktabFocusReason)

                        contentItem: RowLayout {
                            spacing: Kirigami.Units.largeSpacing * 2

                            Kirigami.Icon {
                                source: fila.modelData.icono
                                isMask: true
                                color: Kirigami.Theme.focusColor
                                implicitWidth: Kirigami.Units.iconSizes.smallMedium
                                implicitHeight: Kirigami.Units.iconSizes.smallMedium
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.topMargin: Kirigami.Units.smallSpacing
                                Layout.bottomMargin: Kirigami.Units.smallSpacing
                                spacing: 0

                                QQC2.Label {
                                    Layout.fillWidth: true
                                    text: fila.modelData.titulo
                                    elide: Text.ElideRight
                                }

                                QQC2.Label {
                                    Layout.fillWidth: true
                                    text: fila.modelData.explicacion
                                    wrapMode: Text.Wrap
                                    opacity: 0.75
                                    font: Kirigami.Theme.smallFont
                                }
                            }

                            QQC2.Label {
                                Layout.maximumWidth: apartado.width / 3
                                visible: text.length > 0
                                text: apartado.estado
                                horizontalAlignment: Text.AlignRight
                                wrapMode: Text.Wrap
                                opacity: 0.75
                            }

                            Kirigami.Icon {
                                source: "go-next-symbolic"
                                implicitWidth: Kirigami.Units.iconSizes.small
                                implicitHeight: Kirigami.Units.iconSizes.small
                                opacity: 0.6
                            }
                        }
                    }
                }
            }
        }
    }
}
