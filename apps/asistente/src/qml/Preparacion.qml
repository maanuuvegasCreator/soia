// Cuánto falta para poder usar la IA (f9-bienvenida): en la bienvenida y en la conversación vacía.
// Con la IA lista no se ve.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

ColumnLayout {
    id: aviso

    required property PreparationControl preparacion

    readonly property bool descargando: preparacion.phase === "descargando"
    // Descargado entero: falta comprobar que es el modelo firmado.
    readonly property bool comprobando: descargando && preparacion.progress >= 1

    function texto() {
        const tamano = Number(preparacion.totalGb).toLocaleString(Qt.locale(), "f", 1);
        switch (preparacion.phase) {
        case "descargando":
            if (comprobando)
                return i18n("Preparando la IA: comprobando lo descargado…");
            if (preparacion.minutesLeft < 0)
                return i18n("Preparando la IA: descargando %1 GB. Puedes usar el equipo mientras tanto.", tamano);
            return i18np("Preparando la IA: queda 1 minuto. Puedes usar el equipo mientras tanto.", "Preparando la IA: quedan unos %1 minutos. Puedes usar el equipo mientras tanto.", Math.max(1, preparacion.minutesLeft));
        case "esperando":
            return i18n("La IA se descarga sola en unos minutos (%1 GB). Puedes usar el equipo mientras tanto.", tamano);
        case "sin_internet":
            return i18n("Conéctate a internet para descargar la IA (%1 GB). Solo hace falta una vez: después funciona sin conexión.", tamano);
        case "red_medida":
            return i18n("Tu conexión tiene límite de datos. La IA (%1 GB) se descargará cuando te conectes a otra red.", tamano);
        case "no_cabe":
            return i18n("Este equipo no tiene memoria suficiente para la IA. Todo lo demás funciona igual.");
        case "apagada":
            return i18n("La IA está apagada. Puedes encenderla aquí o en el Centro de S.O.I.A.");
        default:
            return "";
        }
    }

    visible: preparacion.pending
    spacing: Kirigami.Units.smallSpacing

    RowLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Icon {
            Layout.alignment: Qt.AlignTop
            source: aviso.descargando || aviso.preparacion.phase === "esperando" ? "download-symbolic" : "help-about-symbolic"
            isMask: true
            color: Kirigami.Theme.focusColor
            implicitWidth: Kirigami.Units.iconSizes.smallMedium
            implicitHeight: Kirigami.Units.iconSizes.smallMedium
        }

        QQC2.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: aviso.texto()
            Accessible.role: Accessible.StaticText
            Accessible.name: text
        }
    }

    QQC2.ProgressBar {
        Layout.fillWidth: true
        visible: aviso.descargando
        indeterminate: aviso.comprobando || aviso.preparacion.progress <= 0
        value: aviso.preparacion.progress
        Accessible.name: i18n("Descarga de la IA")
    }

    QQC2.Button {
        Layout.alignment: Qt.AlignRight
        visible: aviso.preparacion.phase === "apagada"
        enabled: !aviso.preparacion.switching
        text: i18n("Encender la IA")
        icon.name: "system-run"
        onClicked: aviso.preparacion.turnOn()
    }
}
