#include "searchcontrol.h"

#include <KLocalizedString>
#include <QJsonDocument>
#include <QJsonObject>

namespace
{
const QString SoiaIa = QStringLiteral("/usr/bin/soia-ia");
const QString Search = QStringLiteral("busqueda");
// Lo que puede devolver el programa: más es un error.
constexpr qint64 MaxOutput = 64 * 1024;

QString lastLine(const QByteArray &output)
{
    const QList<QByteArray> lines = output.trimmed().split('\n');
    return QString::fromUtf8(lines.isEmpty() ? QByteArray() : lines.constLast()).trimmed();
}

// Lo que se cuenta cuando ha ido bien.
QString doneMessage(const QString &action, const QByteArray &output)
{
    const QJsonObject reply = QJsonDocument::fromJson(output).object();
    if (action == QLatin1String("anadir")) {
        const QString folder = reply.value(QLatin1String("carpeta")).toString();
        return reply.value(QLatin1String("ya_estaba")).toBool()
            ? i18n("«%1» ya estaba en la búsqueda.", folder)
            : i18n("Añadida «%1».", folder);
    }
    if (action == QLatin1String("quitar")) {
        return i18n("Quitada «%1»: se ha borrado lo que había leído de ella. Tus documentos siguen igual.",
                    reply.value(QLatin1String("quitada")).toString());
    }
    return lastLine(output);
}
}

SearchControl::SearchControl(QObject *parent)
    : QObject(parent)
{
}

QVariantMap SearchControl::status() const
{
    return m_status;
}

bool SearchControl::unavailable() const
{
    return m_unavailable;
}

bool SearchControl::changing() const
{
    return !m_changeProcess.isNull();
}

void SearchControl::refresh()
{
    if (m_statusProcess) {
        m_refreshAgain = true;
        return;
    }
    m_refreshAgain = false;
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
        if (m_refreshAgain) {
            refresh();
        }
    });
    connect(process, &QProcess::errorOccurred, this, [this, process](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            process->deleteLater();
            m_statusProcess.clear();
            m_unavailable = m_status.isEmpty();
            Q_EMIT statusChanged();
        }
    });
    process->start(SoiaIa, {Search, QStringLiteral("estado")});
}

void SearchControl::activate()
{
    change({QStringLiteral("activar")});
}

void SearchControl::deactivate()
{
    change({QStringLiteral("desactivar")});
}

void SearchControl::addFolder(const QUrl &folder)
{
    if (!folder.isLocalFile()) {
        Q_EMIT notice(i18n("Solo se puede buscar en carpetas de este equipo."), true);
        return;
    }
    change({QStringLiteral("anadir"), folder.toLocalFile()});
}

void SearchControl::removeFolder(const QString &folder)
{
    change({QStringLiteral("quitar"), folder});
}

void SearchControl::change(const QStringList &arguments)
{
    if (m_changeProcess) {
        return;
    }
    const QString action = arguments.constFirst();
    auto *process = new QProcess(this);
    m_changeProcess = process;
    connect(process, &QProcess::finished, this, [this, process, action](int code, QProcess::ExitStatus exit) {
        const QByteArray output = process->read(MaxOutput);
        const QString problem = lastLine(process->readAllStandardError());
        process->deleteLater();
        m_changeProcess.clear();
        Q_EMIT changingChanged();
        if (exit == QProcess::NormalExit && code == 0) {
            Q_EMIT notice(doneMessage(action, output), false);
        } else if (code == 126 || code == 127) {
            // pkexec: la persona ha cancelado la contraseña o no tiene permiso.
            Q_EMIT notice(i18n("No se ha cambiado nada: hace falta permiso de administrador."), true);
        } else {
            Q_EMIT notice(problem.isEmpty() ? i18n("No se ha podido cambiar la búsqueda.") : problem, true);
        }
        refresh();
    });
    connect(process, &QProcess::errorOccurred, this, [this, process](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            process->deleteLater();
            m_changeProcess.clear();
            Q_EMIT changingChanged();
            Q_EMIT notice(i18n("Este sistema no tiene la búsqueda de SOIA."), true);
        }
    });
    Q_EMIT changingChanged();
    process->start(SoiaIa, QStringList{Search} + arguments);
}
