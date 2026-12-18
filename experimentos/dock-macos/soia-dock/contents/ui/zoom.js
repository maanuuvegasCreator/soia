.pragma library
// Cálculo del aumento de iconos del Dock (funciones puras, sin estado).
//
// Modelo: sobre la fila de iconos SIN aumentar (eje u) se define una "campana" de aumento
// centrada en el cursor m y de radio R:
//     campana(t) = (1 + cos(πt)) / 2   para |t| < 1,   0 fuera,   con t = (u − m) / R
// Cada trozo du de la fila se estira a (1 + g·campana) du, con g = (aumentoMáximo − 1)·z
// (z ∈ [0, 1] es la intensidad, que se anima al entrar y salir).
// La posición aumentada es la integral, que tiene forma cerrada:
//     X(u) = u + g·R·(G(t) − ½),   G(t) = (t + 1)/2 + sin(πt)/(2π)   en [−1, 1]
// Propiedades (las del Dock de macOS):
//   - X(m) = m: el punto bajo el cursor no se mueve, así que no hay "temblor".
//   - El icono bajo el cursor mide aumentoMáximo veces su tamaño; los vecinos, menos, de
//     forma continua (la derivada de X es continua: no hay saltos al mover el cursor).
//   - Los iconos lejanos solo se desplazan: la fila crece g·R/2 por cada lado.
// Coste: cada icono evalúa magnify() dos veces por evento de ratón (un seno cada una), sin
// crear objetos ni listas.

function cumulativeBell(t) {
    if (t <= -1) {
        return 0;
    }
    if (t >= 1) {
        return 1;
    }
    return (t + 1) / 2 + Math.sin(Math.PI * t) / (2 * Math.PI);
}

// Posición aumentada del punto u de la fila sin aumentar.
function magnify(u, mouse, radius, gain) {
    return u + gain * radius * (cumulativeBell((u - mouse) / radius) - 0.5);
}

// Índice del icono (huecos de ancho `slot` desde 0) bajo la coordenada aumentada x, o −1.
// magnify() es creciente, así que basta con recorrer los bordes en orden.
function indexAt(count, slot, x, mouse, radius, gain) {
    let left = magnify(0, mouse, radius, gain);
    for (let i = 0; i < count; ++i) {
        const right = magnify((i + 1) * slot, mouse, radius, gain);
        if (x >= left && x < right) {
            return i;
        }
        left = right;
    }
    return -1;
}

// --- Movimiento ---

// Muelle con amortiguamiento crítico (llega sin rebotar y conserva la velocidad si el
// objetivo cambia a medias). Se usa la solución exacta de la ecuación, no una integración
// numérica: es estable con cualquier paso de tiempo. omega en 1/s, dt en s.
// Devuelve siempre el mismo objeto (no crea basura en cada fotograma).
var spring = { x: 0, v: 0 };

function springStep(x, v, target, omega, dt) {
    const d = x - target;
    const e = Math.exp(-omega * dt);
    const c = v + omega * d;
    spring.x = target + (d + c * dt) * e;
    spring.v = (v - omega * c * dt) * e;
    return spring;
}
