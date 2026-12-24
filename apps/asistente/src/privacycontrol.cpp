#include "privacycontrol.h"

#include <QDesktopServices>
#include <QJsonDocument>
#include <QJsonObject>
#include <QUrl>

namespace
{
const QString PrivacyCheck = QStringLiteral("/usr/bin/soia-privacy-check");
const QString ConnectionsDoc = QStringLiteral("/usr/share/doc/soia/conexiones.md");
// Lo que puede devolver el programa: más es un error.
constexpr qint64 MaxOutput = 256 * 1024;
}

PrivacyControl::PrivacyControl(QObject *parent)
    : QObject(parent)
{
}

QVariantMap PrivacyControl::status() const
{
    return m_status;
}

bool PrivacyControl::unavailable() const
{
    return m_unavailable;
}

void PrivacyControl::refresh()
{
    if (m_process) {
        return;
    }
    auto *process = new QProcess(this);
    m_process = process;
    connect(process, &QProcess::finished, this, [this, process](int code, QProcess::ExitStatus exit) {
        process->deleteLater();
        m_process.clear();
        const QJsonDocument doc = QJsonDocument::fromJson(process->read(MaxOutput));
        if (exit != QProcess::NormalExit || code != 0 || !doc.isObject()) {
            failed();
            return;
        }
        m_status = doc.object().toVariantMap();
        m_unavailable = false;
        Q_EMIT statusChanged();
    });
    connect(process, &QProcess::errorOccurred, this, [this, process](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            process->deleteLater();
            m_process.clear();
            failed();
        }
    });
    process->start(PrivacyCheck, {QStringLiteral("--json")});
}

// Lo que se comprobó antes ya no vale: aquí no se conserva lo último, como en las demás páginas.
void PrivacyControl::failed()
{
    m_status.clear();
    m_unavailable = true;
    Q_EMIT statusChanged();
}

void PrivacyControl::openList()
{
    QDesktopServices::openUrl(QUrl::fromLocalFile(ConnectionsDoc));
}
