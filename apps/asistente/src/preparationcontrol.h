// Cómo está la IA: cuánto falta para poder usarla en un equipo recién instalado (f9-bienvenida) y
// su interruptor (f9-centro).
//
// Lo hace un programa fijo del sistema, sin shell y sin red (QProcess):
//   - /usr/bin/soia-ia preparacion       en qué fase está y cuánto lleva descargado (JSON)
//   - /usr/bin/soia-ia encender|apagar   pide la contraseña con polkit (pkexec)
// Aquí no se descarga nada: lo hace soia-modelos.service, que comprueba nuestra firma.
#pragma once

#include <QElapsedTimer>
#include <QObject>
#include <QPointer>
#include <QProcess>
#include <QString>
#include <QTimer>
#include <QtQml/qqmlregistration.h>

class PreparationControl : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    // lista | descargando | esperando | sin_internet | red_medida | no_cabe | apagada, o vacío
    // si aún no se sabe (y entonces no se enseña nada).
    Q_PROPERTY(QString phase READ phase NOTIFY changed)
    // La IA todavía no se puede usar.
    Q_PROPERTY(bool pending READ pending NOTIFY changed)
    // Lo que ocupa el modelo que toca, en GB (0 si no se sabe).
    Q_PROPERTY(double totalGb READ totalGb NOTIFY changed)
    // De 0 a 1.
    Q_PROPERTY(double progress READ progress NOTIFY changed)
    // Minutos que faltan al ritmo que lleva, o -1 si aún no se puede decir.
    Q_PROPERTY(int minutesLeft READ minutesLeft NOTIFY changed)
    // Encendiéndola o apagándola (esperando a la contraseña o a soia-ia).
    Q_PROPERTY(bool switching READ switching NOTIFY switchingChanged)

public:
    explicit PreparationControl(QObject *parent = nullptr);

    QString phase() const;
    bool pending() const;
    double totalGb() const;
    double progress() const;
    int minutesLeft() const;
    bool switching() const;

    // Lo pregunta ahora y, mientras no esté lista, cada pocos segundos.
    Q_INVOKABLE void refresh();
    Q_INVOKABLE void turnOn();
    Q_INVOKABLE void turnOff();

Q_SIGNALS:
    void changed();
    void switchingChanged();
    // Algo que contar a la persona (ya en español). `error`: no se ha podido.
    void notice(const QString &message, bool error);

private:
    void read(const QByteArray &output);
    void turn(const QString &action);

    QString m_phase;
    double m_total = 0;
    double m_done = 0;
    // El ritmo se mide desde la primera lectura de esta descarga.
    double m_firstDone = 0;
    QElapsedTimer m_since;
    QTimer m_again;
    QPointer<QProcess> m_process;
    QPointer<QProcess> m_switchProcess;
};
