// Ajustes de apariencia del Dock. Cada cfg_* se guarda en la opción del mismo nombre
// (contents/config/main.xml) al pulsar Aplicar.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM
import org.kde.kquickcontrols as KQuickControls

KCM.SimpleKCM {
    id: page

    property string cfg_position
    property int cfg_screenMode
    property alias cfg_showTrash: showTrash.checked
    property alias cfg_iconSize: iconSize.value
    property alias cfg_iconSpacing: iconSpacing.value
    property alias cfg_maxZoom: maxZoom.value
    property alias cfg_zoomSpread: zoomSpread.value
    property alias cfg_floatingMargin: floatingMargin.value
    property int cfg_backgroundStyle
    property alias cfg_backgroundOpacity: backgroundOpacity.value
    property alias cfg_useCustomColor: useCustomColor.checked
    property alias cfg_backgroundColor: backgroundColor.color
    property alias cfg_cornerRadius: cornerRadius.value
    property alias cfg_showBorder: showBorder.checked
    property alias cfg_showLabels: showLabels.checked
    property alias cfg_showIndicators: showIndicators.checked

    // Número con coma decimal, como se escribe en español.
    function decimal(value, digits) {
        return Number(value).toLocaleString(Qt.locale(), "f", digits);
    }

    Kirigami.FormLayout {
        QQC2.ComboBox {
            id: position
            Kirigami.FormData.label: i18n("Posición en la pantalla:")
            textRole: "text"
            valueRole: "value"
            model: [
                { text: i18n("Abajo"), value: "bottom" },
                { text: i18n("Izquierda"), value: "left" },
                { text: i18n("Derecha"), value: "right" }
            ]
            Component.onCompleted: currentIndex = Math.max(0, indexOfValue(page.cfg_position))
            onActivated: page.cfg_position = currentValue
        }

        QQC2.ComboBox {
            Kirigami.FormData.label: i18n("Pantallas:")
            model: [i18n("Solo en la pantalla principal"), i18n("En todas las pantallas")]
            Component.onCompleted: currentIndex = page.cfg_screenMode
            onActivated: page.cfg_screenMode = currentIndex
        }

        Item {
            Kirigami.FormData.isSection: true
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Tamaño de los iconos:")
            QQC2.Slider {
                id: iconSize
                from: 24
                to: 128
                stepSize: 2
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 px", iconSize.value)
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Aumento al pasar el ratón:")
            QQC2.Slider {
                id: maxZoom
                from: 1.0
                to: 3.0
                stepSize: 0.1
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: maxZoom.value <= 1.001 ? i18n("Sin aumento") : i18n("×%1", page.decimal(maxZoom.value, 1))
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Alcance del aumento:")
            enabled: maxZoom.value > 1.001
            QQC2.Slider {
                id: zoomSpread
                from: 1.0
                to: 5.0
                stepSize: 0.5
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 iconos a cada lado", page.decimal(zoomSpread.value, 1))
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Separación entre iconos:")
            QQC2.Slider {
                id: iconSpacing
                from: 0
                to: 40
                stepSize: 2
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 px", iconSpacing.value)
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Distancia al borde:")
            QQC2.Slider {
                id: floatingMargin
                from: 0
                to: 40
                stepSize: 1
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 px", floatingMargin.value)
            }
        }

        Item {
            Kirigami.FormData.isSection: true
        }

        QQC2.ComboBox {
            id: backgroundStyle
            Kirigami.FormData.label: i18n("Fondo:")
            model: [i18n("Translúcido"), i18n("Opaco"), i18n("Sin fondo")]
            Component.onCompleted: currentIndex = page.cfg_backgroundStyle
            onActivated: page.cfg_backgroundStyle = currentIndex
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Opacidad del fondo:")
            enabled: backgroundStyle.currentIndex === 0
            QQC2.Slider {
                id: backgroundOpacity
                from: 10
                to: 100
                stepSize: 1
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 %", backgroundOpacity.value)
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Color del fondo:")
            enabled: backgroundStyle.currentIndex !== 2
            QQC2.CheckBox {
                id: useCustomColor
                text: i18n("Personalizado")
            }
            KQuickControls.ColorButton {
                id: backgroundColor
                enabled: useCustomColor.checked
                dialogTitle: i18n("Color del fondo del Dock")
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Esquinas redondeadas:")
            enabled: backgroundStyle.currentIndex !== 2
            QQC2.Slider {
                id: cornerRadius
                from: 0
                to: 60
                stepSize: 1
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 %", cornerRadius.value)
            }
        }

        QQC2.CheckBox {
            id: showBorder
            Kirigami.FormData.label: i18n("Detalles:")
            enabled: backgroundStyle.currentIndex !== 2
            text: i18n("Borde fino alrededor del Dock")
        }

        QQC2.CheckBox {
            id: showLabels
            text: i18n("Nombre de la app al pasar el ratón")
        }

        QQC2.CheckBox {
            id: showIndicators
            text: i18n("Punto bajo las apps abiertas")
        }

        QQC2.CheckBox {
            id: showTrash
            text: i18n("Papelera al final del Dock")
        }
    }
}
