// Los ajustes del Asistente en un solo sitio (f9-asistente): lo que se activa o se mira de vez en
// cuando. Cada uno abre su página; aquí no se cambia nada.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ScrollablePage {
    id: page

    // Lo que se puede abrir: [{titulo, explicacion, icono, pagina}], de la ventana. En lugar
    // de la página puede llevar una acción.
    required property var apartados

    signal abrir(Component pagina)

    title: i18n("Ajustes")

    ListView {
        model: page.apartados
        // Con el teclado: flechas para moverse e Intro o Espacio para entrar.
        keyNavigationEnabled: true
        focus: true

        delegate: QQC2.ItemDelegate {
            id: apartado

            required property var modelData

            width: ListView.view.width
            Accessible.name: modelData.titulo
            Accessible.description: modelData.explicacion
            onClicked: modelData.accion ? modelData.accion() : page.abrir(modelData.pagina)
            Keys.onReturnPressed: clicked()
            Keys.onEnterPressed: clicked()

            contentItem: RowLayout {
                spacing: Kirigami.Units.largeSpacing

                Kirigami.Icon {
                    source: apartado.modelData.icono
                    implicitWidth: Kirigami.Units.iconSizes.medium
                    implicitHeight: Kirigami.Units.iconSizes.medium
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: Kirigami.Units.smallSpacing
                    Layout.bottomMargin: Kirigami.Units.smallSpacing
                    spacing: 0

                    QQC2.Label {
                        Layout.fillWidth: true
                        text: apartado.modelData.titulo
                        elide: Text.ElideRight
                    }

                    QQC2.Label {
                        Layout.fillWidth: true
                        text: apartado.modelData.explicacion
                        wrapMode: Text.Wrap
                        opacity: 0.75
                    }
                }

                Kirigami.Icon {
                    source: "go-next-symbolic"
                    implicitWidth: Kirigami.Units.iconSizes.small
                    implicitHeight: Kirigami.Units.iconSizes.small
                    opacity: 0.6
                }
            }
        }
    }
}
