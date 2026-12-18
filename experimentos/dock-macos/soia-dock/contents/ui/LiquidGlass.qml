// Cristal líquido de la barra: un sombreador (shaders/glass.frag) sobre la tira desenfocada
// del fondo de escritorio (GlassBackdrop.qml).
//
// Aquí solo se calculan sus entradas: cómo se pasa de un píxel de la barra a un píxel de la
// tira (la barra está en la escena girada de Dock.qml y se mueve al aumentar y al
// esconderse), de dónde viene la luz, dónde está el cursor y si toca esmerilar.
import QtQuick

ShaderEffect {
    id: glass

    required property var dock
    required property var backdrop          // GlassBackdrop (solo se crea cuando ya existe)
    required property real barX             // esquina de la barra en la escena del Dock
    required property real barY
    required property real cornerRadius
    required property color tintColor
    required property real tintAmount       // 0..1
    required property bool darkTheme

    readonly property var cfg: dock.cfg

    // ---- Barra → tira ----
    // Giro de la escena: 0 abajo, 90 a la izquierda, -90 a la derecha (en sentido horario).
    readonly property real theta: dock.contentRotation * Math.PI / 180
    readonly property point axisX: Qt.point(Math.round(Math.cos(theta)), Math.round(Math.sin(theta)))
    readonly property point axisY: Qt.point(-axisX.y, axisX.x)

    // Dónde coloca el compositor la ventana en la pantalla: anclada al borde del espacio
    // libre (sin las barras de Plasma) y centrada en él en el otro sentido.
    readonly property point windowPos: dock.position === "left" ? Qt.point(dock.areaX, dock.areaY + Math.floor((dock.areaH - dock.height) / 2))
                                     : dock.position === "right" ? Qt.point(dock.areaX + dock.areaW - dock.width, dock.areaY + Math.floor((dock.areaH - dock.height) / 2))
                                     : Qt.point(dock.areaX + Math.floor((dock.areaW - dock.width) / 2), dock.areaY + dock.areaH - dock.height)

    readonly property point texOrigin: {
        // Escena (sin girar) → ventana: la escena se gira alrededor de su centro.
        const cx = dock.mainLength / 2;
        const cy = dock.crossLength / 2;
        const sx = Math.round((dock.width - dock.mainLength) / 2);
        const sy = Math.round((dock.height - dock.crossLength) / 2);
        const vx = barX - cx;
        const vy = barY - cy;
        const wx = sx + cx + axisX.x * vx + axisY.x * vy;
        const wy = sy + cy + axisX.y * vx + axisY.y * vy;
        const o = backdrop.stripOrigin;
        return Qt.point(windowPos.x + wx - o.x, windowPos.y + wy - o.y);
    }
    readonly property size texSize: backdrop.stripSize

    // ---- Luz ----
    // Viene de arriba y algo a la izquierda de la pantalla; en la barra girada, de donde toque.
    readonly property point lightDir: Qt.point(-0.35 * axisX.x - 1.0 * axisX.y, -0.35 * axisY.x - 1.0 * axisY.y)
    readonly property point cursorPos: Qt.point(dock.baseLeft + dock.mouseU - barX, height * 0.2)
    readonly property real cursorGlow: cfg.cursorGlow && dock.hovering ? dock.zoom : 0

    // ---- Esmerilado ----
    // Sin fondo conocido detrás, o con una ventana pasando por detrás, el fondo de escritorio
    // no es lo que hay detrás: el cristal se esmerila (con una transición corta).
    readonly property real frostTarget: !backdrop.available || dock.covered ? 1 : 0
    property real frost: frostTarget
    Behavior on frost {
        enabled: glass.dock.animationsEnabled
        NumberAnimation { duration: 280; easing.type: Easing.OutCubic }
    }

    // Uniformes del sombreador (mismos nombres que en glass.frag).
    property variant source: backdrop.texture
    property variant sharpSource: backdrop.sharpTexture
    readonly property size barSize: Qt.size(width, height)
    readonly property real radius: cornerRadius
    readonly property real bevel: Math.max(4, Math.round(Math.min(width, height) * 0.24))
    readonly property real refraction: Math.max(0, Math.min(1, cfg.glassRefraction / 100))
    readonly property vector4d tint: Qt.vector4d(tintColor.r, tintColor.g, tintColor.b, tintAmount)
    readonly property vector4d frostColor: Qt.vector4d(tintColor.r, tintColor.g, tintColor.b, 1)
    readonly property real frostAlpha: Math.min(0.96, 0.74 + 0.25 * tintAmount)
    readonly property real dark: darkTheme ? 1 : 0

    fragmentShader: Qt.resolvedUrl("../shaders/glass.frag.qsb")
}
