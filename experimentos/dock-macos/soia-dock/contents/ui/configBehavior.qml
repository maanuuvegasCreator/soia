// Ajustes de comportamiento del Dock. Cada cfg_* se guarda en la opción del mismo nombre
// (contents/config/main.xml) al pulsar Aplicar.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    id: page

    property real cfg_animationSpeed
    property alias cfg_bounceOnLaunch: bounceOnLaunch.checked
    property alias cfg_bounceHeight: bounceHeight.value
    property alias cfg_bounceOnAttention: bounceOnAttention.checked
    property alias cfg_autoHide: autoHide.checked
    property alias cfg_clickMinimizes: clickMinimizes.checked
    property alias cfg_groupWindows: groupWindows.checked
    property alias cfg_showOnlyCurrentDesktop: showOnlyCurrentDesktop.checked
    property alias cfg_showOnlyCurrentActivity: showOnlyCurrentActivity.checked

    Kirigami.FormLayout {
        QQC2.ComboBox {
            id: animationSpeed
            Kirigami.FormData.label: i18n("Velocidad de las animaciones:")
            textRole: "text"
            valueRole: "value"
            // Es un factor de duración: menos es más rápido.
            model: [
                { text: i18n("Muy rápida"), value: 0.5 },
                { text: i18n("Rápida"), value: 0.75 },
                { text: i18n("Normal"), value: 1.0 },
                { text: i18n("Lenta"), value: 1.5 },
                { text: i18n("Muy lenta"), value: 2.0 }
            ]
            Component.onCompleted: {
                let best = 2;
                for (let i = 0; i < model.length; ++i) {
                    if (Math.abs(model[i].value - page.cfg_animationSpeed) < Math.abs(model[best].value - page.cfg_animationSpeed)) {
                        best = i;
                    }
                }
                currentIndex = best;
            }
            onActivated: page.cfg_animationSpeed = currentValue
        }

        QQC2.Label {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
            text: i18n("Si desactivas las animaciones en las preferencias del sistema, el Dock tampoco las hace.")
        }

        Item {
            Kirigami.FormData.isSection: true
        }

        QQC2.CheckBox {
            id: bounceOnLaunch
            Kirigami.FormData.label: i18n("Al abrir una app:")
            text: i18n("Su icono rebota mientras arranca")
        }

        QQC2.CheckBox {
            id: bounceOnAttention
            Kirigami.FormData.label: i18n("Si una app pide atención:")
            text: i18n("Su icono rebota tres veces y queda un punto naranja")
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Altura del rebote:")
            enabled: bounceOnLaunch.checked || bounceOnAttention.checked
            QQC2.Slider {
                id: bounceHeight
                from: 10
                to: 120
                stepSize: 5
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 % del icono", bounceHeight.value)
            }
        }

        Item {
            Kirigami.FormData.isSection: true
        }

        QQC2.CheckBox {
            id: autoHide
            Kirigami.FormData.label: i18n("Visibilidad:")
            text: i18n("Ocultar automáticamente")
        }

        QQC2.Label {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
            text: i18n("El Dock aparece al llevar el ratón al borde de la pantalla, y las ventanas pueden ocupar ese espacio.")
        }

        Item {
            Kirigami.FormData.isSection: true
        }

        QQC2.CheckBox {
            id: clickMinimizes
            Kirigami.FormData.label: i18n("Ventanas:")
            text: i18n("Clic en la app que está delante: minimizarla")
        }

        QQC2.CheckBox {
            id: groupWindows
            text: i18n("Un solo icono por aplicación")
        }

        QQC2.CheckBox {
            id: showOnlyCurrentDesktop
            text: i18n("Solo las apps del escritorio virtual actual")
        }

        QQC2.CheckBox {
            id: showOnlyCurrentActivity
            text: i18n("Solo las apps de la actividad actual")
        }

        Item {
            Kirigami.FormData.isSection: true
        }

        QQC2.Label {
            Kirigami.FormData.label: i18n("Apps fijadas:")
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
            wrapMode: Text.WordWrap
            text: i18n("Arrastra un icono por el Dock para cambiarlo de sitio, o usa el botón derecho para mantenerlo en el Dock, quitarlo o moverlo. Arrastra una app desde el menú hasta el Dock para fijarla, y archivos sobre una app para abrirlos con ella o sobre la papelera para tirarlos.")
        }
    }
}
