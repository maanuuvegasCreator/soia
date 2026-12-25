#include "agentclient.h"

#include <KLocalizedString>
#include <QJsonDocument>
#include <QJsonObject>
#include <QStandardPaths>

namespace
{
// Igual que MAX_REQUEST del agente (core/soia_core/daemon.py).
constexpr qsizetype MaxRequest = 16000;
// Igual que MAX_TEXT_REQUEST: las que llevan un texto seleccionado.
constexpr qsizetype MaxTextRequest = 73000;
// Una respuesta nunca debería pasar de esto; si pasa, algo va mal.
constexpr qsizetype MaxReply = 4 * 1024 * 1024;
// La primera pregunta tras un rato sin uso incluye cargar el modelo (carga bajo demanda): en
// un equipo lento, varios minutos (decisión 50). Igual que REPLY_TIMEOUT de daemon.py.
constexpr int TimeoutMs = 1800 * 1000;
// Confirmar o deshacer puede instalar o quitar una aplicación: hasta una hora de descarga
// más margen (igual que ACTION_TIMEOUT de core/soia_core/daemon.py).
constexpr int ActionTimeoutMs = 3900 * 1000;
}

AgentClient::AgentClient(QObject *parent)
    : QObject(parent)
{
    m_timeout.setSingleShot(true);
    connect(&m_timeout, &QTimer::timeout, this, [this] {
        finish();
        Q_EMIT failed(i18n("El asistente ha tardado demasiado en responder. Prueba otra vez."));
    });
}

bool AgentClient::busy() const
{
    return m_busy;
}

QString AgentClient::socketPath() const
{
    // SOIA_AGENTE_SOCKET solo para pruebas; lo normal es el socket de la sesión.
    const QString custom = qEnvironmentVariable("SOIA_AGENTE_SOCKET");
    if (!custom.isEmpty()) {
        return custom;
    }
    return QStandardPaths::writableLocation(QStandardPaths::RuntimeLocation) + QStringLiteral("/soia/agente.sock");
}

void AgentClient::setBusy(bool busy)
{
    if (m_busy != busy) {
        m_busy = busy;
        Q_EMIT busyChanged();
    }
}

void AgentClient::ask(const QString &text, bool follow, const QString &talk)
{
    const QString question = text.trimmed();
    if (question.isEmpty()) {
        return;
    }
    QJsonObject request;
    request.insert(QStringLiteral("peticion"), question);
    request.insert(QStringLiteral("en_directo"), true);
    request.insert(QStringLiteral("seguir"), follow);
    request.insert(QStringLiteral("conversacion"), talk);
    sendRequest(request, TimeoutMs, MaxRequest);
}

void AgentClient::helpWithText(const QString &text, const QString &action, const QString &language)
{
    QJsonObject request;
    request.insert(QStringLiteral("texto"), text);
    request.insert(QStringLiteral("accion"), action);
    if (!language.isEmpty()) {
        request.insert(QStringLiteral("idioma"), language);
    }
    request.insert(QStringLiteral("en_directo"), true);
    sendRequest(request, TimeoutMs, MaxTextRequest);
}

void AgentClient::requestConversation(const QString &talk)
{
    send(QStringLiteral("conversacion"), talk);
}

void AgentClient::prepare()
{
    send(QStringLiteral("preparar"), true);
}

void AgentClient::confirm(const QString &proposalId)
{
    send(QStringLiteral("confirmar"), proposalId);
}

void AgentClient::reject(const QString &proposalId)
{
    send(QStringLiteral("cancelar"), proposalId);
}

void AgentClient::undo(const QString &entryId)
{
    send(QStringLiteral("deshacer"), entryId);
}

void AgentClient::requestHistory()
{
    send(QStringLiteral("historial"), true);
}

void AgentClient::clearHistory()
{
    send(QStringLiteral("borrar_historial"), true);
}

void AgentClient::requestMemory()
{
    send(QStringLiteral("memoria"), true);
}

void AgentClient::forget(const QString &itemId)
{
    send(QStringLiteral("olvidar"), itemId);
}

void AgentClient::clearMemory()
{
    send(QStringLiteral("borrar_memoria"), true);
}

void AgentClient::requestRoutines()
{
    send(QStringLiteral("rutinas"), true);
}

void AgentClient::removeRoutine(const QString &routineId)
{
    send(QStringLiteral("borrar_rutina"), routineId);
}

void AgentClient::pauseRoutine(const QString &routineId)
{
    send(QStringLiteral("pausar_rutina"), routineId);
}

void AgentClient::resumeRoutine(const QString &routineId)
{
    send(QStringLiteral("reactivar_rutina"), routineId);
}

void AgentClient::runRoutine(const QString &routineId)
{
    send(QStringLiteral("ejecutar_rutina"), routineId);
}

void AgentClient::requestSuggestions()
{
    send(QStringLiteral("sugerencias"), true);
}

void AgentClient::acceptSuggestion(const QString &suggestionId)
{
    send(QStringLiteral("aceptar_sugerencia"), suggestionId);
}

void AgentClient::dismissSuggestion(const QString &suggestionId)
{
    send(QStringLiteral("descartar_sugerencia"), suggestionId);
}

void AgentClient::setSuggestionsEnabled(bool enabled)
{
    send(QStringLiteral("activar_sugerencias"), enabled);
}

void AgentClient::send(const QString &key, const QJsonValue &value)
{
    const bool slow = key == QLatin1String("confirmar") || key == QLatin1String("deshacer")
        || key == QLatin1String("ejecutar_rutina");
    QJsonObject request;
    request.insert(key, value);
    sendRequest(request, slow ? ActionTimeoutMs : TimeoutMs, MaxRequest);
}

void AgentClient::sendRequest(const QJsonObject &request, int timeoutMs, qsizetype maxSize)
{
    if (m_busy) {
        return;
    }
    QByteArray line = QJsonDocument(request).toJson(QJsonDocument::Compact);
    line.append('\n');
    if (line.size() > maxSize) {
        Q_EMIT failed(maxSize == MaxRequest ? i18n("La pregunta es demasiado larga.") : i18n("El texto es demasiado largo. Selecciona un trozo más corto."));
        return;
    }

    m_buffer.clear();
    m_socket = new QLocalSocket(this);
    connect(m_socket, &QLocalSocket::readyRead, this, &AgentClient::onReadyRead);
    connect(m_socket, &QLocalSocket::errorOccurred, this, &AgentClient::onError);
    connect(m_socket, &QLocalSocket::connected, this, [this, line] {
        m_socket->write(line);
    });
    setBusy(true);
    m_timeout.start(timeoutMs);
    m_socket->connectToServer(socketPath());
}

void AgentClient::abort()
{
    finish();
}

void AgentClient::finish()
{
    m_timeout.stop();
    if (m_socket) {
        m_socket->disconnect(this);
        m_socket->abort();
        m_socket->deleteLater();
        m_socket = nullptr;
    }
    m_buffer.clear();
    setBusy(false);
}

void AgentClient::onReadyRead()
{
    m_buffer.append(m_socket->readAll());
    if (m_buffer.size() > MaxReply) {
        finish();
        Q_EMIT failed(i18n("El asistente ha devuelto una respuesta que no se entiende."));
        return;
    }
    // Al avisar a la ventana, esta puede cancelar (m_socket pasa a ser nulo): se deja ahí.
    while (m_socket) {
        const qsizetype end = m_buffer.indexOf('\n');
        if (end < 0) {
            return;
        }
        QJsonParseError parseError;
        const QJsonDocument document = QJsonDocument::fromJson(m_buffer.left(end), &parseError);
        m_buffer.remove(0, end + 1);
        if (parseError.error != QJsonParseError::NoError || !document.isObject()) {
            finish();
            Q_EMIT failed(i18n("El asistente ha devuelto una respuesta que no se entiende."));
            return;
        }
        const QJsonObject message = document.object();
        if (message.contains(QLatin1String("parcial"))) {
            Q_EMIT writing(message.value(QLatin1String("parcial")).toString());
        } else if (message.contains(QLatin1String("consultando"))) {
            Q_EMIT consulting(message.value(QLatin1String("consultando")).toString());
        } else if (message.contains(QLatin1String("consultado"))) {
            Q_EMIT consulted(message.value(QLatin1String("consultado")).toString());
        } else {
            finish();
            Q_EMIT replied(message.toVariantMap());
            return;
        }
    }
}

void AgentClient::onError(QLocalSocket::LocalSocketError error)
{
    // Si el agente cierra tras escribir la línea entera, la respuesta ya se ha tratado.
    if (!m_socket) {
        return;
    }
    QString message;
    switch (error) {
    case QLocalSocket::ServerNotFoundError:
    case QLocalSocket::ConnectionRefusedError:
        message = i18n("El asistente no está en marcha. Si acabas de encender el equipo, espera un momento; si has apagado la IA, vuelve a encenderla.");
        break;
    case QLocalSocket::PeerClosedError:
        message = i18n("El asistente ha cerrado la conversación sin responder. Prueba otra vez.");
        break;
    default:
        message = i18n("No se puede hablar con el asistente (%1).", m_socket->errorString());
        break;
    }
    finish();
    Q_EMIT failed(message);
}
