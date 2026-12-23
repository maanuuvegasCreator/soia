// Versiones del sistema (f8-volver-atras, decisión 66): cuál hay, si hay una nueva preparada y
// cómo volver a la anterior. Volver no toca los archivos de la persona, pide contraseña, se puede
// cancelar antes de reiniciar y deja en pausa las actualizaciones para que no la deshagan.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.ScrollablePage {
    id: page

    // El control de las versiones de la ventana (uno para toda la app).
    required property UpdateControl versiones
    property string aviso: ""
    property bool avisoError: false

    readonly property var estado: versiones.status
    readonly property bool leido: !!estado.actual
    readonly property var otra: estado.otra || null
    // La próxima vez arrancará la otra versión.
    readonly property bool cambia: estado.cambia === true && !!otra
    // La otra es la más nueva: la persona ya ha vuelto atrás.
    readonly property bool otraMasNueva: leido && !!otra && otra.fecha > estado.actual.fecha
    readonly property bool enPausa: (estado.pausa_hasta || 0) > 0

    function dia(segundos) {
        return new Date(segundos * 1000).toLocaleDateString(Qt.locale(), i18nc("formato de fecha de Qt", "d 'de' MMMM 'de' yyyy"));
    }

    function nombre(ficha) {
        return i18nc("fecha (número de versión)", "%1 (%2)", dia(ficha.fecha), ficha.version);
    }

    title: i18n("Actualizaciones")

    Component.onCompleted: versiones.refresh()

    Connections {
        target: page.versiones

        function onNotice(message, error) {
            page.aviso = message;
            page.avisoError = error;
        }
    }

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: i18n("El sistema se actualiza solo, en segundo plano, y guarda siempre la versión anterior por si algo va mal. Una versión nueva se estrena cuando reinicias, nunca antes.")
        }

        Kirigami.InlineMessage {
            Layout.fillWidth: true
            visible: text.length > 0
            type: page.avisoError ? Kirigami.MessageType.Error : Kirigami.MessageType.Information
            text: page.aviso
            Accessible.role: Accessible.AlertMessage
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: !page.leido
            wrapMode: Text.Wrap
            text: page.versiones.unavailable ? i18n("No se ha podido comprobar la versión de este sistema.") : i18n("Comprobando…")
        }

        Kirigami.Heading {
            Layout.fillWidth: true
            Layout.topMargin: Kirigami.Units.largeSpacing
            visible: page.leido
            level: 3
            text: i18n("La versión que estás usando")
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: page.leido
            wrapMode: Text.Wrap
            text: page.leido ? page.nombre(page.estado.actual) : ""
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: page.leido && !!page.estado.preparada
            wrapMode: Text.Wrap
            text: page.estado.preparada ? i18n("Hay una versión nueva preparada: %1. Se estrena la próxima vez que reinicies.", page.nombre(page.estado.preparada)) : ""
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: page.leido && page.enPausa
            wrapMode: Text.Wrap
            text: i18n("Las actualizaciones del sistema están en pausa hasta el %1, para no devolverte a la versión que te daba problemas. Las aplicaciones se siguen actualizando.", page.dia(page.estado.pausa_hasta || 0))
        }

        QQC2.Button {
            visible: page.leido && page.enPausa && !page.cambia
            enabled: !page.versiones.changing
            text: i18n("Volver a actualizar ya")
            icon.name: "system-software-update"
            onClicked: page.versiones.resume()
        }

        Kirigami.Heading {
            Layout.fillWidth: true
            Layout.topMargin: Kirigami.Units.largeSpacing
            visible: page.leido
            level: 3
            text: page.otraMasNueva ? i18n("La versión más nueva") : i18n("La versión anterior")
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: page.leido
            wrapMode: Text.Wrap
            text: page.otra ? page.nombre(page.otra) : i18n("Todavía no hay ninguna guardada: este equipo no se ha actualizado desde que se instaló.")
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: !!page.otra && !page.cambia
            wrapMode: Text.Wrap
            text: page.otraMasNueva ? i18n("Es de la que volviste. Puedes darle otra oportunidad cuando quieras.") : i18n("Si algo va mal desde la última actualización, puedes volver a ella. Tus documentos, tus fotos y tus aplicaciones no se tocan. Los ajustes del sistema que hayas cambiado desde entonces, como una red wifi nueva, una impresora o tu contraseña, vuelven a como estaban.")
        }

        QQC2.Button {
            visible: !!page.otra && !page.cambia
            enabled: !page.versiones.changing
            text: page.otraMasNueva ? i18n("Usar la versión más nueva") : i18n("Volver a la versión anterior")
            icon.name: page.otraMasNueva ? "edit-redo" : "edit-undo"
            onClicked: page.versiones.goBack()
        }

        QQC2.Label {
            Layout.fillWidth: true
            visible: page.cambia
            wrapMode: Text.Wrap
            font.weight: Font.DemiBold
            text: i18n("Arrancará con esta versión la próxima vez que reinicies.")
        }

        RowLayout {
            visible: page.cambia
            spacing: Kirigami.Units.smallSpacing

            QQC2.Button {
                enabled: !page.versiones.changing
                text: i18n("Reiniciar…")
                icon.name: "system-reboot"
                onClicked: page.versiones.askRestart()
            }

            QQC2.Button {
                enabled: !page.versiones.changing
                text: i18n("Cancelar y seguir en esta")
                icon.name: "dialog-cancel"
                onClicked: page.versiones.stay()
            }
        }
    }
}
