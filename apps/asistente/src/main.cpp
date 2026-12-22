// Asistente SOIA (f2-app-chat): ventana de chat con la IA local.
//
//   soia-asistente              abre la ventana (si ya está abierta, la trae al frente)
//   soia-asistente --comprobar  carga la interfaz sin mostrarla y sale (lo usa la construcción)
#include <KAboutData>
#include <KDBusService>
#include <KLocalizedQmlContext>
#include <KLocalizedString>
#include <QApplication>
#include <QCommandLineParser>
#include <QIcon>
#include <QQmlApplicationEngine>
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
    engine.loadFromModule("org.soia.asistente", "Main");
    if (engine.rootObjects().isEmpty()) {
        return 1;
    }
    if (checkOnly) {
        QTextStream(stdout) << "OK: la interfaz del asistente carga.\n";
        return 0;
    }

    QObject::connect(service.get(), &KDBusService::activateRequested, &app, [&engine] {
        if (auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().constFirst())) {
            window->show();
            window->raise();
            window->requestActivate();
        }
    });

    return app.exec();
}
