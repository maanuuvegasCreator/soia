// Dock de S.O.I.A. (EXPERIMENTO, no va en la imagen; docs/dock-macos.md).
//
// Es un applet de Plasma sin parte visible: se coloca en la barra superior y crea la
// ventana del Dock (Dock.qml). Así corre dentro de plasmashell, que ya tiene cargadas las
// librerías y el permiso de Wayland para la lista de ventanas: no añade ningún proceso.
// Sus opciones están en contents/config/main.xml y se cambian con "Configurar el Dock…"
// (botón derecho sobre el Dock).
import QtQuick
import QtQml
import QtQuick.Layouts
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.taskmanager as TaskManager

PlasmoidItem {
    id: root

    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: compactRepresentation
    compactRepresentation: Item {
        Layout.minimumWidth: 0
        Layout.preferredWidth: 0
        Layout.maximumWidth: 0
    }

    TaskManager.VirtualDesktopInfo {
        id: virtualDesktopInfo
    }

    TaskManager.ActivityInfo {
        id: activityInfo
    }

    TaskManager.TasksModel {
        id: taskList

        // La app abierta ocupa el sitio de su lanzador (mismos ajustes que la barra de
        // iconos de Plasma).
        groupMode: Plasmoid.configuration.groupWindows ? TaskManager.TasksModel.GroupApplications
                                                       : TaskManager.TasksModel.GroupDisabled
        groupInline: false
        sortMode: TaskManager.TasksModel.SortManual
        separateLaunchers: false
        launchInPlace: true
        hideActivatedLaunchers: true
        filterByVirtualDesktop: Plasmoid.configuration.showOnlyCurrentDesktop
        virtualDesktop: virtualDesktopInfo.currentDesktop
        filterByActivity: Plasmoid.configuration.showOnlyCurrentActivity
        activity: activityInfo.currentActivity

        // Como en Plasma: la lista de lanzadores se asigna al crear el modelo, no por
        // enlace, para que las ventanas ya abiertas se coloquen en el sitio de su lanzador.
        Component.onCompleted: launcherList = Plasmoid.configuration.launchers

        // Fijar, quitar o mover una app desde el Dock se guarda en la configuración.
        onLauncherListChanged: {
            if (launcherList.join("\n") !== Plasmoid.configuration.launchers.join("\n")) {
                Plasmoid.configuration.launchers = launcherList;
            }
        }
    }

    Connections {
        target: Plasmoid.configuration
        function onLaunchersChanged() {
            if (taskList.launcherList.join("\n") !== Plasmoid.configuration.launchers.join("\n")) {
                taskList.launcherList = Plasmoid.configuration.launchers;
            }
        }
    }

    // Un Dock en la pantalla principal o uno en cada pantalla. Si se conecta o se quita una
    // pantalla, Qt.application.screens cambia y se crean o se cierran los Docks.
    Instantiator {
        model: Plasmoid.configuration.screenMode === 1 ? Qt.application.screens
             : (Qt.application.screens.length > 0 ? [Qt.application.screens[0]] : [])  // la primera es la principal
        delegate: Dock {
            required property var modelData
            required property int index
            targetScreen: modelData
            primary: index === 0
            tasksModel: taskList             // otro nombre: dentro del delegado, tasksModel es su propiedad
            cfg: Plasmoid.configuration
            onConfigureRequested: Plasmoid.internalAction("configure").trigger()
        }
    }
}
