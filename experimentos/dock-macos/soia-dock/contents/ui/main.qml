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

    // «Pantalla principal» es la de la barra donde está este applet: en Wayland, Qt no sabe
    // qué pantalla ha elegido KDE como principal, y el orden de Qt.application.screens puede
    // ser otro.
    readonly property string panelScreenName: Screen.name
    readonly property var panelScreen: {
        const list = Qt.application.screens;
        for (let i = 0; i < list.length; ++i) {
            if (list[i].name === panelScreenName) {
                return list[i];
            }
        }
        return list.length > 0 ? list[0] : null;
    }

    // Un Dock en la pantalla principal o uno en cada pantalla. En el primer modo el modelo es
    // un número (1) y no un vector nuevo: conectar otra pantalla no cierra y vuelve a crear
    // el Dock. En el segundo, al conectar o quitar una pantalla se crean o se cierran Docks.
    Instantiator {
        model: Plasmoid.configuration.screenMode === 1 ? Qt.application.screens : (root.panelScreen ? 1 : 0)
        delegate: Dock {
            required property var modelData
            targetScreen: Plasmoid.configuration.screenMode === 1 ? modelData : root.panelScreen
            primary: targetScreen !== null && targetScreen.name === root.panelScreenName
            tasksModel: taskList             // otro nombre: dentro del delegado, tasksModel es su propiedad
            cfg: Plasmoid.configuration
            onConfigureRequested: Plasmoid.internalAction("configure").trigger()
        }
    }
}
