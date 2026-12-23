#include "updatecontrol.h"

#include <KLocalizedString>
#include <QDBusConnection>
#include <QDBusMessage>
#include <QDBusPendingCallWatcher>
#include <QDBusPendingReply>
#include <QJsonDocument>
#include <QJsonObject>

namespace
{
const QString SoiaVersion = QStringLiteral("/usr/bin/soia-version");
// Lo que puede devolver el programa: más es un error.
constexpr qint64 MaxOutput = 64 * 1024;
}

UpdateControl::UpdateControl(QObject *parent)
    : QObject(parent)
{
}

QVariantMap UpdateControl::status() const
{
    return m_status;
}

bool UpdateControl::unavailable() const
{
    return m_unavailable;
}

bool UpdateControl::changing() const
{
    return !m_changeProcess.isNull();
}

void UpdateControl::refresh()
{
    if (m_statusProcess) {
        return;
    }
    auto *process = new QProcess(this);
    m_statusProcess = process;
    connect(process, &QProcess::finished, this, [this, process](int code, QProcess::ExitStatus exit) {
        process->deleteLater();
        m_statusProcess.clear();
        const QJsonDocument doc = QJsonDocument::fromJson(process->read(MaxOutput));
        const bool ok = exit == QProcess::NormalExit && code == 0 && doc.isObject();
        // Si falla una lectura suelta, se conserva lo último que se sabía.
        if (ok) {
            m_status = doc.object().toVariantMap();
        }
        m_unavailable = !ok && m_status.isEmpty();
        Q_EMIT statusChanged();
    });
    connect(process, &QProcess::errorOccurred, this, [this, process](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            process->deleteLater();
            m_statusProcess.clear();
            m_unavailable = m_status.isEmpty();
            Q_EMIT statusChanged();
        }
    });
    process->start(SoiaVersion, {QStringLiteral("estado")});
}

void UpdateControl::goBack()
{
    change(QStringLiteral("volver"));
}

void UpdateControl::stay()
{
    change(QStringLiteral("quedarse"));
}

void UpdateControl::resume()
{
    change(QStringLiteral("reanudar"));
}

void UpdateControl::change(const QString &action)
{
    if (m_changeProcess) {
        return;
    }
    auto *process = new QProcess(this);
    m_changeProcess = process;
    connect(process, &QProcess::finished, this, [this, process, action](int code, QProcess::ExitStatus exit) {
        const QString done = QString::fromUtf8(process->read(MaxOutput)).trimmed();
        process->deleteLater();
        m_changeProcess.clear();
        Q_EMIT changingChanged();
        if (exit == QProcess::NormalExit && code == 0) {
            // Al elegir versión, la página ya enseña cuál arrancará: basta con quitar el aviso.
            Q_EMIT notice(action == QLatin1String("reanudar") ? done : QString(), false);
        } else if (code == 126 || code == 127) {
            // pkexec: la persona ha cancelado la contraseña o no tiene permiso.
            Q_EMIT notice(i18n("No se ha cambiado nada: hace falta permiso de administrador."), true);
        } else {
            Q_EMIT notice(i18n("No se ha podido cambiar de versión. Todo sigue como estaba."), true);
        }
        refresh();
    });
    connect(process, &QProcess::errorOccurred, this, [this, process](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            process->deleteLater();
            m_changeProcess.clear();
            Q_EMIT changingChanged();
            Q_EMIT notice(i18n("Este sistema no puede cambiar de versión desde aquí."), true);
        }
    });
    Q_EMIT changingChanged();
    process->start(SoiaVersion, {action});
}

void UpdateControl::askRestart()
{
    const QDBusMessage call = QDBusMessage::createMethodCall(QStringLiteral("org.kde.LogoutPrompt"),
                                                             QStringLiteral("/LogoutPrompt"),
                                                             QStringLiteral("org.kde.LogoutPrompt"),
                                                             QStringLiteral("promptReboot"));
    auto *watcher = new QDBusPendingCallWatcher(QDBusConnection::sessionBus().asyncCall(call), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, watcher] {
        const QDBusPendingReply<> reply = *watcher;
        watcher->deleteLater();
        if (reply.isError()) {
            Q_EMIT notice(i18n("No se ha podido abrir la pantalla de reinicio: reinicia desde el menú de inicio."), true);
        }
    });
}
