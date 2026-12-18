// Vista previa en directo de los ajustes: una pantalla en miniatura, a escala real de la
// pantalla del usuario, con el Dock en su sitio y con su aspecto. Cambia al momento con
// cada ajuste, antes de pulsar Aplicar.
import QtQuick
import QtQuick.Window
import org.kde.kirigami as Kirigami

Rectangle {
    id: preview

    required property var cfg            // los valores de la página (cfg_* sin prefijo)

    // Escala: la pantalla del usuario cabe en el ancho de la vista previa.
    readonly property real screenW: Math.max(800, Screen.width)
    readonly property real screenH: Math.max(500, Screen.height)
    readonly property real factor: width / screenW
    readonly property string position: cfg.position === "left" || cfg.position === "right" ? cfg.position : "bottom"

    implicitWidth: Kirigami.Units.gridUnit * 22
    implicitHeight: Math.round(implicitWidth * screenH / screenW)
    radius: Kirigami.Units.cornerRadius
    clip: true
    // El fondo de S.O.I.A. (o un degradado parecido si no está).
    gradient: Gradient {
        orientation: Gradient.Horizontal
        GradientStop { position: 0; color: "#0d2640" }
        GradientStop { position: 1; color: "#1f7f7a" }
    }
    border.width: 1
    border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.25)

    Image {
        anchors.fill: parent
        source: "file:///usr/share/wallpapers/SOIA/contents/images/2560x1600.png"
        sourceSize: Qt.size(preview.width * 2, preview.height * 2)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        visible: status === Image.Ready
    }

    // Barra superior
    Rectangle {
        width: parent.width
        height: Math.max(3, 32 * preview.factor)
        color: Qt.rgba(Kirigami.Theme.backgroundColor.r, Kirigami.Theme.backgroundColor.g, Kirigami.Theme.backgroundColor.b, 0.85)
    }

    MiniDock {
        id: dock
        readonly property real margin: Math.max(0, preview.cfg.floatingMargin) * preview.factor
        style: preview.cfg.backgroundStyle
        position: preview.position
        iconPx: Math.max(6, preview.cfg.iconSize * preview.factor)
        zoom: preview.cfg.maxZoom
        spread: preview.cfg.zoomSpread
        spacingPx: preview.cfg.iconSpacing * preview.factor
        padPct: preview.cfg.barPadding
        radiusPct: preview.cfg.cornerRadius
        opacityPct: preview.cfg.backgroundOpacity
        glassTintPct: preview.cfg.glassOpacity
        border: preview.cfg.showBorder
        customColor: preview.cfg.useCustomColor
        color: preview.cfg.backgroundColor
        indicators: preview.cfg.showIndicators
        indicatorStyle: preview.cfg.indicatorStyle
        indicatorColor: preview.cfg.indicatorColor
        indicatorCustomColor: preview.cfg.indicatorCustomColor
        highlight: preview.cfg.hoverHighlight
        trash: preview.cfg.showTrash
        label: preview.cfg.showLabels
        // Se ve como con el ratón encima del tercer icono (aumento, nombre, resaltado).
        hoverIndex: preview.cfg.maxZoom > 1.001 || preview.cfg.hoverHighlight || preview.cfg.showLabels ? 2 : -1

        // Anclado a su borde y centrado en el espacio bajo la barra superior.
        readonly property real topBar: Math.max(3, 32 * preview.factor)
        x: preview.position === "left" ? margin
         : preview.position === "right" ? preview.width - width - margin
         : (preview.width - width) / 2
        y: preview.position === "bottom" ? preview.height - height - margin
         : topBar + (preview.height - topBar - height) / 2
    }

}
