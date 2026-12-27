// La barra rápida (f11-barra-rapida, decisión 76): se abre con Meta+Espacio encima de lo que haya
// en pantalla, se pregunta y se contesta ahí mismo. Es otra ventana del mismo agente, con las
// mismas reglas: los cambios se confirman igual y no tiene red.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.layershell as LayerShell
import org.soia.asistente

Window {
    id: barra

    // Alrededor del cuadro, para la sombra.
    readonly property real margen: Kirigami.Units.gridUnit
    // Si se cierra sin querer, al volver pronto sigue lo que había.
    readonly property int recuerdo: 2 * 60 * 1000

    title: i18n("Barra rápida de S.O.I.A.")
    flags: Qt.FramelessWindowHint
    color: "transparent"
    width: Math.min(Screen.width, Kirigami.Units.gridUnit * 38 + 2 * margen)
    height: caja.implicitHeight + 2 * margen

    LayerShell.Window.scope: "soia-barra"
    LayerShell.Window.layer: LayerShell.Window.LayerOverlay
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop
    LayerShell.Window.margins.top: Math.round(Screen.height * 0.18)
    // KWin le da el teclado a la que lo admite en cuanto aparece: un aviso no lo admite.
    LayerShell.Window.keyboardInteractivity: aviso ? LayerShell.Window.KeyboardInteractivityNone : LayerShell.Window.KeyboardInteractivityOnDemand
    LayerShell.Window.exclusionZone: -1
    LayerShell.Window.activateOnShow: !aviso

    property double escondida: 0
    // La persona se ha ido a otra ventana sin esperar la respuesta (o el sistema le ha pedido la
    // contraseña): vuelve en cuanto la hay.
    property bool volver: false
    // Ha vuelto así: se enseña sin quitarle el teclado a la otra ventana, y se va sola.
    property bool aviso: false
    readonly property bool ocupada: chat.ocupado || seleccionado.ocupado

    function toggle() {
        if (visible && active)
            hideBar();
        else
            showBar();
    }

    function showNotice() {
        volver = false;
        cierre.stop();
        aviso = true;
        input.focus = false;
        visible = true;
        despedida.restart();
    }

    function showBar() {
        volver = false;
        cierre.stop();
        despedida.stop();
        if (aviso) {
            // KWin da el teclado al crear la ventana: hay que volver a enseñarla.
            visible = false;
            aviso = false;
        } else if (!ocupada && !chat.hasProposal() && Date.now() - escondida > recuerdo) {
            chat.clear();
            seleccionado.reset();
        }
        preparer.prepare();
        visible = true;
        requestActivate();
        input.selectAll();
        input.forceActiveFocus();
    }

    function hideBar() {
        visible = false;
        aviso = false;
        escondida = Date.now();
        despedida.stop();
        cierre.restart();
    }

    // Esc: primero deja la pregunta en curso; después, cierra y empieza de cero la próxima vez.
    function dismiss() {
        if (chat.ocupado && chat.preguntando) {
            chat.cancel();
            return;
        }
        if (seleccionado.ocupado) {
            seleccionado.cancel();
            return;
        }
        hideBar();
        if (!chat.ocupado) {
            input.clear();
            chat.clear();
            seleccionado.reset();
        }
    }

    function send() {
        const text = input.text.trim();
        if (text.length === 0 || ocupada)
            return;
        input.clear();
        // Ha preguntado otra cosa: lo seleccionado ya no hace falta.
        seleccionado.discard();
        chat.ask(text);
    }

    // Carga ya la IA para que la primera pregunta no espere; su respuesta no se enseña.
    AgentClient {
        id: preparer
    }

    AssistantOpener {
        id: opener

        onOpened: {
            barra.hideBar();
            chat.clear();
        }
    }

    // Escondida un buen rato: se cierra del todo para no gastar memoria.
    Timer {
        id: cierre

        interval: 10 * 60 * 1000
        onTriggered: {
            if (barra.ocupada)
                restart();
            else
                Qt.quit();
        }
    }

    Timer {
        id: despedida

        interval: 12000
        onTriggered: {
            if (encima.hovered)
                restart();
            else
                barra.hideBar();
        }
    }

    // Al pasar a otra ventana se quita de en medio. Un menú de la propia barra también se lleva
    // el foco un momento: se espera a ver si ha sido eso.
    Timer {
        id: sinFoco

        interval: 200
        onTriggered: {
            if (Qt.application.state === Qt.ApplicationActive || !barra.visible)
                return;
            barra.volver = barra.ocupada;
            barra.hideBar();
        }
    }

    onActiveChanged: {
        if (active) {
            sinFoco.stop();
            despedida.stop();
            aviso = false;
            seleccionado.look();
        } else if (visible) {
            sinFoco.restart();
        }
    }

    Shortcut {
        sequences: [StandardKey.Cancel]
        onActivated: barra.dismiss()
    }

    Kirigami.ShadowedRectangle {
        id: caja

        anchors.fill: parent
        anchors.margins: barra.margen
        implicitHeight: columna.implicitHeight

        HoverHandler {
            id: encima
        }

        Kirigami.Theme.inherit: false
        Kirigami.Theme.colorSet: Kirigami.Theme.View
        radius: Kirigami.Units.gridUnit * 0.75
        color: Kirigami.Theme.backgroundColor
        border.width: 1
        border.color: Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.textColor, 0.25)
        shadow.size: barra.margen
        shadow.yOffset: 2
        shadow.color: Qt.rgba(0, 0, 0, 0.35)

        ColumnLayout {
            id: columna

            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            spacing: 0

            RowLayout {
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.largeSpacing
                Layout.leftMargin: Kirigami.Units.gridUnit
                spacing: Kirigami.Units.largeSpacing

                Kirigami.Icon {
                    source: "dialog-messages"
                    implicitWidth: Kirigami.Units.iconSizes.medium
                    implicitHeight: Kirigami.Units.iconSizes.medium
                }

                QQC2.TextField {
                    id: input

                    Layout.fillWidth: true
                    background: null
                    font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.4
                    placeholderText: chat.ocupado && chat.preguntando ? i18n("Pensando…") : i18n("Pregunta o pide algo…")
                    enabled: !barra.ocupada
                    maximumLength: 4000
                    focus: true
                    onAccepted: barra.send()
                    Accessible.name: i18n("Pregunta para el asistente")
                }

                QQC2.ToolButton {
                    visible: chat.ocupado && chat.preguntando
                    text: i18n("Cancelar")
                    icon.name: "dialog-cancel"
                    onClicked: chat.cancel()
                }
            }

            TextoSeleccionado {
                id: seleccionado

                Layout.fillWidth: true
                altoMaximo: Screen.height * 0.4
                permitido: !chat.ocupado
                onTerminado: input.forceActiveFocus()
                onOcupadoChanged: {
                    if (!ocupado && barra.volver)
                        Qt.callLater(barra.showNotice);
                }
            }

            Kirigami.Separator {
                Layout.fillWidth: true
                visible: !chat.vacia
            }

            QQC2.ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(chat.contentHeight + chat.topMargin + chat.bottomMargin, Screen.height * 0.5)
                visible: !chat.vacia

                Conversacion {
                    id: chat

                    clip: true
                    activeFocusOnTab: true
                    // Con pocos mensajes, todos creados: así se sabe lo que ocupan.
                    cacheBuffer: 2000
                    onTerminado: input.forceActiveFocus()
                    onOcupadoChanged: {
                        // Después de que llegue la respuesta, que es justo detrás.
                        if (!ocupado && barra.volver)
                            Qt.callLater(barra.showNotice);
                    }
                }
            }

            Kirigami.InlineMessage {
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.largeSpacing
                visible: chat.lenta || seleccionado.lento
                text: i18n("Sigue pensando. Si llevabas un rato sin usarla, la IA se está cargando: en un equipo modesto puede tardar unos minutos. Puedes cancelar cuando quieras.")
            }

            RowLayout {
                id: pie

                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.smallSpacing
                Layout.leftMargin: Kirigami.Units.gridUnit
                visible: !chat.vacia

                QQC2.Label {
                    Layout.fillWidth: true
                    text: !barra.active ? i18n("Meta+Espacio para contestar") : chat.ocupado && chat.preguntando ? i18n("Esc para cancelar") : i18n("Esc para cerrar")
                    font: Kirigami.Theme.smallFont
                    opacity: 0.7
                }

                QQC2.ToolButton {
                    text: i18n("Seguir en el Asistente")
                    icon.name: "window-new"
                    enabled: !chat.ocupado
                    onClicked: opener.open(barra, chat.nombre)
                }
            }
        }

        // Un clic en el aviso es entrar en la barra, también si da en un botón de un mensaje.
        // Encima de todo, porque los textos y los botones se quedan con el clic.
        Item {
            anchors.fill: columna
            anchors.bottomMargin: pie.visible ? columna.height - pie.y : 0

            TapHandler {
                enabled: barra.aviso
                onTapped: Qt.callLater(barra.showBar)
            }
        }
    }
}
