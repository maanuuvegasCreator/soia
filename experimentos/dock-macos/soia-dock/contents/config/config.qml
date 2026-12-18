// Páginas de "Configurar el Dock…": «Dock» (cómo se ve y dónde está) y «Comportamiento».
import QtQuick
import org.kde.plasma.configuration

ConfigModel {
    ConfigCategory {
        name: i18n("Dock")
        icon: "preferences-desktop-theme-global"
        source: "configGeneral.qml"
    }
    ConfigCategory {
        name: i18n("Comportamiento")
        icon: "preferences-system-windows-behavior"
        source: "configBehavior.qml"
    }
}
