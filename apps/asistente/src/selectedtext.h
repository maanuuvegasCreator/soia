// El texto que la persona tiene seleccionado en otra ventana (f11-texto, decisión 80).
//
// Es la selección «primaria» del escritorio: la que se pega con el botón central, sin copiar nada.
// En Wayland solo puede leerla la ventana con el teclado, así que la barra la mira al abrirse y
// nunca mientras está escondida. Aquí solo se guarda en memoria, para enseñarla: al agente no le
// llega hasta que se pulsa un botón.
#pragma once

#include <QObject>
#include <QString>
#include <QtQml/qqmlregistration.h>

class QMimeData;

class SelectedText : public QObject
{
    Q_OBJECT
    QML_ELEMENT

public:
    explicit SelectedText(QObject *parent = nullptr);

    // Lo más que admite el agente (MAX_TEXT de core/soia_core/text_help.py).
    static constexpr qsizetype MaxText = 12000;

    // Mira qué hay seleccionado y avisa con `found`.
    Q_INVOKABLE void read();
    Q_INVOKABLE static bool tooLong(const QString &text);
    // Copia el texto tal cual: es la persona quien lo pega donde quiera.
    Q_INVOKABLE static void copy(const QString &text);
    // El texto de una selección; vacío si no se puede usar (no es texto o es una contraseña).
    static QString usable(const QMimeData *data);

Q_SIGNALS:
    // Vacío si no hay nada seleccionado.
    void found(const QString &text);
};
