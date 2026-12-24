// Pasa de la barra rápida a la ventana del Asistente con la conversación que había
// (f11-barra-rapida). Lanza este mismo programa, sin shell, con el nombre de la conversación:
// lo hablado no va en la orden, que otros programas podrían leer, sino que lo da el agente.
#pragma once

#include <QObject>
#include <QString>
#include <QWindow>
#include <QtQml/qqmlregistration.h>

class AssistantOpener : public QObject
{
    Q_OBJECT
    QML_ELEMENT

public:
    using QObject::QObject;

    // `from` es la ventana con el foco: se lo cede a la del Asistente.
    Q_INVOKABLE void open(QWindow *from, const QString &talk);

Q_SIGNALS:
    void opened();
};
