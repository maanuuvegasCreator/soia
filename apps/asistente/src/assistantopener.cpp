#include "assistantopener.h"

#include <KWaylandExtras>
#include <KWindowSystem>
#include <QCoreApplication>
#include <QProcess>
#include <QProcessEnvironment>

namespace
{
void launch(const QString &talk, const QString &token)
{
    QProcess process;
    process.setProgram(QCoreApplication::applicationFilePath());
    process.setArguments({QStringLiteral("--seguir"), talk});
    if (!token.isEmpty()) {
        QProcessEnvironment environment = QProcessEnvironment::systemEnvironment();
        environment.insert(QStringLiteral("XDG_ACTIVATION_TOKEN"), token);
        process.setProcessEnvironment(environment);
    }
    process.startDetached();
}
}

void AssistantOpener::open(QWindow *from, const QString &talk)
{
    if (!KWindowSystem::isPlatformWayland() || from == nullptr) {
        launch(talk, QString());
        Q_EMIT opened();
        return;
    }
    // En Wayland nadie se pone delante por su cuenta: la ventana con el foco pide un permiso de
    // un solo uso y se lo pasa a la que se abre.
    KWaylandExtras::xdgActivationToken(from, QStringLiteral("org.soia.Asistente")).then(this, [this, talk](const QString &token) {
        launch(talk, token);
        Q_EMIT opened();
    });
}
