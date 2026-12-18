// Lo que hay detrás del Dock, para el cristal líquido (LiquidGlass.qml): una tira del fondo
// de escritorio a lo largo del borde donde está el Dock, desenfocada UNA sola vez.
//
// La tira cubre todo el borde de la pantalla (así sirve para cualquier tamaño y posición de
// la barra) y se alarga un poco más allá del borde con una copia en espejo del fondo, para
// que el desenfoque no oscurezca la parte de la barra pegada al borde. Se dibuja a media
// resolución (luego se desenfoca, no hace falta más) y solo se vuelve a calcular si cambian
// el fondo, la pantalla, la posición o el desenfoque: mientras el Dock se anima, el cristal
// solo lee esta textura.
import QtQuick
import QtQuick.Effects

Item {
    id: backdrop

    required property var dock
    required property int plasmaScreen
    property bool darkTheme: false

    readonly property var cfg: dock.cfg
    readonly property var screen: dock.targetScreen
    readonly property real screenW: screen ? screen.width : 0
    readonly property real screenH: screen ? screen.height : 0

    // Grosor de la tira: la barra, más lo que la refracción mira fuera y el desenfoque.
    readonly property int blurRadius: 64
    readonly property int thickness: dock.margin + dock.band + blurRadius + 24
    readonly property int mirror: blurRadius + 8        // copia en espejo más allá del borde

    // Tira en coordenadas de la pantalla (px lógicos): origen y tamaño. Empieza en el borde
    // del espacio libre, donde el compositor ancla el Dock (lo que queda entre ese borde y
    // el de la pantalla es fondo de verdad; más allá, la copia en espejo).
    readonly property point stripOrigin: dock.position === "left" ? Qt.point(dock.areaX - mirror, 0)
                                       : dock.position === "right" ? Qt.point(dock.areaX + dock.areaW - thickness, 0)
                                       : Qt.point(0, dock.areaY + dock.areaH - thickness)
    readonly property size stripSize: dock.vertical ? Qt.size(thickness + mirror, screenH)
                                                    : Qt.size(screenW, thickness + mirror)

    readonly property bool available: wallpaper.solidColor
                                      || (wallpaper.imageUrl.toString() !== "" && image.status === Image.Ready)
    // Texturas que lee el sombreador (a media resolución): desenfocada y nítida.
    readonly property var texture: blurredSource
    readonly property var sharpTexture: stripSource

    property WallpaperSource wallpaper: WallpaperSource {
        plasmaScreen: backdrop.plasmaScreen
        screenSize: Qt.size(backdrop.screenW, backdrop.screenH)
        darkTheme: backdrop.darkTheme
    }

    // ---- La tira, sin desenfocar (no se ve: la oculta stripSource) ----
    Item {
        id: strip
        width: backdrop.stripSize.width
        height: backdrop.stripSize.height
        clip: true

        Rectangle {
            anchors.fill: parent
            color: backdrop.wallpaper.fillColor
        }

        // La pantalla entera, colocada de forma que la tira quede dentro.
        Item {
            x: -backdrop.stripOrigin.x
            y: -backdrop.stripOrigin.y
            width: backdrop.screenW
            height: backdrop.screenH

            Image {
                id: image
                anchors.fill: parent
                visible: !backdrop.wallpaper.solidColor
                source: backdrop.wallpaper.solidColor ? "" : backdrop.wallpaper.imageUrl
                fillMode: backdrop.wallpaper.fillMode
                asynchronous: true
                cache: false
                smooth: true
                // Media resolución: se va a desenfocar.
                sourceSize: Qt.size(Math.ceil(backdrop.screenW / 2), Math.ceil(backdrop.screenH / 2))
            }
        }

        // Copia en espejo al otro lado del borde de la pantalla.
        Item {
            x: -backdrop.stripOrigin.x
            y: -backdrop.stripOrigin.y
            width: backdrop.screenW
            height: backdrop.screenH
            visible: image.visible
            transform: Scale {
                origin.x: backdrop.dock.position === "right" ? backdrop.screenW : 0
                origin.y: backdrop.screenH
                xScale: backdrop.dock.vertical ? -1 : 1
                yScale: backdrop.dock.vertical ? 1 : -1
            }

            Image {
                anchors.fill: parent
                source: image.source
                fillMode: image.fillMode
                asynchronous: true
                cache: false
                smooth: true
                sourceSize: image.sourceSize
            }
        }
    }

    ShaderEffectSource {
        id: stripSource
        sourceItem: strip
        hideSource: true
        visible: false
        textureSize: Qt.size(Math.max(1, Math.ceil(backdrop.stripSize.width / 2)),
                             Math.max(1, Math.ceil(backdrop.stripSize.height / 2)))
    }

    MultiEffect {
        id: blur
        width: backdrop.stripSize.width
        height: backdrop.stripSize.height
        source: stripSource
        autoPaddingEnabled: false
        blurEnabled: true
        blurMax: backdrop.blurRadius
        blur: Math.max(0, Math.min(1, backdrop.cfg.glassBlur / 100))
    }

    ShaderEffectSource {
        id: blurredSource
        sourceItem: blur
        hideSource: true
        visible: false
        smooth: true
        textureSize: stripSource.textureSize
    }
}
