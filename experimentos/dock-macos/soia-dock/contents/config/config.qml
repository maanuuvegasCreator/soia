// Páginas de "Configurar el Dock…".
import QtQuick
import org.kde.plasma.configuration

ConfigModel {
    ConfigCategory {
        name: i18n("Apariencia")
        icon: "preferences-desktop-color"
        source: "configAppearance.qml"
    }
    ConfigCategory {
        name: i18n("Comportamiento")
        icon: "preferences-system-windows-behavior"
        source: "configBehavior.qml"
    }
}
