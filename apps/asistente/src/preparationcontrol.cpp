#include "preparationcontrol.h"

#include <KLocalizedString>
#include <QJsonDocument>
#include <QJsonObject>

#include <algorithm>
#include <cmath>

namespace
{
const QString SoiaIa = QStringLiteral("/usr/bin/soia-ia");
// Lo que puede devolver el programa: más es un error.
constexpr qint64 MaxOutput = 4 * 1024;
constexpr int PollMs = 5000;
// Antes de este tiempo el ritmo no dice nada: los primeros segundos engañan.
constexpr qint64 MinSampleMs = 15000;
constexpr double BytesPerGb = 1e9;
}

PreparationControl::PreparationControl(QObject *parent)
    : QObject(parent)
{
    m_again.setSingleShot(true);
    m_again.setInterval(PollMs);
    connect(&m_again, &QTimer::timeout, this, &PreparationControl::refresh);
}

QString PreparationControl::phase() const
{
    return m_phase;
}

bool PreparationControl::pending() const
{
    return !m_phase.isEmpty() && m_phase != QLatin1String("lista");
}

double PreparationControl::totalGb() const
{
    return m_total / BytesPerGb;
}

double PreparationControl::progress() const
{
    return m_total > 0 ? std::clamp(m_done / m_total, 0.0, 1.0) : 0;
}

int PreparationControl::minutesLeft() const
{
    const double read = m_done - m_firstDone;
    if (!m_since.isValid() || m_since.elapsed() < MinSampleMs || read <= 0) {
        return -1;
    }
    const double msLeft = (m_total - m_done) * double(m_since.elapsed()) / read;
    return int(std::ceil(std::min(msLeft / 60000.0, 24.0 * 60)));
}

bool PreparationControl::switching() const
{
    return !m_switchProcess.isNull();
}

void PreparationControl::refresh()
{
    if (m_process) {
        return;
    }
    m_again.stop();
    auto *process = new QProcess(this);
    m_process = process;
    connect(process, &QProcess::finished, this, [this, process](int code, QProcess::ExitStatus exit) {
        process->deleteLater();
        m_process.clear();
        // Si falla una lectura suelta, se conserva lo último que se sabía.
        if (exit == QProcess::NormalExit && code == 0) {
            read(process->read(MaxOutput));
        }
        // Con la IA apagada o sin sitio para ella no hay nada que esperar.
        if (pending() && m_phase != QLatin1String("apagada") && m_phase != QLatin1String("no_cabe")) {
            m_again.start();
        }
    });
    connect(process, &QProcess::errorOccurred, this, [this, process](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            process->deleteLater();
            m_process.clear();
        }
    });
    process->start(SoiaIa, {QStringLiteral("preparacion")});
}

void PreparationControl::read(const QByteArray &output)
{
    const QJsonObject status = QJsonDocument::fromJson(output).object();
    const QString phase = status.value(QLatin1String("fase")).toString();
    if (phase.isEmpty()) {
        return;
    }
    const double done = status.value(QLatin1String("hecho")).toDouble();
    const bool downloading = phase == QLatin1String("descargando");
    // Una descarga nueva (o que ha vuelto a empezar) se mide desde cero.
    if (!downloading) {
        m_since.invalidate();
    } else if (!m_since.isValid() || done < m_done) {
        m_firstDone = done;
        m_since.start();
    }
    m_phase = phase;
    m_total = status.value(QLatin1String("total")).toDouble();
    m_done = done;
    Q_EMIT changed();
}

void PreparationControl::turnOn()
{
    turn(QStringLiteral("encender"));
}

void PreparationControl::turnOff()
{
    turn(QStringLiteral("apagar"));
}

void PreparationControl::turn(const QString &action)
{
    if (m_switchProcess) {
        return;
    }
    auto *process = new QProcess(this);
    m_switchProcess = process;
    const auto done = [this, process](const QString &error) {
        process->deleteLater();
        m_switchProcess.clear();
        Q_EMIT switchingChanged();
        // Bien o mal, el interruptor enseña cómo está de verdad.
        Q_EMIT notice(error, !error.isEmpty());
        refresh();
    };
    connect(process, &QProcess::finished, this, [done](int code, QProcess::ExitStatus exit) {
        if (exit == QProcess::NormalExit && code == 0) {
            done(QString());
        } else if (code == 126 || code == 127) {
            // pkexec: la persona ha cancelado la contraseña o no tiene permiso.
            done(i18n("No se ha cambiado nada: hace falta permiso de administrador."));
        } else {
            done(i18n("No se ha podido. La IA sigue como estaba."));
        }
    });
    connect(process, &QProcess::errorOccurred, this, [done](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            done(i18n("Este sistema no tiene interruptor de la IA."));
        }
    });
    Q_EMIT switchingChanged();
    process->start(SoiaIa, {action});
}
