// Voz del Asistente (decisión 51): activarla, hablar al micrófono y oír las respuestas.
//
// La voz y la escucha no vienen descargadas: la persona las activa aquí, después de ver
// cuánto ocupan. Todo pasa por programas fijos del sistema, con argumentos fijos y sin shell
// (QProcess):
//   - /usr/bin/soia-ia voz estado              qué cabe, cuánto ocupa, si ya está (JSON)
//   - /usr/bin/soia-ia voz activar|desactivar  pide permiso con polkit (pkexec) y descarga o
//                                               borra los modelos firmados (soia-modelos)
//   - /usr/bin/soia-escuchar                   graba SOLO cuando la persona pulsa el micrófono
//                                               y escribe el texto en la salida estándar
//   - /usr/bin/soia-decir -                    lee en voz alta el texto que recibe por la
//                                               entrada estándar (como dato, nunca como orden)
// Ninguno tiene red: hablan con los servicios de voz y escucha por sockets Unix.
#pragma once

#include <QObject>
#include <QPointer>
#include <QProcess>
#include <QString>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

class VoiceControl : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    // Lo que devuelve «soia-ia voz estado» (vacío hasta la primera lectura).
    Q_PROPERTY(QVariantMap status READ status NOTIFY statusChanged)
    // La voz (salida) y la escucha (micrófono) están descargadas y se pueden usar.
    Q_PROPERTY(bool speechReady READ speechReady NOTIFY statusChanged)
    Q_PROPERTY(bool listenReady READ listenReady NOTIFY statusChanged)
    // Activando o desactivando (esperando a polkit o a soia-ia).
    Q_PROPERTY(bool changing READ changing NOTIFY changingChanged)
    // Grabando o transcribiendo lo que se ha dicho.
    Q_PROPERTY(bool listening READ listening NOTIFY listeningChanged)
    // Qué está pasando con el micrófono, para enseñarlo (vacío si nada).
    Q_PROPERTY(QString listenState READ listenState NOTIFY listeningChanged)
    Q_PROPERTY(bool speaking READ speaking NOTIFY speakingChanged)
    // «Leer las respuestas en voz alta»: apagado por defecto; se recuerda.
    Q_PROPERTY(bool readAloud READ readAloud WRITE setReadAloud NOTIFY readAloudChanged)

public:
    explicit VoiceControl(QObject *parent = nullptr);
    ~VoiceControl() override;

    QVariantMap status() const;
    bool speechReady() const;
    bool listenReady() const;
    bool changing() const;
    bool listening() const;
    QString listenState() const;
    bool speaking() const;
    bool readAloud() const;
    void setReadAloud(bool enabled);

    Q_INVOKABLE void refresh();
    Q_INVOKABLE void activate();
    Q_INVOKABLE void deactivate();
    // Graba hasta que la persona se calla (máximo 30 s) y devuelve el texto en heard().
    Q_INVOKABLE void startListening();
    // Deja de escuchar sin escribir nada.
    Q_INVOKABLE void cancelListening();
    Q_INVOKABLE void speak(const QString &text);
    Q_INVOKABLE void stopSpeaking();

Q_SIGNALS:
    void statusChanged();
    void changingChanged();
    void listeningChanged();
    void speakingChanged();
    void readAloudChanged();
    // Lo que ha dicho la persona, ya en texto (va al cuadro de texto, no se envía solo).
    void heard(const QString &text);
    // Algo que contar a la persona (ya en español).
    void notice(const QString &message);

private:
    void change(const QString &action);
    void setListenState(const QString &state);

    QVariantMap m_status;
    QPointer<QProcess> m_statusProcess;
    QPointer<QProcess> m_changeProcess;
    QPointer<QProcess> m_listenProcess;
    QPointer<QProcess> m_speakProcess;
    QString m_listenState;
    bool m_cancelled = false;
    bool m_readAloud = false;
};
