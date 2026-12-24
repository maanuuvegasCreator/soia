// Rutinas (f6-automatizaciones) y recordatorios (f10-recordatorios), en la misma lista: de un
// recordatorio solo se puede ver cuándo toca y quitarlo.
//
// Rutinas: lo que el asistente hace solo cada día, semana o mes. Se
// crean pidiéndoselo al asistente (con confirmación); aquí se ven, se ejecutan ya, se pausan
// y se quitan (f6-rutinas-mejoras). Lo que ya hicieron está en el Historial, con «Deshacer».
// Aquí también se apagan las sugerencias de rutinas (decisión 49), con un interruptor que se
// maneja con el teclado (f2-menu-teclado).
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.ScrollablePage {
    id: page

    property var rutinas: []
    property string aviso: ""
    property bool avisoError: false
    // Lo pone la ventana con lo que dice el agente; al cambiarlo se avisa con la señal.
    property bool sugerenciasActivadas: true

    signal sugerenciasCambiadas(bool activadas)

    title: i18n("Rutinas y recordatorios")

    Component.onCompleted: client.requestRoutines()

    AgentClient {
        id: client

        onReplied: reply => {
            if (reply.rutinas !== undefined) {
                const avisos = (reply.recordatorios || []).map(r => Object.assign({
                        esAviso: true
                    }, r));
                page.rutinas = avisos.concat(reply.rutinas);
                return;
            }
            page.aviso = reply.respuesta || "";
            page.avisoError = !!reply.error;
            if (reply.hecho && reply.hecho.se_puede_deshacer)
                page.aviso += " " + i18n("Lo puedes deshacer en el Historial.");
            if (!reply.error)
                client.requestRoutines(); // tras quitar, pausar o ejecutar, se vuelve a leer
        }
        onFailed: message => {
            page.aviso = message;
            page.avisoError = true;
        }
    }

    // Mientras la página está abierta, se relee cada minuto: «Próxima vez» cambia sola
    // cuando una rutina se ejecuta.
    Timer {
        interval: 60000
        repeat: true
        running: page.visible
        onTriggered: {
            if (client.busy)
                return;
            if (!page.avisoError)
                page.aviso = ""; // el aviso de éxito ya no hace falta y puede estar desfasado
            client.requestRoutines();
        }
    }

    header: ColumnLayout {
        spacing: 0

        QQC2.Switch {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.smallSpacing
            text: i18n("Proponerme rutinas según mi uso")
            checked: page.sugerenciasActivadas
            Accessible.description: i18n("El asistente mira en tu historial lo que sueles hacer y te propone hacerlo solo. Se calcula en este equipo.")
            onToggled: {
                page.sugerenciasCambiadas(checked);
                checked = Qt.binding(() => page.sugerenciasActivadas);
            }

            QQC2.ToolTip.text: Accessible.description
            QQC2.ToolTip.visible: hovered || visualFocus
            QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.aviso.length > 0
            type: page.avisoError ? Kirigami.MessageType.Error : Kirigami.MessageType.Positive
            text: page.aviso
        }
    }

    ListView {
        id: lista

        model: page.rutinas
        // Se recorre con ↑ y ↓; con Tab se llega a los botones de cada una.
        activeFocusOnTab: true
        Accessible.role: Accessible.List
        Accessible.name: page.title

        delegate: QQC2.ItemDelegate {
            id: fila

            required property var modelData
            readonly property bool esAviso: modelData.esAviso === true

            width: ListView.view.width
            highlighted: activeFocus
            Accessible.name: fila.modelData.nombre
            Accessible.description: cuando.text
            contentItem: ColumnLayout {
                spacing: Kirigami.Units.smallSpacing

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0

                    QQC2.Label {
                        Layout.fillWidth: true
                        text: fila.modelData.nombre
                        textFormat: Text.PlainText
                        font.bold: true
                        wrapMode: Text.Wrap
                    }
                    QQC2.Label {
                        id: cuando

                        Layout.fillWidth: true
                        text: fila.esAviso ? i18n("Recordatorio: %1", fila.modelData.cuando) : fila.modelData.pausada ? i18n("Rutina: %1. En pausa: no se hará hasta que la reactives.", fila.modelData.cuando) : i18n("Rutina: %1. Próxima vez: %2", fila.modelData.cuando, Qt.formatDateTime(new Date(fila.modelData.proxima), Qt.DefaultLocaleShortDate))
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        opacity: 0.7
                    }
                }

                RowLayout {
                    Layout.alignment: Qt.AlignRight
                    spacing: Kirigami.Units.smallSpacing

                    QQC2.Button {
                        visible: !fila.esAviso
                        text: i18n("Ejecutar ahora")
                        icon.name: "media-playback-start"
                        enabled: !client.busy
                        Accessible.description: i18n("Hacer ahora la rutina %1", fila.modelData.nombre)
                        onClicked: client.runRoutine(fila.modelData.id)
                    }

                    QQC2.Button {
                        visible: !fila.esAviso
                        text: fila.modelData.pausada ? i18n("Reactivar") : i18n("Pausar")
                        icon.name: fila.modelData.pausada ? "media-playback-start" : "media-playback-pause"
                        enabled: !client.busy
                        Accessible.description: fila.modelData.pausada ? i18n("Reactivar la rutina %1", fila.modelData.nombre) : i18n("Pausar la rutina %1", fila.modelData.nombre)
                        onClicked: fila.modelData.pausada ? client.resumeRoutine(fila.modelData.id) : client.pauseRoutine(fila.modelData.id)
                    }

                    QQC2.Button {
                        text: i18n("Quitar")
                        icon.name: "edit-delete-remove"
                        enabled: !client.busy
                        Accessible.description: fila.esAviso ? i18n("Quitar el recordatorio %1", fila.modelData.nombre) : i18n("Quitar la rutina %1", fila.modelData.nombre)
                        onClicked: client.removeRoutine(fila.modelData.id)
                    }
                }
            }
        }

        Kirigami.PlaceholderMessage {
            anchors.centerIn: parent
            width: parent.width - Kirigami.Units.gridUnit * 4
            visible: lista.count === 0 && !client.busy
            icon.name: "view-calendar-tasks"
            text: i18n("No hay rutinas ni recordatorios")
            explanation: i18n("Pídeme que te avise de algo («recuérdame a las 6 llamar al médico») o que haga algo cada cierto tiempo («cada viernes a las 18:00, limpia Descargas»): te pediré permiso y aparecerá aquí.")
        }
    }
}
