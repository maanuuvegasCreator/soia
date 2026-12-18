// Ventanas de S.O.I.A. (experimento): animación al abrir y cerrar ventanas.
//
// Sustituye al efecto «Escalar» de KWin (misma categoría exclusiva: activar uno apaga el
// otro). Lo que cambia, y por qué (docs/dock-macos.md §6):
//
// - Recorrido corto: la ventana nace al 94 % de su tamaño, no al 80 %. En el primer
//   fotograma el borde de una ventana de 1000 px se mueve unos 6 px en vez de unos 23: el
//   movimiento se ve continuo, y el texto, al escalarse tan poco, apenas se emborrona.
// - Responde en el primer fotograma: al cerrar, «Escalar» usa una curva que arranca casi
//   parada (en los primeros 50 ms la ventana apenas cambia) y el cierre parece llegar tarde.
//   Aquí las dos curvas son de salida: el cambio empieza fuerte y termina suave, como un
//   muelle sin rebote.
// - La ventana se ve casi entera enseguida: a los dos tercios de la animación ya es opaca
//   al 96 % y su borde está a poco más de 1 px del final (en una ventana de 1000 px).
// - Si una ventana se cierra mientras aún aparece, su animación se redirige hacia el cierre
//   desde donde esté, sin saltar a tamaño completo.
//
// Cuesta lo mismo que «Escalar» (un escalado y una opacidad por fotograma, en la GPU).
// Abrir dura 220 ms y cerrar 160 ms (en «Escalar», 200 y 200). Respeta la velocidad de
// animación de Plasma (animationTime) y, como «Escalar», no anima menús, ventanas
// emergentes, la pantalla de bloqueo ni la propia interfaz de Plasma.
"use strict";

const OPEN_FROM_SCALE = 0.94;
const CLOSE_TO_SCALE = 0.95;

// Ventanas que animan otros efectos (inicio y cierre de sesión) o que no deben animarse.
const SKIPPED_CLASSES = new Set([
    "ksmserver ksmserver",
    "ksmserver-logout-greeter ksmserver-logout-greeter",
    "ksplashqml ksplashqml",
]);

function isPlasmaShell(window) {
    return window.windowClass === "plasmashell plasmashell"
        || window.windowClass === "plasmashell org.kde.plasmashell";
}

function shouldAnimate(window) {
    if (SKIPPED_CLASSES.has(window.windowClass)) {
        return false;
    }
    // La zona que se elige al hacer una captura de pantalla.
    if (window.windowClass === "spectacle org.kde.spectacle" && window.tag === "region-editor") {
        return false;
    }
    // De Plasma solo las ventanas con marco (diálogos de ajustes); el Dock, los paneles y
    // los menús, no.
    if (isPlasmaShell(window)) {
        return window.hasDecoration;
    }
    if (window.hasDecoration) {
        return true;
    }
    if (window.popupWindow || window.lockScreen || window.outline || !window.managed) {
        return false;
    }
    return window.normalWindow || window.dialog;
}

class SoiaWindowsEffect {
    constructor() {
        effect.configChanged.connect(() => this.loadTimes());
        effect.animationEnded.connect((window) => this.animationEnded(window));
        effects.windowAdded.connect((window) => this.windowAdded(window));
        effects.windowClosed.connect((window) => this.windowClosed(window));
        effects.windowDataChanged.connect((window, role) => this.windowDataChanged(window, role));
        this.loadTimes();
    }

    loadTimes() {
        this.openTime = animationTime(220);
        this.closeTime = animationTime(160);
    }

    // Mientras dura la animación, el desenfoque y el contraste de fondo de las ventanas que
    // los piden se mantienen (KWin los quita en ventanas transformadas). No cuesta nada en
    // las ventanas que no los piden.
    keepBackgroundEffects(window, keep) {
        window.setData(Effect.WindowForceBackgroundContrastRole, keep ? true : null);
        window.setData(Effect.WindowForceBlurRole, keep ? true : null);
    }

    // El zoom y el fundido de cada animación duran lo mismo y terminan a la vez.
    animationEnded(window) {
        delete window.soiaOpening;
        delete window.soiaClosing;
        this.keepBackgroundEffects(window, false);
    }

    windowAdded(window) {
        if (effects.hasActiveFullScreenEffect || !window.visible || !shouldAnimate(window)) {
            return;
        }
        if (effect.isGrabbed(window, Effect.WindowAddedGrabRole)) {
            return;
        }
        this.keepBackgroundEffects(window, true);
        // Curva de salida en los dos: con la misma duración, el fundido (que cambia más
        // por fotograma que el zoom) la deja opaca al 96 % a los dos tercios.
        window.soiaOpening = animate({
            window: window,
            duration: this.openTime,
            curve: QEasingCurve.OutCubic,
            animations: [
                { type: Effect.Scale, from: OPEN_FROM_SCALE },
                { type: Effect.Opacity, from: 0.0 },
            ],
        });
    }

    // Si aún está apareciendo, su animación se redirige hacia el cierre desde el punto en
    // que va. Devuelve false si ya había terminado.
    retargetOpening(window) {
        const ids = window.soiaOpening;
        delete window.soiaOpening;
        if (!ids || ids.length !== 2) {
            return false;
        }
        if (retarget(ids[0], CLOSE_TO_SCALE, this.closeTime)
                && retarget(ids[1], 0.0, this.closeTime)) {
            window.soiaClosing = ids;
            return true;
        }
        cancel(ids);
        return false;
    }

    windowClosed(window) {
        if (effects.hasActiveFullScreenEffect || !window.visible || window.skipsCloseAnimation
            || !shouldAnimate(window)) {
            return;
        }
        if (effect.isGrabbed(window, Effect.WindowClosedGrabRole)) {
            return;
        }
        if (this.retargetOpening(window)) {
            return;
        }
        this.keepBackgroundEffects(window, true);
        window.soiaClosing = animate({
            window: window,
            duration: this.closeTime,
            curve: QEasingCurve.OutCubic,
            animations: [
                { type: Effect.Scale, to: CLOSE_TO_SCALE },
                { type: Effect.Opacity, to: 0.0 },
            ],
        });
    }

    // Otro efecto se queda con la ventana (p. ej. uno de inicio de sesión): se suelta.
    windowDataChanged(window, role) {
        if (role === Effect.WindowAddedGrabRole && window.soiaOpening
                && effect.isGrabbed(window, role)) {
            cancel(window.soiaOpening);
            delete window.soiaOpening;
            this.keepBackgroundEffects(window, false);
        } else if (role === Effect.WindowClosedGrabRole && window.soiaClosing
                && effect.isGrabbed(window, role)) {
            cancel(window.soiaClosing);
            delete window.soiaClosing;
            this.keepBackgroundEffects(window, false);
        }
    }
}

new SoiaWindowsEffect();
