// Búsqueda de documentos en el Asistente (decisión 56): activarla y elegir sus carpetas.
//
// Su modelo no viene descargado: la persona la activa aquí, después de ver cuánto ocupa. Todo
// pasa por un programa fijo del sistema, con argumentos fijos y sin shell (QProcess):
//   - /usr/bin/soia-ia busqueda estado              qué ocupa, si está y las carpetas (JSON)
//   - /usr/bin/soia-ia busqueda activar|desactivar  pide permiso con polkit (pkexec) y descarga
//                                                    o borra el modelo firmado (soia-modelos)
//   - /usr/bin/soia-ia busqueda anadir|quitar RUTA  cambia las carpetas del índice de la persona
//                                                    (la ruta es un argumento, nunca una orden)
// Aquí no se lee ningún documento: los lee el agente, y solo los de esas carpetas.
#pragma once

#include <QObject>
#include <QPointer>
#include <QProcess>
#include <QString>
#include <QUrl>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

class SearchControl : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    // Lo que devuelve «soia-ia busqueda estado» (vacío hasta la primera lectura).
    Q_PROPERTY(QVariantMap status READ status NOTIFY statusChanged)
    // No se ha podido leer el estado (por ejemplo, un sistema sin la búsqueda).
    Q_PROPERTY(bool unavailable READ unavailable NOTIFY statusChanged)
    // Activando, desactivando o cambiando una carpeta.
    Q_PROPERTY(bool changing READ changing NOTIFY changingChanged)

public:
    explicit SearchControl(QObject *parent = nullptr);

    QVariantMap status() const;
    bool unavailable() const;
    bool changing() const;

    Q_INVOKABLE void refresh();
    Q_INVOKABLE void activate();
    Q_INVOKABLE void deactivate();
    // La carpeta que la persona elige en el diálogo del sistema.
    Q_INVOKABLE void addFolder(const QUrl &folder);
    // La carpeta tal como la enseña el estado («~/Documentos»).
    Q_INVOKABLE void removeFolder(const QString &folder);

Q_SIGNALS:
    void statusChanged();
    void changingChanged();
    // Algo que contar a la persona (ya en español). `error`: no se ha podido.
    void notice(const QString &message, bool error);

private:
    void change(const QStringList &arguments);

    QVariantMap m_status;
    bool m_unavailable = false;
    bool m_refreshAgain = false; // algo ha cambiado mientras se leía el estado
    QPointer<QProcess> m_statusProcess;
    QPointer<QProcess> m_changeProcess;
};
