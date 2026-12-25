// Cliente del agente de SOIA: envía un mensaje y recibe la respuesta por el socket Unix
// del agente ($XDG_RUNTIME_DIR/soia/agente.sock). Protocolo: una línea JSON de ida
// ({"peticion": "..."}, {"confirmar": id}, {"deshacer": id}, {"historial": true}…) y una de
// vuelta (respuesta, acciones, pendiente, error, y hecho/deshecho/historial). Las preguntas
// piden además la respuesta en directo (decisión 58): antes de la línea final llegan otras con
// lo que consulta y lo que lleva escrito. Ver core/soia_core/daemon.py.
// Solo socket Unix (QLocalSocket): la interfaz no tiene red.
#pragma once

#include <QByteArray>
#include <QJsonObject>
#include <QJsonValue>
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

    // Todas ignoran la llamada si ya hay un mensaje en curso.
    // `follow`: sigue la conversación que se ve en la ventana («¿y el disco?»), que se llama
    // `talk`: el agente lleva una por ventana (decisión 76).
    Q_INVOKABLE void ask(const QString &text, bool follow, const QString &talk);
    // Resume, corrige, traduce (a `language`) o explica un texto. No entra en ninguna
    // conversación y el agente no guarda nada (decisión 80).
    Q_INVOKABLE void helpWithText(const QString &text, const QString &action, const QString &language);
    // Lo que ya se ha enseñado en esa conversación, para seguirla en otra ventana.
    Q_INVOKABLE void requestConversation(const QString &talk);
    // Carga ya la IA para que la primera pregunta no espere (no contesta nada útil).
    Q_INVOKABLE void prepare();
    // Fase 4: solo se envían cuando el usuario pulsa el botón correspondiente.
    Q_INVOKABLE void confirm(const QString &proposalId);
    Q_INVOKABLE void reject(const QString &proposalId);
    Q_INVOKABLE void undo(const QString &entryId);
    Q_INVOKABLE void requestHistory();
    Q_INVOKABLE void clearHistory();
    // Memoria de preferencias: verla, olvidar una cosa u olvidarlo todo.
    Q_INVOKABLE void requestMemory();
    Q_INVOKABLE void forget(const QString &itemId);
    Q_INVOKABLE void clearMemory();
    // Rutinas (f6-automatizaciones): verlas y quitar una.
    Q_INVOKABLE void requestRoutines();
    Q_INVOKABLE void removeRoutine(const QString &routineId);
    Q_INVOKABLE void pauseRoutine(const QString &routineId);
    Q_INVOKABLE void resumeRoutine(const QString &routineId);
    // «Ejecutar ahora»: como cuando toca (queda en el Historial y se puede deshacer).
    Q_INVOKABLE void runRoutine(const QString &routineId);

    // Sugerencias aprendidas del uso (f6-sugerencias-uso). Aceptar solo trae la propuesta
    // de la rutina («Hacerlo» / «No»): no crea nada sin confirmar.
    Q_INVOKABLE void requestSuggestions();
    Q_INVOKABLE void acceptSuggestion(const QString &suggestionId);
    Q_INVOKABLE void dismissSuggestion(const QString &suggestionId);
    Q_INVOKABLE void setSuggestionsEnabled(bool enabled);
    // Deja la respuesta en curso: el agente ve que se cierra la conexión y para la IA.
    Q_INVOKABLE void abort();

Q_SIGNALS:
    void busyChanged();
    // Lo que lleva escrito de la respuesta (entero, no solo lo nuevo).
    void writing(const QString &text);
    // Lo que está consultando («Medir el espacio libre de los discos.»).
    void consulting(const QString &summary);
    // Lo que ha averiguado, tal cual, antes de que la IA lo redacte.
    void consulted(const QString &data);
    // La respuesta del agente tal cual (claves: respuesta, acciones, pendiente, error).
    void replied(const QVariantMap &reply);
    // No se pudo hablar con el agente (mensaje para el usuario, ya en español).
    void failed(const QString &message);

private:
    void send(const QString &key, const QJsonValue &value);
    void sendRequest(const QJsonObject &request, int timeoutMs, qsizetype maxSize);
    void setBusy(bool busy);
    void finish();
    void onReadyRead();
    void onError(QLocalSocket::LocalSocketError error);

    QLocalSocket *m_socket = nullptr;
    QByteArray m_buffer;
    QTimer m_timeout;
    bool m_busy = false;
};
