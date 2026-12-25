// Las respuestas del asistente, con formato (f9-asistente): listas, negrita, cursiva y código.
//
// El texto lo escribe un modelo, así que se trata como un dato: se escapa entero y solo se
// convierte ese formato. No se usa el Markdown de Qt a propósito: con él, una imagen o un enlace en la
// respuesta harían que la app saliera a internet (principio 2). tests/richtext_test.cpp lo comprueba.
#pragma once

#include <QObject>
#include <QString>
#include <QVariantList>
#include <QtQml/qqmlregistration.h>

class RichText : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON

public:
    explicit RichText(QObject *parent = nullptr);

    // El texto como HTML de Qt, para una etiqueta con textFormat: Text.RichText.
    Q_INVOKABLE static QString html(const QString &text);
    // Lo mismo sin marcas: para copiarlo y para los lectores de pantalla.
    Q_INVOKABLE static QString plain(const QString &text);
    Q_INVOKABLE static void copy(const QString &text);
    // Los cambios de un texto corregido, como los manda el agente ([["igual", "…"], ["quita", "…"],
    // ["pone", "…"]]): lo que se quita, tachado, y lo que se pone, subrayado. Además del color, para
    // que se distinga sin él. Lo que no se conoce no se enseña como si fuera del texto.
    Q_INVOKABLE static QString changes(const QVariantList &list, const QString &removed, const QString &added);
};
