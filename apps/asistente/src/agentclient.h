// Cliente del agente de SOIA: envía una petición y recibe la respuesta por el socket Unix
// del agente ($XDG_RUNTIME_DIR/soia/agente.sock). Protocolo: una línea JSON de ida
// ({"peticion": "..."}) y una de vuelta (respuesta, acciones, pendiente, error).
// Solo socket Unix (QLocalSocket): la interfaz no tiene red.
#pragma once

#include <QByteArray>
#include <QLocalSocket>
#include <QObject>
#include <QString>
#include <QTimer>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

class AgentClient : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    Q_PROPERTY(bool busy READ busy NOTIFY busyChanged)
    Q_PROPERTY(QString socketPath READ socketPath CONSTANT)

public:
    explicit AgentClient(QObject *parent = nullptr);

    bool busy() const;
    QString socketPath() const;

    // Envía una pregunta al agente. Ignora la llamada si ya hay una en curso.
    Q_INVOKABLE void ask(const QString &text);
    Q_INVOKABLE void cancel();

Q_SIGNALS:
    void busyChanged();
    // La respuesta del agente tal cual (claves: respuesta, acciones, pendiente, error).
    void replied(const QVariantMap &reply);
    // No se pudo hablar con el agente (mensaje para el usuario, ya en español).
    void failed(const QString &message);

private:
    void setBusy(bool busy);
    void finish();
    void onReadyRead();
    void onError(QLocalSocket::LocalSocketError error);

    QLocalSocket *m_socket = nullptr;
    QByteArray m_buffer;
    QTimer m_timeout;
    bool m_busy = false;
};
