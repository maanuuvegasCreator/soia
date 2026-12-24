// Asistente SOIA (f2-app-chat): ventana de chat con la IA local.
//
//   soia-asistente              abre la ventana (si ya está abierta, la trae al frente)
//   soia-asistente --bienvenida abre la ventana con la bienvenida (soia-bienvenida.service)
//   soia-asistente --seguir N   sigue en la ventana la conversación N, la de la barra rápida
//   soia-asistente --barra      enseña la barra rápida, o la esconde (org.soia.Barra.desktop)
//   soia-asistente --centro     abre la ventana en el Centro de S.O.I.A. (org.soia.Centro.desktop)
//   soia-asistente --comprobar  carga la interfaz sin mostrarla y sale (lo usa la construcción)
#include "accessibility.h"

#include <KAboutData>
#include <KDBusService>
#include <KLocalizedQmlContext>
#include <KLocalizedString>
#include <QAccessible>
#include <QApplication>
#include <QCommandLineParser>
#include <QEventLoop>
#include <QIcon>
#include <QQmlApplicationEngine>
#include <QQmlError>
#include <QQuickStyle>
#include <QQuickWindow>
#include <QTextStream>
#include <QTimer>

#include <memory>

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    KLocalizedString::setApplicationDomain("soia-asistente");

    // La barra rápida es otro proceso, con su propio nombre: se abre y se cierra sin contar con la
    // ventana (decisión 76).
    const bool quick = app.arguments().contains(QLatin1String("--barra"));
    KAboutData about(quick ? QStringLiteral("soia-barra") : QStringLiteral("soia-asistente"),
                     quick ? i18n("Barra rápida de S.O.I.A.") : i18n("Asistente SOIA"),
                     QStringLiteral(SOIA_ASISTENTE_VERSION),
                     i18n("Asistente de IA local: responde sin enviar nada fuera del equipo."),
                     KAboutLicense::Apache_V2,
                     i18n("© El equipo de S.O.I.A."));
    // La voz, si se activa (decisión 51), usa modelos de terceros: su licencia pide citarlos.
    about.addCredit(i18n("Kyutai"), i18n("Pocket TTS, la voz básica (licencia CC-BY-4.0)."));
    about.addCredit(i18n("Qwen"), i18n("Qwen3-TTS, la voz de los equipos con tarjeta gráfica (Apache-2.0)."));
    about.addCredit(i18n("Cohere Labs"), i18n("Cohere Transcribe 2, la escucha (Apache-2.0)."));
    about.addCredit(i18n("Nomic AI"), i18n("Nomic Embed Text v2, la búsqueda de documentos (Apache-2.0)."));
    about.setDesktopFileName(quick ? QStringLiteral("org.soia.Barra") : QStringLiteral("org.soia.Asistente"));
    KAboutData::setApplicationData(about);
    QApplication::setWindowIcon(QIcon::fromTheme(QStringLiteral("dialog-messages")));

    QCommandLineParser parser;
    const QCommandLineOption check(QStringLiteral("comprobar"), i18n("Carga la interfaz sin mostrarla y sale."));
    parser.addOption(check);
    const QCommandLineOption welcome(QStringLiteral("bienvenida"), i18n("Enseña la bienvenida del primer inicio."));
    parser.addOption(welcome);
    const QCommandLineOption resume(QStringLiteral("seguir"), i18n("Sigue en la ventana una conversación de la barra rápida."), i18n("nombre"));
    parser.addOption(resume);
    parser.addOption(QCommandLineOption(QStringLiteral("barra"), i18n("Enseña la barra rápida, o la esconde si ya se ve.")));
    const QCommandLineOption center(QStringLiteral("centro"), i18n("Abre el Centro de S.O.I.A.: la IA, la privacidad y las actualizaciones."));
    parser.addOption(center);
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

    if (checkOnly) {
        QAccessible::setActive(true); // sin esto, los controles no dicen nada de sí mismos
    }
    QQmlApplicationEngine engine;
    KLocalization::setupLocalizedContext(&engine);
    // Al comprobar, un error en nuestro QML (no en el de KDE) hace fallar la construcción.
    bool broken = false;
    QObject::connect(&engine, &QQmlEngine::warnings, &app, [&broken](const QList<QQmlError> &warnings) {
        for (const QQmlError &warning : warnings) {
            // Kirigami crea así las páginas y luego las coloca: no es un error.
            const bool notPlacedYet = warning.description().contains(QLatin1String("was not placed in the graphics scene"));
            if (!notPlacedYet && warning.url().path().contains(QLatin1String("/org/soia/asistente/"))) {
                broken = true;
                // Qt lo manda al diario del sistema, que al construir no hay.
                QTextStream(stderr) << warning.toString() << '\n';
            }
        }
    });
    if (quick) {
        // Escondida sigue lista un rato: abrirla otra vez es inmediato. Luego se cierra sola.
        QApplication::setQuitOnLastWindowClosed(false);
        engine.loadFromModule("org.soia.asistente", "Barra");
        if (engine.rootObjects().isEmpty()) {
            return 1;
        }
        QObject *bar = engine.rootObjects().constFirst();
        QMetaObject::invokeMethod(bar, "toggle");
        QObject::connect(service.get(), &KDBusService::activateRequested, bar, [bar] {
            QMetaObject::invokeMethod(bar, "toggle");
        });
        return app.exec();
    }
    engine.loadFromModule("org.soia.asistente", "Main");
    if (engine.rootObjects().isEmpty()) {
        return 1;
    }
    if (checkOnly) {
        // Las páginas se crean al enseñarlas: así también se detecta un error en ellas, y si todo
        // se puede usar con el teclado y con un lector de pantalla.
        auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().constFirst());
        const auto checkAccess = [&broken](const QString &page, QQuickWindow *shown) {
            // Lo que tardan los datos en llegar y la página en colocarse.
            QEventLoop wait;
            QTimer::singleShot(500, &wait, &QEventLoop::quit);
            wait.exec();
            const AccessibilityReport report = checkAccessibility(shown);
            // En todas hay algo que pulsar: si no se encuentra nada, es que no se ha mirado.
            broken = broken || report.controls == 0 || !report.problems.isEmpty();
            QTextStream(stdout) << page << ": " << report.controls << " controles, " << report.problems.size() << " fallos\n";
            for (const QString &problem : report.problems) {
                QTextStream(stderr) << page << ": " << problem << '\n';
            }
        };
        for (int turn = 0;; ++turn) {
            QVariant page;
            QMetaObject::invokeMethod(window, "checkPage", Q_RETURN_ARG(QVariant, page), Q_ARG(QVariant, turn));
            if (page.toString().isEmpty()) {
                break;
            }
            checkAccess(page.toString(), window);
        }
        const qsizetype loaded = engine.rootObjects().size();
        engine.loadFromModule("org.soia.asistente", "Barra");
        if (engine.rootObjects().size() == loaded) {
            broken = true;
        } else {
            auto *bar = qobject_cast<QQuickWindow *>(engine.rootObjects().constLast());
            QMetaObject::invokeMethod(bar, "showBar");
            checkAccess(QStringLiteral("Barra rápida"), bar);
        }
        if (broken) {
            QTextStream(stderr) << "ERROR: la interfaz del asistente tiene errores (arriba).\n";
            return 1;
        }
        QTextStream(stdout) << "OK: la interfaz del asistente carga.\n";
        return 0;
    }
    // Por dónde se abre: igual al arrancar que con la ventana ya abierta.
    const auto openAt = [&engine, &parser, &welcome, &resume, &center](const QStringList &arguments) {
        QObject *window = engine.rootObjects().constFirst();
        if (!parser.parse(arguments)) {
            return;
        }
        if (parser.isSet(welcome)) {
            QMetaObject::invokeMethod(window, "showWelcome");
        } else if (parser.isSet(resume)) {
            QMetaObject::invokeMethod(window, "resume", Q_ARG(QVariant, parser.value(resume)));
        } else if (parser.isSet(center)) {
            QMetaObject::invokeMethod(window, "showCenter");
        }
    };
    openAt(app.arguments());

    QObject::connect(service.get(), &KDBusService::activateRequested, &app, [&engine, openAt](const QStringList &arguments) {
        if (auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().constFirst())) {
            openAt(arguments);
            window->show();
            window->raise();
            window->requestActivate();
        }
    });

    return app.exec();
}
