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
    property bool cfg_autoHide
    property bool cfg_dodgeWindows
    property alias cfg_hideDelay: hideDelay.value
    property alias cfg_revealDelay: revealDelay.value
    property int cfg_middleClickAction
    property alias cfg_wheelCyclesWindows: wheelCyclesWindows.checked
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
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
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

        // Tres modos guardados en dos opciones: autoHide y dodgeWindows.
        QQC2.ComboBox {
            id: visibility
            Kirigami.FormData.label: i18n("Visibilidad:")
            model: [i18n("Siempre visible"), i18n("Ocultar automáticamente"), i18n("Ocultar si una ventana lo tapa")]
            Component.onCompleted: currentIndex = !page.cfg_autoHide ? 0 : (page.cfg_dodgeWindows ? 2 : 1)
            onActivated: {
                page.cfg_autoHide = currentIndex > 0;
                page.cfg_dodgeWindows = currentIndex === 2;
            }
        }

        QQC2.Label {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
            text: visibility.currentIndex === 0 ? i18n("Las ventanas maximizadas no se meten debajo del Dock.")
                : visibility.currentIndex === 1 ? i18n("El Dock aparece al llevar el ratón al borde de la pantalla, y las ventanas pueden ocupar ese espacio.")
                : i18n("El Dock se ve mientras ninguna ventana ocupe su sitio; si una lo tapa, se esconde y aparece al llevar el ratón al borde.")
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Espera para ocultarse:")
            enabled: visibility.currentIndex > 0
            QQC2.Slider {
                id: hideDelay
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
                from: 100
                to: 3000
                stepSize: 100
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 s", Number(hideDelay.value / 1000).toLocaleString(Qt.locale(), "f", 1))
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Espera para aparecer:")
            enabled: visibility.currentIndex > 0
            QQC2.Slider {
                id: revealDelay
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
                from: 0
                to: 1500
                stepSize: 100
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: revealDelay.value === 0 ? i18n("Al instante") : i18n("%1 s", Number(revealDelay.value / 1000).toLocaleString(Qt.locale(), "f", 1))
            }
        }

        Item {
            Kirigami.FormData.isSection: true
        }

        QQC2.CheckBox {
            id: clickMinimizes
            Kirigami.FormData.label: i18n("Ventanas:")
            text: i18n("Clic en la app que está delante: minimizarla")
        }

        QQC2.ComboBox {
            Kirigami.FormData.label: i18n("Clic central:")
            model: [i18n("Abrir otra ventana"), i18n("Cerrar la app"), i18n("Nada")]
            Component.onCompleted: currentIndex = Math.max(0, Math.min(2, page.cfg_middleClickAction))
            onActivated: page.cfg_middleClickAction = currentIndex
        }

        QQC2.CheckBox {
            id: wheelCyclesWindows
            Kirigami.FormData.label: i18n("Rueda del ratón:")
            text: i18n("Pasar por las ventanas de la app")
        }

        QQC2.CheckBox {
            id: groupWindows
            Kirigami.FormData.label: i18n("Iconos:")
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
