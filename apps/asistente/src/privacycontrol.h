// Privacidad en el Centro de S.O.I.A. (f9-centro, decisión 71): comprobarla en vez de prometerla.
//
// Lo dice un programa fijo del sistema, sin permisos, sin shell y sin red (QProcess):
//   - /usr/bin/soia-privacy-check --json   si cada pieza de la IA está aislada de la red y qué
//                                          programas la están usando ahora mismo
// Aquí no se guarda ni se envía nada.
#pragma once

#include <QObject>
#include <QPointer>
#include <QProcess>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

class PrivacyControl : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    // Lo que devuelve «soia-privacy-check --json» (vacío hasta la primera lectura).
    Q_PROPERTY(QVariantMap status READ status NOTIFY statusChanged)
    // No se ha podido comprobar: se dice, no se da por bueno.
    Q_PROPERTY(bool unavailable READ unavailable NOTIFY statusChanged)

public:
    explicit PrivacyControl(QObject *parent = nullptr);

    QVariantMap status() const;
    bool unavailable() const;

    Q_INVOKABLE void refresh();
    // Abre la lista completa de conexiones, que viene en el sistema.
    Q_INVOKABLE void openList();

Q_SIGNALS:
    void statusChanged();

private:
    void failed();

    QVariantMap m_status;
    bool m_unavailable = false;
    QPointer<QProcess> m_process;
};
