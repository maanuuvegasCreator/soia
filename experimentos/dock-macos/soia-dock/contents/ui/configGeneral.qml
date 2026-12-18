// Página «Dock» de los ajustes: cómo se ve y dónde está.
//
// Pensada para entenderse de un vistazo: arriba una vista previa en directo, después los
// estilos rápidos y las cinco decisiones de siempre (posición, tamaño, aumento, fondo y si
// se oculta), con dibujos en vez de listas. Todo lo demás está en grupos plegados debajo,
// para quien quiera afinar.
//
// Cada cfg_* se guarda en la opción del mismo nombre (contents/config/main.xml) al pulsar
// Aplicar. Ninguna opción está en dos páginas: si no, al aplicar una pisaría a la otra.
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
    property bool cfg_showTrash
    property int cfg_iconSize
    property int cfg_iconSpacing
    property real cfg_maxZoom
    property real cfg_zoomSpread
    property int cfg_floatingMargin
    property int cfg_backgroundStyle
    property int cfg_backgroundOpacity
    property int cfg_glassOpacity
    property int cfg_glassBlur
    property int cfg_glassRefraction
    property bool cfg_cursorGlow
    property bool cfg_showShadow
    property int cfg_barPadding
    property bool cfg_useCustomColor
    property color cfg_backgroundColor
    property int cfg_cornerRadius
    property bool cfg_showBorder
    property bool cfg_showLabels
    property bool cfg_showIndicators
    property int cfg_indicatorStyle
    property int cfg_indicatorColor
    property color cfg_indicatorCustomColor
    property bool cfg_hoverHighlight
    property bool cfg_autoHide
    property bool cfg_dodgeWindows
    property int cfg_hideDelay
    property int cfg_revealDelay

    // Los valores actuales sin el prefijo, para la vista previa.
    readonly property var current: ({
        position: cfg_position, iconSize: cfg_iconSize, iconSpacing: cfg_iconSpacing,
        maxZoom: cfg_maxZoom, zoomSpread: cfg_zoomSpread, floatingMargin: cfg_floatingMargin,
        backgroundStyle: cfg_backgroundStyle, backgroundOpacity: cfg_backgroundOpacity,
        glassOpacity: cfg_glassOpacity, barPadding: cfg_barPadding, useCustomColor: cfg_useCustomColor,
        backgroundColor: cfg_backgroundColor, cornerRadius: cfg_cornerRadius, showBorder: cfg_showBorder,
        showLabels: cfg_showLabels, showIndicators: cfg_showIndicators, indicatorStyle: cfg_indicatorStyle,
        indicatorColor: cfg_indicatorColor, indicatorCustomColor: cfg_indicatorCustomColor,
        hoverHighlight: cfg_hoverHighlight, showTrash: cfg_showTrash
    })

    // ---- Estilos rápidos ----
    // Cambian solo el aspecto (no la posición, el tamaño ni si se oculta). «Clásico» es el
    // aspecto por defecto (los valores de main.xml).
    readonly property var presets: [
        { name: i18n("Clásico"), description: i18n("Translúcido, como viene"),
          values: { backgroundStyle: 0, backgroundOpacity: 78, useCustomColor: false, cornerRadius: 35,
                    showBorder: true, showShadow: false, maxZoom: 2.0, zoomSpread: 2.5, iconSpacing: 12,
                    barPadding: 18, indicatorStyle: 0, indicatorColor: 0, hoverHighlight: false } },
        { name: i18n("Cristal"), description: i18n("Cristal líquido sobre el fondo"),
          values: { backgroundStyle: 3, glassOpacity: 30, glassBlur: 70, glassRefraction: 60, cursorGlow: true,
                    useCustomColor: false, cornerRadius: 35, showBorder: true, showShadow: false, maxZoom: 2.0,
                    zoomSpread: 2.5, iconSpacing: 12, barPadding: 18, indicatorStyle: 0, indicatorColor: 0,
                    hoverHighlight: false } },
        { name: i18n("Oscuro"), description: i18n("Opaco y oscuro, raya de acento"),
          values: { backgroundStyle: 1, useCustomColor: true, backgroundColor: "#1f2024", cornerRadius: 30,
                    showBorder: false, showShadow: false, maxZoom: 1.8, zoomSpread: 2.5, iconSpacing: 10,
                    barPadding: 18, indicatorStyle: 1, indicatorColor: 1, hoverHighlight: false } },
        { name: i18n("Mínimo"), description: i18n("Solo los iconos"),
          values: { backgroundStyle: 2, useCustomColor: false, showBorder: false, showShadow: false,
                    maxZoom: 1.5, zoomSpread: 2.0, iconSpacing: 14, barPadding: 12, indicatorStyle: 0,
                    indicatorColor: 0, hoverHighlight: true } }
    ]

    // Valores por defecto de esta página (los de main.xml), para «Restablecer».
    readonly property var defaults: ({
        position: "bottom", screenMode: 0, showTrash: true, iconSize: 48, iconSpacing: 12, maxZoom: 2.0,
        zoomSpread: 2.5, floatingMargin: 6, backgroundStyle: 0, backgroundOpacity: 78, glassOpacity: 30,
        glassBlur: 70, glassRefraction: 60, cursorGlow: true, showShadow: false, barPadding: 18,
        useCustomColor: false, backgroundColor: "#f2f2f2", cornerRadius: 35, showBorder: true,
        showLabels: true, showIndicators: true, indicatorStyle: 0, indicatorColor: 0,
        indicatorCustomColor: "#3daee9", hoverHighlight: false, autoHide: false, dodgeWindows: false,
        hideDelay: 600, revealDelay: 0
    })

    function apply(values) {
        for (const key in values) {
            page["cfg_" + key] = values[key];
        }
    }

    function same(a, b) {
        if (typeof a === "number" || typeof b === "number") {
            return Math.abs(Number(a) - Number(b)) < 0.001;
        }
        if (typeof b === "string" && b.startsWith("#")) {
            return Qt.colorEqual(a, b);
        }
        return a === b;
    }

    // Estilo rápido que coincide con lo elegido (−1: personalizado).
    readonly property int currentPreset: {
        for (let i = 0; i < presets.length; ++i) {
            const v = presets[i].values;
            let match = true;
            for (const key in v) {
                if (!same(page["cfg_" + key], v[key])) {
                    match = false;
                    break;
                }
            }
            if (match) {
                return i;
            }
        }
        return -1;
    }

    // Número con coma decimal, como se escribe en español.
    function decimal(value, digits) {
        return Number(value).toLocaleString(Qt.locale(), "f", digits);
    }

    readonly property int visibility: !cfg_autoHide ? 0 : (cfg_dodgeWindows ? 2 : 1)

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing

        // ---- Vista previa ----
        DockPreview {
            cfg: page.current
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Math.min(Kirigami.Units.gridUnit * 24, page.width - 4 * Kirigami.Units.largeSpacing)
            Layout.preferredHeight: implicitHeight
        }

        QQC2.Label {
            Layout.alignment: Qt.AlignHCenter
            text: i18n("Así se verá, con el ratón sobre el tercer icono. Se aplica al pulsar «Aplicar».")
            font: Kirigami.Theme.smallFont
            opacity: 0.7
        }

        // ---- Estilos rápidos ----
        Kirigami.Heading {
            level: 3
            text: i18n("Estilo")
            Layout.topMargin: Kirigami.Units.largeSpacing
        }

        Flow {
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing

            Repeater {
                model: page.presets
                delegate: ConfigCard {
                    required property var modelData
                    required property int index
                    width: Kirigami.Units.gridUnit * 7.5
                    title: modelData.name
                    subtitle: modelData.description
                    selected: page.currentPreset === index
                    onClicked: page.apply(modelData.values)

                    Rectangle {
                        anchors.fill: parent
                        anchors.leftMargin: Kirigami.Units.smallSpacing
                        anchors.rightMargin: Kirigami.Units.smallSpacing
                        radius: Kirigami.Units.cornerRadius
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: "#0d2640" }
                            GradientStop { position: 1; color: "#1f7f7a" }
                        }
                        MiniDock {
                            readonly property var v: modelData.values
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 3
                            icons: ["system-file-manager", "internet-web-browser", "utilities-terminal", "preferences-system"]
                            open: [true, true, false, false]
                            trash: false
                            iconPx: 13
                            spacingPx: v.iconSpacing / 4
                            style: v.backgroundStyle
                            zoom: v.maxZoom
                            spread: v.zoomSpread
                            padPct: v.barPadding
                            radiusPct: v.cornerRadius ?? 35
                            opacityPct: v.backgroundOpacity ?? 78
                            glassTintPct: v.glassOpacity ?? 30
                            border: v.showBorder
                            customColor: v.useCustomColor
                            color: v.backgroundColor ?? "#f2f2f2"
                            indicatorStyle: v.indicatorStyle
                            indicatorColor: v.indicatorColor
                            highlight: v.hoverHighlight
                            hoverIndex: 1
                        }
                    }
                }
            }
        }

        QQC2.Label {
            visible: page.currentPreset < 0
            text: i18n("Ahora mismo: un estilo propio. Elige uno de arriba para empezar de nuevo desde él.")
            font: Kirigami.Theme.smallFont
            opacity: 0.7
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        // ---- Lo básico ----
        Kirigami.FormLayout {
            Layout.fillWidth: true
            Layout.topMargin: Kirigami.Units.largeSpacing

            RowLayout {
                Kirigami.FormData.label: i18n("Posición:")
                spacing: Kirigami.Units.largeSpacing

                Repeater {
                    model: [
                        { value: "left", text: i18n("Izquierda") },
                        { value: "bottom", text: i18n("Abajo") },
                        { value: "right", text: i18n("Derecha") }
                    ]
                    delegate: ConfigCard {
                        required property var modelData
                        title: modelData.text
                        selected: page.cfg_position === modelData.value
                        onClicked: page.cfg_position = modelData.value
                        previewHeight: Kirigami.Units.gridUnit * 2.4
                        implicitWidth: Kirigami.Units.gridUnit * 5.5

                        // Una pantalla con el Dock en ese borde.
                        Rectangle {
                            width: Kirigami.Units.gridUnit * 3.4
                            height: Kirigami.Units.gridUnit * 2.2
                            anchors.centerIn: parent
                            radius: 3
                            color: "transparent"
                            border.width: 1
                            border.color: Kirigami.Theme.textColor
                            opacity: 0.85
                            Rectangle {
                                readonly property bool side: modelData.value !== "bottom"
                                width: side ? 4 : parent.width * 0.55
                                height: side ? parent.height * 0.6 : 4
                                radius: 2
                                color: Kirigami.Theme.highlightColor
                                x: modelData.value === "left" ? 3 : modelData.value === "right" ? parent.width - width - 3 : (parent.width - width) / 2
                                y: side ? (parent.height - height) / 2 : parent.height - height - 3
                            }
                        }
                    }
                }
            }

            ConfigSlider {
                Kirigami.FormData.label: i18n("Tamaño de los iconos:")
                accessibleName: i18n("Tamaño de los iconos")
                from: 24
                to: 128
                stepSize: 2
                value: page.cfg_iconSize
                fromText: i18n("Pequeños")
                toText: i18n("Grandes")
                valueText: i18n("%1 px", page.cfg_iconSize)
                onEdited: v => page.cfg_iconSize = v
            }

            ConfigSlider {
                Kirigami.FormData.label: i18n("Aumento al pasar el ratón:")
                accessibleName: i18n("Aumento al pasar el ratón")
                from: 1.0
                to: 3.0
                stepSize: 0.1
                value: page.cfg_maxZoom
                fromText: i18n("Nada")
                toText: i18n("Mucho")
                valueText: page.cfg_maxZoom <= 1.001 ? i18n("Sin aumento") : i18n("×%1", page.decimal(page.cfg_maxZoom, 1))
                onEdited: v => page.cfg_maxZoom = v
            }

            RowLayout {
                Kirigami.FormData.label: i18n("Fondo:")
                spacing: Kirigami.Units.largeSpacing

                Repeater {
                    // El valor es el que se guarda en backgroundStyle.
                    model: [
                        { value: 0, text: i18n("Translúcido") },
                        { value: 3, text: i18n("Cristal líquido") },
                        { value: 1, text: i18n("Opaco") },
                        { value: 2, text: i18n("Sin fondo") }
                    ]
                    delegate: ConfigCard {
                        required property var modelData
                        title: modelData.text
                        selected: page.cfg_backgroundStyle === modelData.value
                        onClicked: page.cfg_backgroundStyle = modelData.value
                        previewHeight: Kirigami.Units.gridUnit * 2.4
                        implicitWidth: Kirigami.Units.gridUnit * 5.5

                        Rectangle {
                            anchors.fill: parent
                            anchors.leftMargin: Kirigami.Units.smallSpacing
                            anchors.rightMargin: Kirigami.Units.smallSpacing
                            radius: Kirigami.Units.cornerRadius
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: "#0d2640" }
                                GradientStop { position: 1; color: "#1f7f7a" }
                            }
                            MiniDock {
                                anchors.centerIn: parent
                                icons: ["system-file-manager", "internet-web-browser", "utilities-terminal"]
                                open: [true, false, false]
                                trash: false
                                iconPx: 14
                                spacingPx: 3
                                zoom: 1
                                hoverIndex: -1
                                style: modelData.value
                                opacityPct: page.cfg_backgroundOpacity
                                glassTintPct: page.cfg_glassOpacity
                                customColor: page.cfg_useCustomColor
                                color: page.cfg_backgroundColor
                                border: page.cfg_showBorder
                                radiusPct: page.cfg_cornerRadius
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                Kirigami.FormData.label: i18n("Mostrar el Dock:")
                Kirigami.FormData.labelAlignment: Qt.AlignTop
                spacing: Kirigami.Units.smallSpacing

                QQC2.ButtonGroup { id: visibilityGroup }

                Repeater {
                    model: [
                        { text: i18n("Siempre"), help: i18n("Las ventanas maximizadas no se meten debajo.") },
                        { text: i18n("Ocultarlo y mostrarlo al llevar el ratón al borde"), help: i18n("Las ventanas pueden ocupar toda la pantalla.") },
                        { text: i18n("Ocultarlo solo cuando una ventana lo tape"), help: i18n("Se ve mientras haya sitio; si una ventana lo tapa, se esconde.") }
                    ]
                    delegate: ColumnLayout {
                        required property var modelData
                        required property int index
                        spacing: 0
                        QQC2.RadioButton {
                            id: radio
                            text: modelData.text
                            checked: page.visibility === index
                            QQC2.ButtonGroup.group: visibilityGroup
                            onToggled: {
                                if (checked) {
                                    page.cfg_autoHide = index > 0;
                                    page.cfg_dodgeWindows = index === 2;
                                }
                                checked = Qt.binding(() => page.visibility === index);
                            }
                        }
                        QQC2.Label {
                            text: modelData.help
                            font: Kirigami.Theme.smallFont
                            opacity: 0.7
                            leftPadding: radio.indicator ? radio.indicator.width + radio.spacing : Kirigami.Units.gridUnit
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }
                    }
                }
            }
        }

        // ---- Para afinar (plegado) ----
        ConfigSection {
            title: page.cfg_backgroundStyle === 3 ? i18n("Cristal y forma") : i18n("Color y forma")
            summary: page.cfg_backgroundStyle === 3 ? i18n("Tono, desenfoque y refracción del cristal, esquinas y borde")
                                                     : i18n("Color, opacidad, esquinas, borde y sombra")
            iconName: "color-management"
            Layout.topMargin: Kirigami.Units.largeSpacing

            Kirigami.FormLayout {
                Layout.fillWidth: true

                ConfigSlider {
                    visible: page.cfg_backgroundStyle === 3
                    Kirigami.FormData.label: i18n("Tono del cristal:")
                    accessibleName: i18n("Tono del cristal")
                    from: 5
                    to: 100
                    stepSize: 5
                    value: page.cfg_glassOpacity
                    fromText: i18n("Claro")
                    toText: i18n("Teñido")
                    valueText: i18n("%1 %", page.cfg_glassOpacity)
                    onEdited: v => page.cfg_glassOpacity = v
                }
                ConfigSlider {
                    visible: page.cfg_backgroundStyle === 3
                    Kirigami.FormData.label: i18n("Desenfoque:")
                    accessibleName: i18n("Desenfoque del cristal")
                    from: 0
                    to: 100
                    stepSize: 5
                    value: page.cfg_glassBlur
                    fromText: i18n("Nítido")
                    toText: i18n("Esmerilado")
                    valueText: i18n("%1 %", page.cfg_glassBlur)
                    onEdited: v => page.cfg_glassBlur = v
                }
                ConfigSlider {
                    visible: page.cfg_backgroundStyle === 3
                    Kirigami.FormData.label: i18n("Curvatura del borde:")
                    accessibleName: i18n("Curvatura del borde del cristal")
                    from: 0
                    to: 100
                    stepSize: 5
                    value: page.cfg_glassRefraction
                    fromText: i18n("Plano")
                    toText: i18n("Lente")
                    valueText: i18n("%1 %", page.cfg_glassRefraction)
                    onEdited: v => page.cfg_glassRefraction = v
                }
                QQC2.CheckBox {
                    visible: page.cfg_backgroundStyle === 3
                    text: i18n("Brillo que sigue al ratón")
                    checked: page.cfg_cursorGlow
                    onToggled: {
                        page.cfg_cursorGlow = checked;
                        checked = Qt.binding(() => page.cfg_cursorGlow);
                    }
                }

                ConfigSlider {
                    visible: page.cfg_backgroundStyle === 0
                    Kirigami.FormData.label: i18n("Opacidad:")
                    accessibleName: i18n("Opacidad del fondo")
                    from: 10
                    to: 100
                    stepSize: 5
                    value: page.cfg_backgroundOpacity
                    fromText: i18n("Transparente")
                    toText: i18n("Opaco")
                    valueText: i18n("%1 %", page.cfg_backgroundOpacity)
                    onEdited: v => page.cfg_backgroundOpacity = v
                }

                RowLayout {
                    Kirigami.FormData.label: page.cfg_backgroundStyle === 3 ? i18n("Color del cristal:") : i18n("Color:")
                    enabled: page.cfg_backgroundStyle !== 2
                    QQC2.RadioButton {
                        text: i18n("El del tema")
                        checked: !page.cfg_useCustomColor
                        onToggled: {
                            if (checked) {
                                page.cfg_useCustomColor = false;
                            }
                            checked = Qt.binding(() => !page.cfg_useCustomColor);
                        }
                    }
                    QQC2.RadioButton {
                        text: i18n("Otro:")
                        checked: page.cfg_useCustomColor
                        onToggled: {
                            if (checked) {
                                page.cfg_useCustomColor = true;
                            }
                            checked = Qt.binding(() => page.cfg_useCustomColor);
                        }
                    }
                    KQuickControls.ColorButton {
                        enabled: page.cfg_useCustomColor
                        color: page.cfg_backgroundColor
                        dialogTitle: i18n("Color del Dock")
                        onAccepted: c => page.cfg_backgroundColor = c
                    }
                }

                ConfigSlider {
                    Kirigami.FormData.label: i18n("Esquinas:")
                    accessibleName: i18n("Esquinas redondeadas")
                    enabled: page.cfg_backgroundStyle !== 2
                    from: 0
                    to: 60
                    stepSize: 5
                    value: page.cfg_cornerRadius
                    fromText: i18n("Rectas")
                    toText: i18n("Redondas")
                    valueText: i18n("%1 %", page.cfg_cornerRadius)
                    onEdited: v => page.cfg_cornerRadius = v
                }

                QQC2.CheckBox {
                    enabled: page.cfg_backgroundStyle !== 2
                    text: page.cfg_backgroundStyle === 3 ? i18n("Canto de luz alrededor") : i18n("Borde fino alrededor")
                    checked: page.cfg_showBorder
                    onToggled: {
                        page.cfg_showBorder = checked;
                        checked = Qt.binding(() => page.cfg_showBorder);
                    }
                }
                QQC2.CheckBox {
                    visible: page.cfg_backgroundStyle === 0 || page.cfg_backgroundStyle === 1
                    text: i18n("Sombra suave (deja un margen alrededor que no deja pasar clics)")
                    checked: page.cfg_showShadow
                    onToggled: {
                        page.cfg_showShadow = checked;
                        checked = Qt.binding(() => page.cfg_showShadow);
                    }
                }
            }
        }

        ConfigSection {
            title: i18n("Tamaños y espacios")
            summary: i18n("Cuántos iconos crecen, separación, grosor de la barra y distancia al borde")
            iconName: "transform-scale"

            Kirigami.FormLayout {
                Layout.fillWidth: true

                ConfigSlider {
                    Kirigami.FormData.label: i18n("Iconos que crecen:")
                    accessibleName: i18n("Iconos que crecen a cada lado")
                    enabled: page.cfg_maxZoom > 1.001
                    from: 1.0
                    to: 5.0
                    stepSize: 0.5
                    value: page.cfg_zoomSpread
                    fromText: i18n("Pocos")
                    toText: i18n("Muchos")
                    valueText: i18n("%1 a cada lado", page.decimal(page.cfg_zoomSpread, 1))
                    onEdited: v => page.cfg_zoomSpread = v
                }
                ConfigSlider {
                    Kirigami.FormData.label: i18n("Separación:")
                    accessibleName: i18n("Separación entre iconos")
                    from: 0
                    to: 40
                    stepSize: 2
                    value: page.cfg_iconSpacing
                    fromText: i18n("Juntos")
                    toText: i18n("Separados")
                    valueText: i18n("%1 px", page.cfg_iconSpacing)
                    onEdited: v => page.cfg_iconSpacing = v
                }
                ConfigSlider {
                    Kirigami.FormData.label: i18n("Grosor de la barra:")
                    accessibleName: i18n("Relleno de la barra alrededor de los iconos")
                    from: 6
                    to: 40
                    stepSize: 2
                    value: page.cfg_barPadding
                    fromText: i18n("Fina")
                    toText: i18n("Gruesa")
                    valueText: i18n("%1 %", page.cfg_barPadding)
                    onEdited: v => page.cfg_barPadding = v
                }
                ConfigSlider {
                    Kirigami.FormData.label: i18n("Distancia al borde:")
                    accessibleName: i18n("Distancia al borde de la pantalla")
                    from: 0
                    to: 40
                    stepSize: 2
                    value: page.cfg_floatingMargin
                    fromText: i18n("Pegado")
                    toText: i18n("Flotando")
                    valueText: i18n("%1 px", page.cfg_floatingMargin)
                    onEdited: v => page.cfg_floatingMargin = v
                }
                QQC2.Label {
                    text: i18n("Si el Dock no cabe en la pantalla, los iconos se reducen solos.")
                    font: Kirigami.Theme.smallFont
                    opacity: 0.7
                    wrapMode: Text.WordWrap
                    Layout.maximumWidth: Kirigami.Units.gridUnit * 20
                }
            }
        }

        ConfigSection {
            title: i18n("Iconos e indicadores")
            summary: i18n("Nombre al pasar el ratón, resaltado, marca de apps abiertas y papelera")
            iconName: "preferences-desktop-icons"

            Kirigami.FormLayout {
                Layout.fillWidth: true

                QQC2.CheckBox {
                    Kirigami.FormData.label: i18n("Al pasar el ratón:")
                    text: i18n("Mostrar el nombre de la app")
                    checked: page.cfg_showLabels
                    onToggled: {
                        page.cfg_showLabels = checked;
                        checked = Qt.binding(() => page.cfg_showLabels);
                    }
                }
                QQC2.CheckBox {
                    text: i18n("Resaltar el icono")
                    checked: page.cfg_hoverHighlight
                    onToggled: {
                        page.cfg_hoverHighlight = checked;
                        checked = Qt.binding(() => page.cfg_hoverHighlight);
                    }
                }

                QQC2.CheckBox {
                    Kirigami.FormData.label: i18n("Apps abiertas:")
                    text: i18n("Marcarlas debajo del icono")
                    checked: page.cfg_showIndicators
                    onToggled: {
                        page.cfg_showIndicators = checked;
                        checked = Qt.binding(() => page.cfg_showIndicators);
                    }
                }
                RowLayout {
                    enabled: page.cfg_showIndicators
                    QQC2.ComboBox {
                        wheelEnabled: false
                        model: [i18n("Con un punto"), i18n("Con una raya"), i18n("Un punto por ventana")]
                        currentIndex: Math.max(0, Math.min(2, page.cfg_indicatorStyle))
                        onActivated: index => {
                            page.cfg_indicatorStyle = index;
                            currentIndex = Qt.binding(() => Math.max(0, Math.min(2, page.cfg_indicatorStyle)));
                        }
                    }
                    QQC2.ComboBox {
                        wheelEnabled: false
                        model: [i18n("Color del texto"), i18n("Color de acento"), i18n("Otro color")]
                        currentIndex: Math.max(0, Math.min(2, page.cfg_indicatorColor))
                        onActivated: index => {
                            page.cfg_indicatorColor = index;
                            currentIndex = Qt.binding(() => Math.max(0, Math.min(2, page.cfg_indicatorColor)));
                        }
                    }
                    KQuickControls.ColorButton {
                        visible: page.cfg_indicatorColor === 2
                        color: page.cfg_indicatorCustomColor
                        dialogTitle: i18n("Color de la marca de apps abiertas")
                        onAccepted: c => page.cfg_indicatorCustomColor = c
                    }
                }

                QQC2.CheckBox {
                    Kirigami.FormData.label: i18n("Papelera:")
                    text: i18n("Al final del Dock")
                    checked: page.cfg_showTrash
                    onToggled: {
                        page.cfg_showTrash = checked;
                        checked = Qt.binding(() => page.cfg_showTrash);
                    }
                }
            }
        }

        ConfigSection {
            title: i18n("Ocultar y pantallas")
            summary: i18n("Cuánto espera para ocultarse y aparecer, y en qué pantallas sale")
            iconName: "video-display"

            Kirigami.FormLayout {
                Layout.fillWidth: true

                ConfigSlider {
                    Kirigami.FormData.label: i18n("Espera para ocultarse:")
                    accessibleName: i18n("Espera para ocultarse")
                    enabled: page.cfg_autoHide
                    from: 100
                    to: 3000
                    stepSize: 100
                    value: page.cfg_hideDelay
                    valueText: i18n("%1 s", page.decimal(page.cfg_hideDelay / 1000, 1))
                    onEdited: v => page.cfg_hideDelay = v
                }
                ConfigSlider {
                    Kirigami.FormData.label: i18n("Espera para aparecer:")
                    accessibleName: i18n("Espera para aparecer")
                    enabled: page.cfg_autoHide
                    from: 0
                    to: 1500
                    stepSize: 100
                    value: page.cfg_revealDelay
                    valueText: page.cfg_revealDelay === 0 ? i18n("Al instante") : i18n("%1 s", page.decimal(page.cfg_revealDelay / 1000, 1))
                    onEdited: v => page.cfg_revealDelay = v
                }
                QQC2.Label {
                    visible: !page.cfg_autoHide
                    text: i18n("Solo cuentan si el Dock se oculta (arriba, en «Mostrar el Dock»).")
                    font: Kirigami.Theme.smallFont
                    opacity: 0.7
                    wrapMode: Text.WordWrap
                    Layout.maximumWidth: Kirigami.Units.gridUnit * 20
                }

                QQC2.ComboBox {

                    wheelEnabled: false
                    Kirigami.FormData.label: i18n("Pantallas:")
                    model: [i18n("Solo en la pantalla de la barra superior"), i18n("En todas las pantallas")]
                    currentIndex: Math.max(0, Math.min(1, page.cfg_screenMode))
                    onActivated: index => {
                        page.cfg_screenMode = index;
                        currentIndex = Qt.binding(() => Math.max(0, Math.min(1, page.cfg_screenMode)));
                    }
                }
            }
        }

        Kirigami.Separator {
            Layout.fillWidth: true
        }

        QQC2.Button {
            Layout.alignment: Qt.AlignLeft
            icon.name: "edit-undo"
            text: i18n("Volver al aspecto de serie")
            onClicked: page.apply(page.defaults)
            QQC2.ToolTip.visible: hovered
            QQC2.ToolTip.text: i18n("Deja esta página como venía. Se aplica al pulsar «Aplicar».")
        }
    }
}
