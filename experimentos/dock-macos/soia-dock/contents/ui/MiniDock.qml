// Dock en miniatura para los ajustes: la vista previa en directo y las tarjetas de estilos.
//
// Se dibuja con las mismas reglas que el Dock de verdad (la curva del aumento de zoom.js,
// relleno, separación, esquinas, indicadores), a escala. El cristal líquido se insinúa con
// un degradado claro y un canto de luz: el de verdad lee el fondo de escritorio.
import QtQuick
import org.kde.kirigami as Kirigami
import "zoom.js" as Zoom

Item {
    id: mini

    // Aspecto (los mismos valores que las opciones del Dock).
    property int style: 0                 // 0 translúcido, 1 opaco, 2 sin fondo, 3 cristal
    property string position: "bottom"
    property real iconPx: 16              // tamaño del icono en reposo, ya a escala
    property real zoom: 2                 // aumento máximo (1 = sin aumento)
    property real spread: 2.5
    property real spacingPx: 4
    property real padPct: 18
    property real radiusPct: 35
    property real opacityPct: 78
    property real glassTintPct: 30
    property bool border: true
    property bool customColor: false
    property color color: Kirigami.Theme.backgroundColor
    property bool indicators: true
    property int indicatorStyle: 0        // 0 punto, 1 raya, 2 un punto por ventana
    property int indicatorColor: 0        // 0 texto, 1 acento, 2 propio
    property color indicatorCustomColor: Kirigami.Theme.highlightColor
    property bool highlight: false
    property bool trash: true
    property bool label: false            // nombre encima del icono aumentado
    property int hoverIndex: 2            // icono «bajo el cursor» (−1: ninguno)
    property var icons: ["system-file-manager", "internet-web-browser", "utilities-terminal",
        "applications-multimedia", "accessories-text-editor", "preferences-system"]
    property var open: [true, true, false, true, false, false]   // apps abiertas

    readonly property bool darkTheme: Kirigami.ColorUtils.brightnessForColor(Kirigami.Theme.backgroundColor) === Kirigami.ColorUtils.Dark
    readonly property bool vertical: position !== "bottom"
    readonly property int count: icons.length + (trash ? 1 : 0)
    readonly property real spacing: Math.max(0, spacingPx)
    readonly property real slot: iconPx + spacing
    readonly property real pad: Math.max(1, iconPx * padPct / 100)
    readonly property real band: iconPx + 2 * pad
    readonly property real radius: slot * Math.max(1, spread)
    readonly property real gain: hoverIndex >= 0 ? Math.max(0, zoom - 1) : 0
    readonly property real mouse: (hoverIndex + 0.5) * slot
    readonly property real rowLeft: Zoom.magnify(0, mouse, radius, gain)
    readonly property real rowRight: Zoom.magnify(count * slot, mouse, radius, gain)
    readonly property real barLength: rowRight - rowLeft + 2 * pad
    readonly property real raise: iconPx * Math.max(0, zoom - 1) + (label ? iconPx * 0.9 : 0)

    implicitWidth: vertical ? band + raise : barLength
    implicitHeight: vertical ? barLength : band + raise

    function withAlpha(c, a) {
        return Qt.rgba(c.r, c.g, c.b, a);
    }
    readonly property color tint: customColor ? color : (style === 3 ? (darkTheme ? "#1c1c1e" : "#ffffff") : Kirigami.Theme.backgroundColor)
    readonly property color dotColor: indicatorColor === 1 ? Kirigami.Theme.highlightColor
                                    : indicatorColor === 2 ? indicatorCustomColor : Kirigami.Theme.textColor

    // Escena horizontal (Dock abajo); en los laterales se gira entera.
    Item {
        id: stage
        width: mini.barLength
        height: mini.band + mini.raise
        anchors.centerIn: parent
        rotation: mini.position === "left" ? 90 : (mini.position === "right" ? -90 : 0)

        // Fondo
        Rectangle {
            visible: mini.style !== 2
            x: 0
            y: stage.height - mini.band
            width: mini.barLength
            height: mini.band
            radius: Math.min(height / 2, mini.iconPx * mini.radiusPct / 100)
            color: mini.style === 3 ? "transparent"
                 : mini.withAlpha(mini.tint, mini.style === 1 ? 1 : mini.opacityPct / 100)
            gradient: mini.style === 3 ? glassGradient : null
            border.width: mini.border ? 1 : 0
            border.color: mini.style === 3 ? Qt.rgba(1, 1, 1, mini.darkTheme ? 0.3 : 0.75)
                                           : mini.withAlpha(Kirigami.Theme.textColor, 0.14)

            Gradient {
                id: glassGradient
                GradientStop { position: 0; color: mini.withAlpha(Qt.tint(mini.tint, Qt.rgba(1, 1, 1, 0.35)), 0.30 + 0.5 * mini.glassTintPct / 100) }
                GradientStop { position: 1; color: mini.withAlpha(mini.tint, 0.16 + 0.5 * mini.glassTintPct / 100) }
            }
        }

        // Iconos
        Repeater {
            model: mini.count
            delegate: Item {
                id: cell
                required property int index
                readonly property bool isTrash: index >= mini.icons.length
                readonly property real cellX: Zoom.magnify(index * mini.slot, mini.mouse, mini.radius, mini.gain)
                readonly property real cellW: Zoom.magnify((index + 1) * mini.slot, mini.mouse, mini.radius, mini.gain) - cellX
                readonly property real size: mini.iconPx * cellW / mini.slot
                x: cellX - mini.rowLeft + mini.pad
                width: cellW
                y: stage.height - mini.band
                height: mini.band

                Rectangle {
                    visible: mini.highlight && cell.index === mini.hoverIndex
                    width: cell.size + mini.pad * 0.6
                    height: width
                    radius: width * 0.22
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: mini.pad * 0.5
                    color: Kirigami.Theme.textColor
                    opacity: 0.12
                }

                Rectangle {
                    visible: cell.isTrash
                    width: 1
                    height: mini.band * 0.6
                    anchors.verticalCenter: parent.verticalCenter
                    color: Kirigami.Theme.textColor
                    opacity: 0.25
                }

                Kirigami.Icon {
                    width: cell.size
                    height: cell.size
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: mini.pad
                    rotation: -stage.rotation
                    source: cell.isTrash ? "user-trash" : mini.icons[cell.index]
                    roundToIconSize: false       // a su tamaño exacto (si no, salta a 16, 22, 32…)
                    animated: false
                }

                Row {
                    visible: mini.indicators && !cell.isTrash && mini.open[cell.index] === true
                    spacing: Math.max(1, mini.iconPx * 0.08)
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: Math.max(0.5, mini.pad * 0.2)
                    Repeater {
                        model: mini.indicatorStyle === 2 ? (cell.index === 0 ? 2 : 1) : 1
                        Rectangle {
                            readonly property real dot: Math.max(2, mini.iconPx * 0.09)
                            width: mini.indicatorStyle === 1 ? mini.iconPx * 0.36 : dot
                            height: dot
                            radius: dot / 2
                            color: mini.dotColor
                            opacity: 0.8
                        }
                    }
                }
            }
        }

        // Nombre de la app bajo el cursor
        Rectangle {
            visible: mini.label && mini.hoverIndex >= 0 && mini.hoverIndex < mini.icons.length
            readonly property real sizeAt: mini.iconPx * mini.zoom
            width: mini.iconPx * 2.2
            height: mini.iconPx * 0.6
            radius: height / 2
            x: Zoom.magnify((mini.hoverIndex + 0.5) * mini.slot, mini.mouse, mini.radius, mini.gain) - mini.rowLeft + mini.pad - width / 2
            y: stage.height - mini.pad - sizeAt - height - mini.iconPx * 0.15
            color: mini.withAlpha(Kirigami.Theme.backgroundColor, 0.85)
            rotation: -stage.rotation
        }
    }
}
