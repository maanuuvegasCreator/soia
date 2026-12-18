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
    property alias cfg_glassOpacity: glassOpacity.value
    property alias cfg_cursorGlow: cursorGlow.checked
    property alias cfg_glassBlur: glassBlur.value
    property alias cfg_glassRefraction: glassRefraction.value
    property alias cfg_showShadow: showShadow.checked
    property alias cfg_barPadding: barPadding.value
    property int cfg_indicatorStyle
    property int cfg_indicatorColor
    property alias cfg_indicatorCustomColor: indicatorCustomColor.color
    property alias cfg_hoverHighlight: hoverHighlight.checked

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
            model: [i18n("Solo en la pantalla de la barra superior"), i18n("En todas las pantallas")]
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
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
                from: 24
                to: 128
                stepSize: 2
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 px", iconSize.value)
            }
        }
        QQC2.Label {
            text: i18n("Si el Dock no cabe en la pantalla, los iconos se reducen solos.")
            font: Kirigami.Theme.smallFont
            opacity: 0.7
            wrapMode: Text.Wrap
            Layout.maximumWidth: Kirigami.Units.gridUnit * 20
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Aumento al pasar el ratón:")
            QQC2.Slider {
                id: maxZoom
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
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
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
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
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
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
            Kirigami.FormData.label: i18n("Relleno de la barra:")
            QQC2.Slider {
                id: barPadding
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
                from: 6
                to: 40
                stepSize: 1
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 % del icono", barPadding.value)
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Distancia al borde:")
            QQC2.Slider {
                id: floatingMargin
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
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
            // El índice es el valor guardado: 0 translúcido, 1 opaco, 2 sin fondo, 3 cristal.
            model: [i18n("Translúcido"), i18n("Opaco"), i18n("Sin fondo"), i18n("Cristal líquido")]
            Component.onCompleted: currentIndex = Math.max(0, Math.min(3, page.cfg_backgroundStyle))
            onActivated: page.cfg_backgroundStyle = currentIndex
        }

        QQC2.Label {
            visible: backgroundStyle.currentIndex === 3
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
            text: i18n("Como el cristal de macOS: deja ver el fondo de escritorio desenfocado, lo curva en el borde y refleja la luz. Si una ventana pasa por detrás, se esmerila.")
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Tono del cristal:")
            visible: backgroundStyle.currentIndex === 3
            QQC2.Slider {
                id: glassOpacity
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
                from: 5
                to: 100
                stepSize: 1
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 %", glassOpacity.value)
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Desenfoque:")
            visible: backgroundStyle.currentIndex === 3
            QQC2.Slider {
                id: glassBlur
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
                from: 0
                to: 100
                stepSize: 5
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 %", glassBlur.value)
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Refracción del borde:")
            visible: backgroundStyle.currentIndex === 3
            QQC2.Slider {
                id: glassRefraction
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
                from: 0
                to: 100
                stepSize: 5
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            }
            QQC2.Label {
                text: i18n("%1 %", glassRefraction.value)
            }
        }

        QQC2.CheckBox {
            id: cursorGlow
            visible: backgroundStyle.currentIndex === 3
            text: i18n("Reflejo que sigue al ratón")
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Opacidad del fondo:")
            visible: backgroundStyle.currentIndex !== 3
            enabled: backgroundStyle.currentIndex === 0
            QQC2.Slider {
                id: backgroundOpacity
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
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
            Kirigami.FormData.label: backgroundStyle.currentIndex === 3 ? i18n("Tono del cristal:") : i18n("Color del fondo:")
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
                // Valores redondos sin la regla de marcas que Breeze dibuja con snapMode.
                onMoved: value = from + Math.round((value - from) / stepSize) * stepSize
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
            text: backgroundStyle.currentIndex === 3 ? i18n("Borde de luz alrededor del Dock") : i18n("Borde fino alrededor del Dock")
        }

        QQC2.CheckBox {
            id: showShadow
            enabled: backgroundStyle.currentIndex === 0 || backgroundStyle.currentIndex === 1
            text: i18n("Sombra suave alrededor del Dock")
        }

        QQC2.Label {
            visible: showShadow.checked && showShadow.enabled
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
            text: i18n("La sombra necesita un margen transparente alrededor del Dock que no deja pasar clics.")
        }

        QQC2.CheckBox {
            id: hoverHighlight
            text: i18n("Resaltar el icono bajo el cursor")
        }

        QQC2.CheckBox {
            id: showLabels
            text: i18n("Nombre de la app al pasar el ratón")
        }

        QQC2.CheckBox {
            id: showIndicators
            text: i18n("Indicador bajo las apps abiertas")
        }

        QQC2.ComboBox {
            id: indicatorStyle
            Kirigami.FormData.label: i18n("Indicador:")
            enabled: showIndicators.checked
            model: [i18n("Punto"), i18n("Raya"), i18n("Un punto por ventana (hasta 3)")]
            Component.onCompleted: currentIndex = Math.max(0, Math.min(2, page.cfg_indicatorStyle))
            onActivated: page.cfg_indicatorStyle = currentIndex
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Color del indicador:")
            enabled: showIndicators.checked
            QQC2.ComboBox {
                id: indicatorColor
                model: [i18n("El del texto"), i18n("El de acento"), i18n("Personalizado")]
                Component.onCompleted: currentIndex = Math.max(0, Math.min(2, page.cfg_indicatorColor))
                onActivated: page.cfg_indicatorColor = currentIndex
            }
            KQuickControls.ColorButton {
                id: indicatorCustomColor
                visible: indicatorColor.currentIndex === 2
                dialogTitle: i18n("Color del indicador")
            }
        }

        QQC2.CheckBox {
            id: showTrash
            text: i18n("Papelera al final del Dock")
        }
    }
}
