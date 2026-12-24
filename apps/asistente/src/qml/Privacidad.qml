// Privacidad (f9-centro, decisión 71): no promete, comprueba. Pregunta al sistema si la IA está
// aislada de la red y qué programas la están usando ahora mismo, y dice qué hace el equipo solo.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.ScrollablePage {
    id: page

    // El control de la ventana (uno para toda la app).
    required property PrivacyControl privacidad

    readonly property var estado: privacidad.status
    readonly property bool leido: estado.ia !== undefined
    readonly property var piezas: estado.ia || []
    readonly property var conInternet: piezas.filter(p => p.aislada === false)
    readonly property var sinSaber: piezas.filter(p => p.aislada !== false && p.aislada !== true)
    readonly property var red: estado.red || []

    // El título dice lo que se ha comprobado, también cuando no es lo que debería.
    function tituloIa() {
        if (conInternet.length > 0)
            return i18n("Una parte de la IA puede conectarse");
        return sinSaber.length > 0 || piezas.length === 0 ? i18n("La IA y la red") : i18n("La IA no tiene internet");
    }

    function nombrePieza(pieza) {
        switch (pieza) {
        case "modelo":
            return i18n("El modelo de IA");
        case "agente":
            return i18n("El asistente");
        case "voz":
            return i18n("La voz");
        case "escucha":
            return i18n("La escucha del micrófono");
        case "busqueda":
            return i18n("La búsqueda de documentos");
        default:
            return pieza;
        }
    }

    // Lo que hace en la red cada parte del sistema, por su unidad o su programa. Lo que no esté
    // aquí sale con su nombre técnico; la lista completa es docs/conexiones.md.
    readonly property var conocidos: ({
            "chronyd.service": [i18n("Reloj"), i18n("Pone el equipo en hora.")],
            "NetworkManager.service": [i18n("Conexión"), i18n("Mantiene el wifi o el cable.")],
            "systemd-resolved.service": [i18n("Direcciones de internet"), i18n("Busca dónde está cada página que abres.")],
            "avahi-daemon.service": [i18n("Impresoras y equipos cercanos"), i18n("Los busca solo en tu red, no en internet.")],
            "cups.service": [i18n("Impresión"), i18n("Habla con tus impresoras.")],
            "ModemManager.service": [i18n("Datos móviles"), i18n("Maneja el módem, si lo hay.")],
            "geoclue.service": [i18n("Ubicación"), i18n("La ha pedido un programa.")],
            "fwupd.service": [i18n("Firmware"), i18n("Mira si hay mejoras para las piezas del equipo.")],
            "rpm-ostreed-automatic.service": [i18n("Actualizaciones"), i18n("Descarga la versión nueva del sistema.")],
            "rpm-ostreed.service": [i18n("Actualizaciones"), i18n("Descarga la versión nueva del sistema.")],
            "soia-flatpak-actualizar.service": [i18n("Actualizaciones de aplicaciones"), i18n("Descarga las versiones nuevas.")],
            "soia-flatpak-preinstall.service": [i18n("Aplicaciones del sistema"), i18n("Descarga las que vienen con S.O.I.A.")],
            "soia-modelos.service": [i18n("Descarga de la IA"), i18n("Trae el modelo a este equipo. No envía nada tuyo.")],
            "soia-instalador.service": [i18n("Instalador de aplicaciones"), i18n("Descarga lo que has pedido al asistente.")],
            "sshd.service": [i18n("Acceso remoto"), i18n("Deja entrar en este equipo desde otro. Solo está si lo has activado.")],
            "kdeconnectd": [i18n("KDE Connect"), i18n("Conecta con tu móvil por tu red.")]
        })

    function ficha(programa) {
        return conocidos[programa.unidad] || conocidos[programa.nombre] || [programa.nombre, i18n("Es del sistema y está en nuestra lista.")];
    }

    title: i18n("Privacidad")

    actions: [
        Kirigami.Action {
            text: i18n("Comprobar otra vez")
            icon.name: "view-refresh"
            onTriggered: page.privacidad.refresh()
        }
    ]

    Component.onCompleted: privacidad.refresh()

    // «Ahora mismo» tiene que ser verdad mientras se mira.
    Timer {
        interval: 10000
        repeat: true
        running: page.visible && Qt.application.state === Qt.ApplicationActive
        onTriggered: page.privacidad.refresh()
    }

    component Titulo: Kirigami.Heading {
        Layout.fillWidth: true
        Layout.maximumWidth: Kirigami.Units.gridUnit * 40
        Layout.alignment: Qt.AlignHCenter
        level: 3
        wrapMode: Text.Wrap
    }

    // Una línea con su icono: nombre y, si hace falta, una frase.
    component Linea: RowLayout {
        id: linea

        property string icono
        property color tinte: Kirigami.Theme.focusColor
        // Los avisos llevan el icono con sus colores: de uno solo, se quedarían en un triángulo.
        property bool conColores: false
        property string nombre
        property string frase

        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Icon {
            Layout.alignment: Qt.AlignTop
            source: linea.icono
            isMask: !linea.conColores
            color: linea.conColores ? "transparent" : linea.tinte
            implicitWidth: Kirigami.Units.iconSizes.smallMedium
            implicitHeight: Kirigami.Units.iconSizes.smallMedium
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0

            QQC2.Label {
                Layout.fillWidth: true
                text: linea.nombre
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }

            QQC2.Label {
                Layout.fillWidth: true
                visible: text.length > 0
                text: linea.frase
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                opacity: 0.75
                font: Kirigami.Theme.smallFont
            }
        }
    }

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 40
            Layout.alignment: Qt.AlignHCenter
            visible: !page.leido
            wrapMode: Text.Wrap
            text: page.privacidad.unavailable ? i18n("No se ha podido comprobar en este equipo.") : i18n("Comprobando…")
        }

        Titulo {
            visible: page.leido
            text: page.tituloIa()
        }

        Tarjeta {
            visible: page.leido

            QQC2.Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: {
                    if (page.conInternet.length > 0)
                        return i18n("No debería. Apaga la IA en el Centro de S.O.I.A. hasta que se arregle.");
                    if (page.sinSaber.length > 0 || page.piezas.length === 0)
                        return i18n("No se ha podido comprobar todo. Prueba otra vez dentro de un momento.");
                    return i18n("Lo acabamos de comprobar en este equipo. No es una promesa: el sistema no le deja conectarse a ningún sitio, ni a tu red.");
                }
            }

            Repeater {
                model: page.piezas

                delegate: Linea {
                    required property var modelData

                    icono: modelData.aislada === true ? "emblem-ok-symbolic" : modelData.aislada === false ? "dialog-error" : "dialog-question"
                    tinte: Kirigami.Theme.positiveTextColor
                    conColores: modelData.aislada !== true
                    nombre: modelData.aislada === true ? i18n("%1: sin internet", page.nombrePieza(modelData.pieza)) : modelData.aislada === false ? i18n("%1: puede conectarse", page.nombrePieza(modelData.pieza)) : i18n("%1: sin comprobar", page.nombrePieza(modelData.pieza))
                }
            }
        }

        Titulo {
            Layout.topMargin: Kirigami.Units.largeSpacing
            visible: page.leido
            text: i18n("Quién usa la red ahora mismo")
        }

        Tarjeta {
            visible: page.leido

            QQC2.Label {
                Layout.fillWidth: true
                visible: page.red.length === 0
                wrapMode: Text.Wrap
                text: page.estado.red ? i18n("Ningún programa.") : i18n("No se ha podido comprobar.")
            }

            Repeater {
                model: page.red.filter(p => p.clase === "desconocida")

                delegate: Linea {
                    required property var modelData

                    icono: "dialog-warning"
                    conColores: true
                    nombre: modelData.nombre
                    frase: i18n("No viene con S.O.I.A. Si lo has instalado tú, es normal.")
                }
            }

            Repeater {
                model: page.red.filter(p => p.clase === "persona")

                delegate: Linea {
                    required property var modelData

                    icono: "user-identity"
                    nombre: modelData.nombre
                    frase: i18n("Lo has abierto tú.")
                }
            }

            Repeater {
                model: page.red.filter(p => p.clase === "sistema")

                delegate: Linea {
                    required property var modelData

                    icono: "computer-symbolic"
                    nombre: page.ficha(modelData)[0]
                    frase: page.ficha(modelData)[1]
                }
            }

            QQC2.Label {
                Layout.fillWidth: true
                visible: (page.estado.sin_identificar || 0) > 0
                wrapMode: Text.Wrap
                opacity: 0.75
                text: i18np("Hay una conexión más de la que no se sabe el programa.", "Hay %1 conexiones más de las que no se sabe el programa.", page.estado.sin_identificar || 0)
            }
        }

        Titulo {
            Layout.topMargin: Kirigami.Units.largeSpacing
            text: i18n("Lo que el equipo hace solo")
        }

        Tarjeta {
            Linea {
                icono: "system-software-update"
                nombre: i18n("Buscar actualizaciones una vez al día")
                frase: i18n("Del sistema (GitHub) y de las aplicaciones (Flathub).")
            }

            Linea {
                icono: "download-symbolic"
                nombre: i18n("Descargar la IA la primera vez")
                frase: i18n("Desde GitHub. La voz y la búsqueda, solo si las activas.")
            }

            Linea {
                icono: "clock-symbolic"
                nombre: i18n("Poner el reloj en hora")
                frase: i18n("Con los servidores de hora de Fedora.")
            }

            Linea {
                icono: "emblem-ok-symbolic"
                tinte: Kirigami.Theme.positiveTextColor
                nombre: i18n("Nada de estadísticas ni informes de errores")
                frase: i18n("El sistema no los envía, ni a S.O.I.A. ni a nadie.")
            }

            QQC2.Button {
                Layout.alignment: Qt.AlignRight
                text: i18n("Ver la lista completa")
                icon.name: "view-list-details"
                Accessible.description: i18n("Abre el documento con todas las conexiones del sistema y cómo quitarlas.")
                onClicked: page.privacidad.openList()
            }
        }
    }
}
