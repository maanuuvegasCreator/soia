// Grupo plegable de los ajustes: un título con una línea que dice qué hay dentro y, al
// desplegarlo, sus opciones. Lo de uso diario queda a la vista; lo fino, plegado.
import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

ColumnLayout {
    id: section

    property string title
    property string summary
    property string iconName
    property bool expanded: false
    default property alias content: body.data

    spacing: Kirigami.Units.smallSpacing
    Layout.fillWidth: true

    Kirigami.Separator {
        Layout.fillWidth: true
    }

    QQC2.ItemDelegate {
        id: header
        Layout.fillWidth: true
        onClicked: section.expanded = !section.expanded
        Accessible.name: section.title
        Accessible.description: section.summary
        Accessible.role: Accessible.Button

        contentItem: RowLayout {
            spacing: Kirigami.Units.largeSpacing

            Kirigami.Icon {
                source: section.iconName
                visible: section.iconName !== ""
                Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                Layout.preferredHeight: Kirigami.Units.iconSizes.medium
            }

            ColumnLayout {
                spacing: 0
                Layout.fillWidth: true
                Kirigami.Heading {
                    level: 4
                    text: section.title
                    Layout.fillWidth: true
                }
                QQC2.Label {
                    text: section.summary
                    font: Kirigami.Theme.smallFont
                    opacity: 0.7
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
            }

            Kirigami.Icon {
                source: section.expanded ? "arrow-up" : "arrow-down"
                Layout.preferredWidth: Kirigami.Units.iconSizes.small
                Layout.preferredHeight: Kirigami.Units.iconSizes.small
            }
        }
    }

    ColumnLayout {
        id: body
        visible: section.expanded
        Layout.fillWidth: true
        Layout.leftMargin: Kirigami.Units.gridUnit
        Layout.bottomMargin: Kirigami.Units.largeSpacing
    }
}
