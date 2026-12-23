// Asistente SOIA (f2-app-chat): ventana de chat con la IA local.
//
//   soia-asistente              abre la ventana (si ya está abierta, la trae al frente)
//   soia-asistente --bienvenida abre la ventana con la bienvenida (soia-bienvenida.service)
//   soia-asistente --comprobar  carga la interfaz sin mostrarla y sale (lo usa la construcción)
#include <KAboutData>
#include <KDBusService>
#include <KLocalizedQmlContext>
#include <KLocalizedString>
#include <QApplication>
#include <QCommandLineParser>
#include <QIcon>
#include <QQmlApplicationEngine>
#include <QQmlError>
#include <QQuickStyle>
#include <QQuickWindow>
#include <QTextStream>

#include <memory>

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    KLocalizedString::setApplicationDomain("soia-asistente");

    KAboutData about(QStringLiteral("soia-asistente"),
                     i18n("Asistente SOIA"),
                     QStringLiteral(SOIA_ASISTENTE_VERSION),
                     i18n("Asistente de IA local: responde sin enviar nada fuera del equipo."),
                     KAboutLicense::Apache_V2,
                     i18n("© El equipo de S.O.I.A."));
    // La voz, si se activa (decisión 51), usa modelos de terceros: su licencia pide citarlos.
    about.addCredit(i18n("Kyutai"), i18n("Pocket TTS, la voz básica (licencia CC-BY-4.0)."));
    about.addCredit(i18n("Qwen"), i18n("Qwen3-TTS, la voz de los equipos con tarjeta gráfica (Apache-2.0)."));
    about.addCredit(i18n("Cohere Labs"), i18n("Cohere Transcribe 2, la escucha (Apache-2.0)."));
    about.addCredit(i18n("Nomic AI"), i18n("Nomic Embed Text v2, la búsqueda de documentos (Apache-2.0)."));
    about.setDesktopFileName(QStringLiteral("org.soia.Asistente"));
    KAboutData::setApplicationData(about);
    QApplication::setWindowIcon(QIcon::fromTheme(QStringLiteral("dialog-messages")));

    QCommandLineParser parser;
    const QCommandLineOption check(QStringLiteral("comprobar"), i18n("Carga la interfaz sin mostrarla y sale."));
    parser.addOption(check);
    const QCommandLineOption welcome(QStringLiteral("bienvenida"), i18n("Enseña la bienvenida del primer inicio."));
    parser.addOption(welcome);
    about.setupCommandLine(&parser);
    parser.process(app);
    about.processCommandLine(&parser);
    const bool checkOnly = parser.isSet(check);

    // Estilo de KDE (sigue el tema del escritorio), salvo que se pida otro.
    if (qEnvironmentVariableIsEmpty("QT_QUICK_CONTROLS_STYLE")) {
        QQuickStyle::setStyle(QStringLiteral("org.kde.desktop"));
    }

    // Una sola ventana: si ya está abierta, esta segunda instancia la trae al frente y sale
    // aquí mismo (antes de crear otra ventana). Al comprobar no hay sesión de escritorio.
    std::unique_ptr<KDBusService> service;
    if (!checkOnly) {
        service = std::make_unique<KDBusService>(KDBusService::Unique);
    }

    QQmlApplicationEngine engine;
    KLocalization::setupLocalizedContext(&engine);
    // Al comprobar, un error en nuestro QML (no en el de KDE) hace fallar la construcción.
    bool broken = false;
    QObject::connect(&engine, &QQmlEngine::warnings, &app, [&broken](const QList<QQmlError> &warnings) {
        for (const QQmlError &warning : warnings) {
            broken = broken || warning.url().path().contains(QLatin1String("/org/soia/asistente/"));
        }
    });
    engine.loadFromModule("org.soia.asistente", "Main");
    if (engine.rootObjects().isEmpty()) {
        return 1;
    }
    if (checkOnly) {
        // La bienvenida se crea al enseñarla: así también se detecta un error en ella.
        QMetaObject::invokeMethod(engine.rootObjects().constFirst(), "showWelcome");
        QCoreApplication::processEvents();
        if (broken) {
            QTextStream(stderr) << "ERROR: la interfaz del asistente tiene errores (arriba).\n";
            return 1;
        }
        QTextStream(stdout) << "OK: la interfaz del asistente carga.\n";
        return 0;
    }
    if (parser.isSet(welcome)) {
        QMetaObject::invokeMethod(engine.rootObjects().constFirst(), "showWelcome");
    }

    QObject::connect(service.get(), &KDBusService::activateRequested, &app, [&engine, &welcome](const QStringList &arguments) {
        if (auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().constFirst())) {
            if (arguments.contains(QLatin1String("--") + welcome.names().constFirst())) {
                QMetaObject::invokeMethod(window, "showWelcome");
            }
            window->show();
            window->raise();
            window->requestActivate();
        }
    });

    return app.exec();
}
