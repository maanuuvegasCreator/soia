// Página «Comportamiento» de los ajustes: animaciones, clics y qué apps salen.
//
// Cada cfg_* se guarda en la opción del mismo nombre (contents/config/main.xml) al pulsar
// Aplicar. Lo de ocultarse está en la página «Dock» (cada opción, en una sola página).
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    id: page

    property real cfg_animationSpeed
    property bool cfg_bounceOnLaunch
    property int cfg_bounceHeight
    property bool cfg_bounceOnAttention
    property int cfg_middleClickAction
    property bool cfg_wheelCyclesWindows
    property bool cfg_clickMinimizes
    property bool cfg_groupWindows
    property bool cfg_showOnlyCurrentDesktop
    property bool cfg_showOnlyCurrentActivity

    // La velocidad se guarda como factor de duración (menos es más rápido): cinco pasos.
    readonly property var speeds: [0.5, 0.75, 1.0, 1.5, 2.0]
    readonly property var speedNames: [i18n("Muy rápidas"), i18n("Rápidas"), i18n("Normales"), i18n("Lentas"), i18n("Muy lentas")]
    readonly property int speedIndex: {
        let best = 2;
        for (let i = 0; i < speeds.length; ++i) {
            if (Math.abs(speeds[i] - cfg_animationSpeed) < Math.abs(speeds[best] - cfg_animationSpeed)) {
                best = i;
            }
        }
        return best;
    }

    Kirigami.FormLayout {
        Item {
            Kirigami.FormData.isSection: true
            Kirigami.FormData.label: i18n("Animaciones")
        }

        ConfigSlider {
            Kirigami.FormData.label: i18n("Velocidad:")
            accessibleName: i18n("Velocidad de las animaciones")
            from: 0
            to: 4
            stepSize: 1
            value: page.speedIndex
            fromText: i18n("Rápidas")
            toText: i18n("Lentas")
            valueText: page.speedNames[page.speedIndex]
            onEdited: v => page.cfg_animationSpeed = page.speeds[Math.round(v)]
        }

        QQC2.Label {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
            opacity: 0.7
            text: i18n("Si quitas las animaciones en las preferencias del sistema, el Dock tampoco las hace.")
        }

        QQC2.CheckBox {
            Kirigami.FormData.label: i18n("Rebote:")
            text: i18n("Al abrir una app, mientras arranca")
            checked: page.cfg_bounceOnLaunch
            onToggled: {
                page.cfg_bounceOnLaunch = checked;
                checked = Qt.binding(() => page.cfg_bounceOnLaunch);
            }
        }

        QQC2.CheckBox {
            text: i18n("Cuando una app te pide atención (y queda un punto naranja)")
            checked: page.cfg_bounceOnAttention
            onToggled: {
                page.cfg_bounceOnAttention = checked;
                checked = Qt.binding(() => page.cfg_bounceOnAttention);
            }
        }

        ConfigSlider {
            Kirigami.FormData.label: i18n("Altura del rebote:")
            accessibleName: i18n("Altura del rebote")
            enabled: page.cfg_bounceOnLaunch || page.cfg_bounceOnAttention
            from: 10
            to: 120
            stepSize: 5
            value: page.cfg_bounceHeight
            fromText: i18n("Bajo")
            toText: i18n("Alto")
            valueText: i18n("%1 % del icono", page.cfg_bounceHeight)
            onEdited: v => page.cfg_bounceHeight = v
        }

        Item {
            Kirigami.FormData.isSection: true
            Kirigami.FormData.label: i18n("Ratón")
        }

        QQC2.CheckBox {
            Kirigami.FormData.label: i18n("Clic:")
            text: i18n("En la app que ya está delante, minimizarla")
            checked: page.cfg_clickMinimizes
            onToggled: {
                page.cfg_clickMinimizes = checked;
                checked = Qt.binding(() => page.cfg_clickMinimizes);
            }
        }

        QQC2.ComboBox {

            wheelEnabled: false
            Kirigami.FormData.label: i18n("Clic con la rueda:")
            model: [i18n("Abrir otra ventana"), i18n("Cerrar la app"), i18n("Nada")]
            currentIndex: Math.max(0, Math.min(2, page.cfg_middleClickAction))
            onActivated: index => {
                page.cfg_middleClickAction = index;
                currentIndex = Qt.binding(() => Math.max(0, Math.min(2, page.cfg_middleClickAction)));
            }
        }

        QQC2.CheckBox {
            Kirigami.FormData.label: i18n("Girar la rueda:")
            text: i18n("Pasar por las ventanas de la app")
            checked: page.cfg_wheelCyclesWindows
            onToggled: {
                page.cfg_wheelCyclesWindows = checked;
                checked = Qt.binding(() => page.cfg_wheelCyclesWindows);
            }
        }

        Item {
            Kirigami.FormData.isSection: true
            Kirigami.FormData.label: i18n("Qué apps salen")
        }

        QQC2.CheckBox {
            Kirigami.FormData.label: i18n("Iconos:")
            text: i18n("Uno por app (sus ventanas juntas)")
            checked: page.cfg_groupWindows
            onToggled: {
                page.cfg_groupWindows = checked;
                checked = Qt.binding(() => page.cfg_groupWindows);
            }
        }

        QQC2.CheckBox {
            Kirigami.FormData.label: i18n("Solo las de:")
            text: i18n("Este escritorio virtual")
            checked: page.cfg_showOnlyCurrentDesktop
            onToggled: {
                page.cfg_showOnlyCurrentDesktop = checked;
                checked = Qt.binding(() => page.cfg_showOnlyCurrentDesktop);
            }
        }

        QQC2.CheckBox {
            text: i18n("Esta actividad")
            checked: page.cfg_showOnlyCurrentActivity
            onToggled: {
                page.cfg_showOnlyCurrentActivity = checked;
                checked = Qt.binding(() => page.cfg_showOnlyCurrentActivity);
            }
        }

        Item {
            Kirigami.FormData.isSection: true
            Kirigami.FormData.label: i18n("Trucos")
        }

        QQC2.Label {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
            wrapMode: Text.WordWrap
            text: i18n("• Arrastra un icono por el Dock para cambiarlo de sitio.\n• Arrastra una app desde el menú hasta el Dock para dejarla fija.\n• Suelta archivos sobre una app para abrirlos con ella, o sobre la papelera para tirarlos.\n• Botón derecho sobre un icono: sus ventanas, mantenerlo en el Dock o quitarlo.")
        }
    }
}
