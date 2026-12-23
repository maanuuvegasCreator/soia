// Bienvenida del primer inicio (f9-bienvenida): qué es S.O.I.A., lo opcional que se puede activar
// y ejemplos para probar. Sale una vez (soia-bienvenida.service) y se vuelve a ver en el Centro.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.soia.asistente

Kirigami.Page {
    id: page

    required property PreparationControl preparacion
    required property VoiceControl voz
    required property SearchControl busqueda
    // Hay una respuesta en marcha (si se vuelve a ver desde el Centro).
    property bool ocupado: false

    readonly property int pasos: 3
    property int paso: 0
    property string aviso: ""

    signal terminada
    // La persona ha pulsado un ejemplo: se cierra la bienvenida y se pregunta.
    signal pedida(string texto)

    function ir(nuevo) {
        aviso = "";
        paso = nuevo;
        siguiente.forceActiveFocus();
    }

    // «1,7 GB» o «330 MB», como lo diría una persona.
    function tamano(mib) {
        const mb = mib * 1.048576;
        return mb >= 1000 ? i18n("%1 GB", Number(mb / 1000).toLocaleString(Qt.locale(), "f", 1)) : i18n("%1 MB", Math.round(mb));
    }

    title: i18n("Te damos la bienvenida")
    globalToolBarStyle: Kirigami.ApplicationHeaderStyle.None
    padding: Kirigami.Units.gridUnit

    Component.onCompleted: {
        voz.refresh();
        busqueda.refresh();
        Qt.callLater(() => siguiente.forceActiveFocus());
    }

    Connections {
        target: page.voz

        function onNotice(message) {
            page.aviso = message;
        }
    }

    Connections {
        target: page.busqueda

        function onNotice(message) {
            page.aviso = message;
        }
    }

    // Una idea con su icono: título y una frase.
    component Idea: RowLayout {
        id: idea

        property string icono
        property string titulo
        property string texto

        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing * 2

        Kirigami.Icon {
            Layout.alignment: Qt.AlignTop
            source: idea.icono
            isMask: true
            color: Kirigami.Theme.focusColor
            implicitWidth: Kirigami.Units.iconSizes.medium
            implicitHeight: Kirigami.Units.iconSizes.medium
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0

            QQC2.Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.bold: true
                text: idea.titulo
            }

            QQC2.Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                opacity: 0.8
                text: idea.texto
            }
        }
    }

    // Algo que se puede activar ahora o más tarde en el Centro.
    component Opcion: QQC2.Frame {
        id: opcion

        property alias icono: idea.icono
        property alias titulo: idea.titulo
        property alias texto: idea.texto
        property bool activada: false
        // Activada y ya descargada.
        property bool lista: false
        property bool ocupada: false
        // No cabe en este equipo: se dice en vez de enseñar un botón que no funciona.
        property bool posible: true

        signal activar

        Layout.fillWidth: true
        padding: Kirigami.Units.largeSpacing * 1.5

        background: Rectangle {
            radius: Kirigami.Units.cornerRadius * 2
            color: Kirigami.Theme.alternateBackgroundColor
            border.color: Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.textColor, 0.12)
        }

        contentItem: ColumnLayout {
            spacing: Kirigami.Units.largeSpacing

            Idea {
                id: idea
            }

            QQC2.Button {
                Layout.alignment: Qt.AlignRight
                visible: !opcion.activada && opcion.posible
                enabled: !opcion.ocupada
                text: i18n("Activar")
                Accessible.name: i18n("Activar: %1", opcion.titulo)
                onClicked: opcion.activar()
            }

            QQC2.Label {
                Layout.fillWidth: true
                visible: opcion.activada || !opcion.posible
                horizontalAlignment: Text.AlignRight
                wrapMode: Text.Wrap
                text: !opcion.posible ? i18n("No cabe en este equipo") : opcion.lista ? i18n("Activada") : i18n("Activada. Se descarga sola mientras usas el equipo.")
                color: opcion.activada ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.disabledTextColor
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Kirigami.Units.largeSpacing

        // En una ventana baja, el paso se desplaza y los botones se quedan siempre a la vista.
        QQC2.ScrollView {
            id: desplazable

            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: availableWidth

            ColumnLayout {
                id: contenido

                readonly property real ancho: Math.min(desplazable.availableWidth, Kirigami.Units.gridUnit * 28)

                x: (desplazable.availableWidth - width) / 2
                y: Math.max(0, (desplazable.availableHeight - implicitHeight) / 2)
                width: ancho
                spacing: Kirigami.Units.gridUnit

                Kirigami.Heading {
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    level: 1
                    text: [i18n("Te damos la bienvenida a S.O.I.A."), i18n("Dos extras, si los quieres"), i18n("Pruébalo")][page.paso]
                }

                QQC2.Label {
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    text: [i18n("Tu ordenador trae un asistente. Pídele las cosas con tus palabras y las hace por ti."), i18n("Puedes activarlos ahora o más tarde, en el Centro de S.O.I.A. Te pedirá tu contraseña."), i18n("El asistente se abre desde el menú de inicio o con la tecla Windows y la letra I.")][page.paso]
                }

                // Paso 1: qué es.
                Idea {
                    visible: page.paso === 0
                    icono: "security-high-symbolic"
                    titulo: i18n("Nada sale de tu equipo")
                    texto: i18n("El asistente funciona aquí, sin internet. Lo que le escribes no lo ve nadie más.")
                }

                Idea {
                    visible: page.paso === 0
                    icono: "edit-undo-symbolic"
                    titulo: i18n("Pregunta antes de cambiar algo")
                    texto: i18n("Te enseña qué va a hacer y tú decides. Después se puede deshacer.")
                }

                Idea {
                    visible: page.paso === 0
                    icono: "update-none-symbolic"
                    titulo: i18n("Se actualiza solo")
                    texto: i18n("Y si una versión nueva te da problemas, puedes volver a la anterior.")
                }

                // Paso 2: lo opcional.
                Opcion {
                    visible: page.paso === 1
                    icono: "audio-input-microphone-symbolic"
                    titulo: i18n("Hablar con el asistente")
                    texto: {
                        const total = ((page.voz.status.voz || {}).tamano_mib || 0) + ((page.voz.status.escucha || {}).tamano_mib || 0);
                        return total > 0 ? i18n("Le hablas y te lee las respuestas. El micrófono solo escucha cuando pulsas su botón. Descarga %1.", page.tamano(total)) : i18n("Le hablas y te lee las respuestas. El micrófono solo escucha cuando pulsas su botón.");
                    }
                    activada: page.voz.status.activada === true
                    lista: page.voz.speechReady && page.voz.listenReady
                    ocupada: page.voz.changing || page.voz.status.activada === undefined || page.voz.status.ia_apagada === true
                    posible: page.voz.status.activada === undefined || !!(page.voz.status.voz || {}).nivel || !!(page.voz.status.escucha || {}).nivel
                    onActivar: page.voz.activate()
                }

                Opcion {
                    visible: page.paso === 1
                    icono: "search-symbolic"
                    titulo: i18n("Buscar en tus documentos")
                    texto: {
                        const total = (page.busqueda.status.busqueda || {}).tamano_mib || 0;
                        const que = i18n("Pregúntale cuándo acaba la garantía de la lavadora y lo busca en tus papeles. Tú eliges en qué carpetas, en el Centro de S.O.I.A.");
                        return total > 0 ? que + " " + i18n("Descarga %1.", page.tamano(total)) : que;
                    }
                    activada: page.busqueda.status.activada === true
                    lista: (page.busqueda.status.busqueda || {}).instalada === true
                    ocupada: page.busqueda.changing || page.busqueda.status.activada === undefined || page.busqueda.status.ia_apagada === true
                    posible: page.busqueda.status.activada === undefined || !!(page.busqueda.status.busqueda || {}).nivel
                    onActivar: page.busqueda.activate()
                }

                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    visible: page.paso === 1 && text.length > 0
                    text: page.aviso
                }

                // Paso 3: a probar.
                Ejemplos {
                    visible: page.paso === 2
                    Layout.fillWidth: true
                    breve: true
                    ocupado: page.ocupado || page.preparacion.pending
                    onElegido: texto => page.pedida(texto)
                }

                Preparacion {
                    Layout.fillWidth: true
                    // En lo opcional estorba: ya se ha visto en el paso anterior.
                    visible: page.preparacion.pending && page.paso !== 1
                    preparacion: page.preparacion
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            QQC2.Button {
                visible: page.paso > 0
                text: i18n("Atrás")
                onClicked: page.ir(page.paso - 1)
            }

            QQC2.Button {
                visible: page.paso === 0
                flat: true
                text: i18n("Saltar")
                onClicked: page.terminada()
            }

            Item {
                Layout.fillWidth: true
            }

            QQC2.PageIndicator {
                count: page.pasos
                currentIndex: page.paso
                Accessible.name: i18n("Paso %1 de %2", page.paso + 1, page.pasos)
            }

            Item {
                Layout.fillWidth: true
            }

            QQC2.Button {
                id: siguiente

                highlighted: true
                text: page.paso < page.pasos - 1 ? i18n("Siguiente") : i18n("Empezar")
                Keys.onReturnPressed: clicked()
                Keys.onEnterPressed: clicked()
                onClicked: {
                    if (page.paso < page.pasos - 1)
                        page.ir(page.paso + 1);
                    else
                        page.terminada();
                }
            }
        }
    }
}
