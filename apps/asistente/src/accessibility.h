// Lo que no se podría usar con el teclado o con un lector de pantalla (f12-accesibilidad).
// Solo lo usa «soia-asistente --comprobar», al construir la imagen.
#pragma once

#include <QStringList>

class QQuickWindow;

struct AccessibilityReport {
    int controls = 0; // cuántos se han mirado: si son cero, no se ha comprobado nada
    QStringList problems;
};

// Lo que se ve ahora en la ventana: qué controles no tienen nombre o no se alcanzan con Tab.
AccessibilityReport checkAccessibility(QQuickWindow *window);
