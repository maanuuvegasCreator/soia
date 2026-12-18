#include "voicecontrol.h"

#include <KLocalizedString>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSettings>

#include <csignal>

namespace
{
const QString SoiaIa = QStringLiteral("/usr/bin/soia-ia");
const QString Listen = QStringLiteral("/usr/bin/soia-escuchar");
const QString Speak = QStringLiteral("/usr/bin/soia-decir");
// Lo que se lee en voz alta como mucho (una respuesta larga se corta: se puede leer en pantalla).
constexpr qsizetype MaxSpeech = 4000;
// Lo que puede devolver un programa: más es un error.
constexpr qint64 MaxOutput = 64 * 1024;

QSettings settings()
{
    return QSettings(QStringLiteral("soia"), QStringLiteral("asistente"));
}

// Para un programa con SIGINT (como Ctrl+C): soia-escuchar y soia-decir paran PipeWire al
// recibirlo. Si no termina en 2 s, se mata.
void interrupt(QProcess *process)
{
    if (!process || process->state() == QProcess::NotRunning) {
        return;
    }
    const qint64 pid = process->processId();
    if (pid > 0) {
        ::kill(static_cast<pid_t>(pid), SIGINT);
    }
    if (!process->waitForFinished(2000)) {
        process->kill();
    }
}

QString lastLine(const QByteArray &output)
{
    const QList<QByteArray> lines = output.trimmed().split('\n');
    QString line = QString::fromUtf8(lines.isEmpty() ? QByteArray() : lines.constLast()).trimmed();
    if (line.startsWith(QStringLiteral("ERROR: "))) {
        line = line.mid(7);
    }
    return line;
}
}

VoiceControl::VoiceControl(QObject *parent)
    : QObject(parent)
    , m_readAloud(settings().value(QStringLiteral("voz/leer"), false).toBool())
{
}

VoiceControl::~VoiceControl()
{
    interrupt(m_listenProcess);
    interrupt(m_speakProcess);
}

QVariantMap VoiceControl::status() const
{
    return m_status;
}

bool VoiceControl::speechReady() const
{
    return m_status.value(QStringLiteral("voz")).toMap().value(QStringLiteral("instalada")).toBool()
        && !m_status.value(QStringLiteral("ia_apagada")).toBool();
}

bool VoiceControl::listenReady() const
{
    return m_status.value(QStringLiteral("escucha")).toMap().value(QStringLiteral("instalada")).toBool()
        && !m_status.value(QStringLiteral("ia_apagada")).toBool();
}

bool VoiceControl::changing() const
{
    return !m_changeProcess.isNull();
}

bool VoiceControl::listening() const
{
    return !m_listenProcess.isNull();
}

QString VoiceControl::listenState() const
{
    return m_listenState;
}

bool VoiceControl::speaking() const
{
    return !m_speakProcess.isNull();
}

bool VoiceControl::readAloud() const
{
    return m_readAloud;
}

void VoiceControl::setReadAloud(bool enabled)
{
    if (m_readAloud == enabled) {
        return;
    }
    m_readAloud = enabled;
    auto store = settings();
    store.setValue(QStringLiteral("voz/leer"), enabled);
    if (!enabled) {
        stopSpeaking();
    }
    Q_EMIT readAloudChanged();
}

void VoiceControl::refresh()
{
    if (m_statusProcess) {
        return;
    }
    auto *process = new QProcess(this);
    m_statusProcess = process;
    connect(process, &QProcess::finished, this, [this, process](int code, QProcess::ExitStatus exit) {
        process->deleteLater();
        const QByteArray output = process->read(MaxOutput);
        if (exit != QProcess::NormalExit || code != 0) {
            return; // sin estado: la página dice que no se ha podido comprobar
        }
        const QJsonDocument doc = QJsonDocument::fromJson(output);
        if (doc.isObject()) {
            m_status = doc.object().toVariantMap();
            Q_EMIT statusChanged();
        }
    });
    connect(process, &QProcess::errorOccurred, this, [process](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            process->deleteLater();
        }
    });
    process->start(SoiaIa, {QStringLiteral("voz"), QStringLiteral("estado")});
}

void VoiceControl::activate()
{
    change(QStringLiteral("activar"));
}

void VoiceControl::deactivate()
{
    stopSpeaking();
    cancelListening();
    change(QStringLiteral("desactivar"));
}

void VoiceControl::change(const QString &action)
{
    if (m_changeProcess) {
        return;
    }
    auto *process = new QProcess(this);
    m_changeProcess = process;
    process->setProcessChannelMode(QProcess::MergedChannels);
    connect(process, &QProcess::finished, this, [this, process, action](int code, QProcess::ExitStatus exit) {
        const QString said = lastLine(process->read(MaxOutput));
        process->deleteLater();
        m_changeProcess.clear();
        Q_EMIT changingChanged();
        if (exit == QProcess::NormalExit && code == 0) {
            Q_EMIT notice(said);
        } else if (code == 126 || code == 127) {
            // pkexec: la persona ha cancelado la contraseña o no tiene permiso.
            Q_EMIT notice(i18n("No se ha cambiado nada: hace falta permiso de administrador."));
        } else {
            Q_EMIT notice(said.isEmpty() ? i18n("No se ha podido cambiar la voz.") : said);
        }
        refresh();
    });
    connect(process, &QProcess::errorOccurred, this, [this, process](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            process->deleteLater();
            m_changeProcess.clear();
            Q_EMIT changingChanged();
            Q_EMIT notice(i18n("Este sistema no tiene la voz de SOIA."));
        }
    });
    Q_EMIT changingChanged();
    process->start(SoiaIa, {QStringLiteral("voz"), action});
}

void VoiceControl::setListenState(const QString &state)
{
    if (m_listenState != state) {
        m_listenState = state;
        Q_EMIT listeningChanged();
    }
}

void VoiceControl::startListening()
{
    if (m_listenProcess) {
        return;
    }
    stopSpeaking(); // que no se oiga a sí misma
    m_cancelled = false;
    auto *process = new QProcess(this);
    m_listenProcess = process;
    // Lo que va diciendo («Habla cuando quieras…», «Te escucho…») sale por stderr.
    connect(process, &QProcess::readyReadStandardError, this, [this, process] {
        const QString line = lastLine(process->readAllStandardError());
        if (line.startsWith(QStringLiteral("Te escucho"))) {
            setListenState(i18n("Te escucho… Cuando te calles, escribo lo que has dicho."));
        } else if (!line.isEmpty() && !line.startsWith(QStringLiteral("Habla"))) {
            m_listenState = line; // un error: se enseña al acabar
        }
    });
    connect(process, &QProcess::finished, this, [this, process](int code, QProcess::ExitStatus exit) {
        const QString text = QString::fromUtf8(process->read(MaxOutput)).trimmed();
        const QString error = m_listenState;
        process->deleteLater();
        m_listenProcess.clear();
        setListenState(QString());
        Q_EMIT listeningChanged();
        if (m_cancelled) {
            return;
        }
        if (exit == QProcess::NormalExit && code == 0 && !text.isEmpty()) {
            Q_EMIT heard(text);
        } else if (code == 2) {
            Q_EMIT notice(i18n("No he oído nada. Pulsa el micrófono y habla cuando quieras."));
        } else {
            Q_EMIT notice(i18n("No he podido escucharte: %1", error));
        }
    });
    connect(process, &QProcess::errorOccurred, this, [this, process](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            process->deleteLater();
            m_listenProcess.clear();
            setListenState(QString());
            Q_EMIT listeningChanged();
            Q_EMIT notice(i18n("Este sistema no tiene la escucha de SOIA."));
        }
    });
    setListenState(i18n("Habla cuando quieras: te escucho hasta que te calles."));
    process->start(Listen, {});
    process->closeWriteChannel();
}

void VoiceControl::cancelListening()
{
    if (!m_listenProcess) {
        return;
    }
    m_cancelled = true;
    interrupt(m_listenProcess);
}

void VoiceControl::speak(const QString &text)
{
    const QString said = text.trimmed().left(MaxSpeech);
    if (said.isEmpty() || !speechReady()) {
        return;
    }
    stopSpeaking();
    auto *process = new QProcess(this);
    m_speakProcess = process;
    process->setStandardOutputFile(QProcess::nullDevice());
    process->setStandardErrorFile(QProcess::nullDevice());
    connect(process, &QProcess::finished, this, [this, process] {
        process->deleteLater();
        if (m_speakProcess == process) {
            m_speakProcess.clear();
        }
        Q_EMIT speakingChanged();
    });
    connect(process, &QProcess::errorOccurred, this, [this, process](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            process->deleteLater();
            m_speakProcess.clear();
            Q_EMIT speakingChanged();
        }
    });
    Q_EMIT speakingChanged();
    // El texto va por la entrada estándar: es un dato que se lee, nunca una orden.
    process->start(Speak, {QStringLiteral("-")});
    process->write(said.toUtf8());
    process->closeWriteChannel();
}

void VoiceControl::stopSpeaking()
{
    if (m_speakProcess) {
        QProcess *process = m_speakProcess;
        m_speakProcess.clear();
        interrupt(process);
        Q_EMIT speakingChanged();
    }
}
