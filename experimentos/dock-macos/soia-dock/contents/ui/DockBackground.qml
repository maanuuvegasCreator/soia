// Fondo de la barra del Dock, del ancho de la fila aumentada.
//
// Estilos (opción backgroundStyle): 0 translúcido, 1 opaco, 2 sin fondo, 3 cristal líquido.
//
// Cristal líquido: un sombreador que refracta, tiñe e ilumina una copia desenfocada del
// fondo de escritorio (LiquidGlass.qml, GlassBackdrop.qml y shaders/glass.frag). KWin no
// puede desenfocar lo de detrás de una ventana propia desde QML (KWindowEffects solo existe
// en C++; ver docs/dock-macos.md §5).
//
// Coste: en translúcido y opaco, un rectángulo o un ShadowedRectangle de Kirigami; en
// cristal, un sombreador con unas pocas lecturas de textura por píxel de la barra. Solo se
// vuelven a dibujar cuando cambia la barra, es decir, cuando el Dock ya se está redibujando.
import QtQuick
import org.kde.kirigami as Kirigami

Item {
    id: bg

    required property var dock

    readonly property var cfg: dock.cfg
    readonly property int style: cfg.backgroundStyle
    readonly property bool glass: style === 3
    readonly property real cornerRadius: Math.min(height / 2, Math.round(dock.iconSize * cfg.cornerRadius / 100))

    // Tono del cristal: el color propio o, si no, blanco con tema claro y gris muy oscuro con
    // tema oscuro (como el cristal de macOS, que se aclara u oscurece con el modo).
    readonly property bool darkTheme: Kirigami.ColorUtils.brightnessForColor(Kirigami.Theme.backgroundColor) === Kirigami.ColorUtils.Dark
    readonly property color tint: cfg.useCustomColor ? cfg.backgroundColor : (glass ? (darkTheme ? "#1c1c1e" : "#ffffff") : Kirigami.Theme.backgroundColor)
    readonly property real glassAlpha: Math.max(0.05, Math.min(1, cfg.glassOpacity / 100))
    readonly property color rimColor: darkTheme && !cfg.useCustomColor ? Qt.rgba(1, 1, 1, 0.22) : Qt.rgba(1, 1, 1, 0.62)

    function withAlpha(c, a) {
        return Qt.rgba(c.r, c.g, c.b, a);
    }

    visible: style !== 2

    // Cada estilo se carga solo cuando está elegido (Loader): las capas de los demás no
    // existen, así que sus enlaces no se recalculan en cada fotograma del aumento.

    // ---- Translúcido y opaco ----
    // Con sombra, ShadowedRectangle dibuja fondo y sombra con un solo sombreador (la ventana
    // deja dock.shadowSpace de hueco). La sombra también queda por debajo del fondo, así que
    // solo se ofrece en estos estilos: oscurecería el cristal. Sin sombra, un Rectangle.
    Loader {
        anchors.fill: parent
        active: bg.style === 0 || bg.style === 1      // con «Sin fondo» no se crea nada
        sourceComponent: bg.dock.shadowSpace > 0 ? shadowedBody : plainBody
    }

    Component {
        id: plainBody
        Rectangle {
            radius: bg.cornerRadius
            color: bg.withAlpha(bg.tint, bg.style === 1 ? 1 : bg.cfg.backgroundOpacity / 100)
            border.width: bg.cfg.showBorder ? 1 : 0
            border.color: bg.withAlpha(Kirigami.Theme.textColor, 0.14)
        }
    }

    Component {
        id: shadowedBody
        Kirigami.ShadowedRectangle {
            radius: bg.cornerRadius
            color: bg.withAlpha(bg.tint, bg.style === 1 ? 1 : bg.cfg.backgroundOpacity / 100)
            border.width: bg.cfg.showBorder ? 1 : 0
            border.color: bg.withAlpha(Kirigami.Theme.textColor, 0.14)
            shadow.size: bg.dock.shadowSpace
            shadow.yOffset: 2
            shadow.color: Qt.rgba(0, 0, 0, 0.26)
        }
    }

    // ---- Cristal líquido ----
    // Un sombreador sobre la tira desenfocada del fondo de escritorio (LiquidGlass.qml).
    Loader {
        anchors.fill: parent
        active: bg.glass && bg.dock.glassBackdrop !== null
        sourceComponent: LiquidGlass {
            dock: bg.dock
            backdrop: bg.dock.glassBackdrop
            barX: bg.x
            barY: bg.y + bg.dock.slideOffset
            cornerRadius: bg.cornerRadius
            tintColor: bg.tint
            tintAmount: bg.glassAlpha * 0.85
            darkTheme: bg.darkTheme && !bg.cfg.useCustomColor
        }
    }
}
