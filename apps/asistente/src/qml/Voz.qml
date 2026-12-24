// Voz (decisión 51): la voz y la escucha no vienen descargadas. Aquí se ve que existen, cuánto
// ocupan y se activan con un botón; también se desactivan (y se borran) y se elige si las
// respuestas se leen en voz alta. El micrófono solo graba cuando se pulsa su botón.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.ScrollablePage {
    id: page

    // El control de voz de la ventana (uno para toda la app).
    required property VoiceControl voz
    property string aviso: ""

    readonly property var estado: voz.status
    readonly property bool leido: estado.activada !== undefined
    readonly property var salida: estado.voz || {}
    readonly property var entrada: estado.escucha || {}
    readonly property int total: (salida.tamano_mib || 0) + (entrada.tamano_mib || 0)
    readonly property bool completa: voz.speechReady && voz.listenReady

    function linea(parte, nombre) {
        if (!parte.nivel)
            return i18n("%1: no cabe en este equipo (%2)", nombre, parte.motivo || "");
        const hecho = parte.instalada ? i18n("descargada") : (estado.activada ? i18n("pendiente de descargar") : i18n("sin descargar"));
        return i18n("%1: %2, %3 MiB, %4", nombre, parte.voz || parte.modelo || parte.nivel, parte.tamano_mib, hecho);
    }

    title: i18n("Voz")

    Component.onCompleted: voz.refresh()

    // Al acabar la descarga, el aviso de que está en marcha ya no es verdad (como en Búsqueda).
    onCompletaChanged: {
        if (completa && aviso.length > 0)
            aviso = i18n("La voz ya está lista.");
    }

    Connections {
        target: page.voz

        function onNotice(message) {
            page.aviso = message;
        }
    }

    // Mientras se descarga, se mira cada 5 s si ya está.
    Timer {
        interval: 5000
        repeat: true
        running: page.visible && page.estado.activada === true && !page.completa
        onTriggered: page.voz.refresh()
    }

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: i18n("Puedes hablarle al asistente y que te lea sus respuestas. La voz no viene instalada: si la activas, el equipo descarga dos modelos firmados por SOIA (uno para hablar y otro para escuchar). Todo funciona en este equipo: el micrófono solo graba cuando pulsas su botón y ni tu voz ni lo que dices salen de él.")
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: text.length > 0
            type: Kirigami.MessageType.Information
            text: page.aviso
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.estado.ia_apagada === true
            type: Kirigami.MessageType.Warning
            text: i18n("La IA está apagada. Enciéndela para usar la voz.")
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: page.estado.activada === true && !page.completa && page.estado.red_medida === true
            type: Kirigami.MessageType.Warning
            text: i18n("Estás conectado a una red con límite de datos: la voz se descargará cuando te conectes a una red sin límite.")
        }

        RowLayout {
            Layout.fillWidth: true
            visible: page.estado.activada === true && !page.completa && page.estado.red_medida !== true
            spacing: Kirigami.Units.smallSpacing

            QQC2.BusyIndicator {
                running: parent.visible
            }

            QQC2.Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: i18n("Descargando la voz (%1 MiB) en segundo plano. Puedes seguir usando el asistente y cerrar esta ventana.", page.total)
            }
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: !page.leido
            wrapMode: Text.Wrap
            text: i18n("Comprobando…")
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: page.leido
            wrapMode: Text.Wrap
            text: page.linea(page.salida, i18n("Voz")) + "\n" + page.linea(page.entrada, i18n("Escucha"))
        }

        QQC2.Button {
            id: activar

            visible: page.leido && page.estado.activada !== true
            enabled: !page.voz.changing && page.estado.ia_apagada !== true && page.total > 0
            text: i18n("Activar la voz (descarga %1 MiB)", page.total)
            icon.name: "audio-input-microphone"
            onClicked: page.voz.activate()
        }

        QQC2.Button {
            visible: page.leido && page.estado.activada === true
            enabled: !page.voz.changing
            text: i18n("Desactivar la voz y borrar sus modelos")
            icon.name: "edit-delete"
            onClicked: page.voz.deactivate()
        }

        QQC2.Switch {
            Layout.fillWidth: true
            enabled: page.voz.speechReady
            text: i18n("Leer las respuestas en voz alta")
            checked: page.voz.readAloud
            onToggled: page.voz.readAloud = checked
            Accessible.description: i18n("Con la voz descargada, el asistente lee cada respuesta. Esc la para.")
        }

        QQC2.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            visible: page.leido && !!(page.salida.atribucion || page.entrada.atribucion)
            opacity: 0.8
            text: i18n("Créditos: %1", [page.salida.atribucion, page.entrada.atribucion].filter(a => !!a).join(" · "))
        }
    }
}
