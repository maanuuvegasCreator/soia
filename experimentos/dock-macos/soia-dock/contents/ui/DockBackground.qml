// Fondo de la barra del Dock, del ancho de la fila aumentada.
//
// Estilos (opción backgroundStyle): 0 translúcido, 1 opaco, 2 sin fondo, 3 cristal líquido.
//
// Cristal líquido: un cuerpo muy translúcido con un degradado vertical, un reflejo en la
// mitad de arriba, un borde claro y, si se quiere, un brillo que sigue al ratón. No hay
// desenfoque de lo que queda detrás: desde QML no se le puede pedir a KWin para una ventana
// propia (KWindowEffects solo existe en C++; ver docs/dock-macos.md §5).
//
// Coste: son rectángulos con degradado y, en translúcido y opaco, un ShadowedRectangle de
// Kirigami (un sombreador de distancia, sin pasadas de desenfoque). No se crean capas (layer.enabled) y solo se vuelven a dibujar
// cuando cambia el tamaño de la barra o se mueve el brillo, es decir, cuando el Dock ya se
// está redibujando.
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
        active: !bg.glass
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
    Loader {
        anchors.fill: parent
        active: bg.glass
        sourceComponent: Item {
            id: glassItem

            Rectangle {
                anchors.fill: parent
                radius: bg.cornerRadius
                // Más claro arriba, como el cristal iluminado desde encima.
                gradient: Gradient {
                    GradientStop { position: 0.0; color: bg.withAlpha(bg.tint, Math.min(1, bg.glassAlpha * 1.35)) }
                    GradientStop { position: 1.0; color: bg.withAlpha(bg.tint, bg.glassAlpha * 0.75) }
                }
                border.width: bg.cfg.showBorder ? 1 : 0
                border.color: bg.rimColor
            }

            // Reflejo: la mitad de arriba, de blanco a transparente, dentro del borde.
            Rectangle {
                x: 1
                y: 1
                width: glassItem.width - 2
                height: Math.round(glassItem.height * 0.52)
                radius: Math.max(0, bg.cornerRadius - 1)
                gradient: Gradient {
                    GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, bg.darkTheme && !bg.cfg.useCustomColor ? 0.16 : 0.42) }
                    GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0) }
                }
            }

            // Línea de luz en el borde inferior: da el canto del cristal.
            Rectangle {
                x: bg.cornerRadius
                width: Math.max(0, glassItem.width - 2 * bg.cornerRadius)
                height: 1
                y: glassItem.height - 2
                color: Qt.rgba(1, 1, 1, bg.darkTheme && !bg.cfg.useCustomColor ? 0.10 : 0.30)
            }

            // Brillo bajo el cursor: una banda clara que sigue al ratón por dentro de la
            // barra. Con opacidad 0 (ratón fuera), Qt Quick no lo dibuja.
            Loader {
                anchors.fill: parent
                active: bg.cfg.cursorGlow
                sourceComponent: Item {
                    Rectangle {
                        width: Math.round(Math.min(bg.dock.iconSize * 2.6, glassItem.width - bg.cornerRadius))
                        height: Math.max(0, glassItem.height - 6)
                        y: 3
                        radius: height / 2
                        // Centro en el cursor, sin pasar de las esquinas.
                        x: Math.round(Math.max(bg.cornerRadius / 2, Math.min(glassItem.width - width - bg.cornerRadius / 2, bg.dock.baseLeft + bg.dock.mouseU - bg.x - width / 2)))
                        opacity: bg.dock.hovering ? bg.dock.zoom : 0
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0) }
                            GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, bg.darkTheme && !bg.cfg.useCustomColor ? 0.14 : 0.34) }
                            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0) }
                        }
                    }
                }
            }
        }
    }
}
