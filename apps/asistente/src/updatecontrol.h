// Versiones del sistema en el Asistente (f8-volver-atras, decisión 66): ver cuál hay y volver a
// la anterior sin terminal.
//
// Todo pasa por un programa fijo del sistema, con argumentos fijos y sin shell (QProcess):
//   - /usr/bin/soia-version estado                     qué versiones hay y cuál arrancará (JSON)
//   - /usr/bin/soia-version volver|quedarse|reanudar   pide la contraseña de administrador (pkexec)
// Lo lanza solo la persona, con un botón. El agente de IA no tiene ninguna herramienta para esto
// (decisión 24).
#pragma once

#include <QObject>
#include <QPointer>
#include <QProcess>
#include <QString>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

class UpdateControl : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    // Lo que devuelve «soia-version estado» (vacío hasta la primera lectura).
    Q_PROPERTY(QVariantMap status READ status NOTIFY statusChanged)
    // No se ha podido leer el estado.
    Q_PROPERTY(bool unavailable READ unavailable NOTIFY statusChanged)
    // Esperando a que termine un cambio (o a la contraseña).
    Q_PROPERTY(bool changing READ changing NOTIFY changingChanged)

public:
    explicit UpdateControl(QObject *parent = nullptr);

    QVariantMap status() const;
    bool unavailable() const;
    bool changing() const;

    Q_INVOKABLE void refresh();
    // El próximo arranque será con la otra versión guardada.
    Q_INVOKABLE void goBack();
    // El próximo arranque será con la versión en marcha.
    Q_INVOKABLE void stay();
    // Quita la pausa de las actualizaciones.
    Q_INVOKABLE void resume();
    // Abre la pantalla de reinicio de Plasma, que pregunta antes de reiniciar.
    Q_INVOKABLE void askRestart();

Q_SIGNALS:
    void statusChanged();
    void changingChanged();
    // Algo que contar a la persona (ya en español). `error`: no se ha podido.
    void notice(const QString &message, bool error);

private:
    void change(const QString &action);

    QVariantMap m_status;
    bool m_unavailable = false;
    QPointer<QProcess> m_statusProcess;
    QPointer<QProcess> m_changeProcess;
};
