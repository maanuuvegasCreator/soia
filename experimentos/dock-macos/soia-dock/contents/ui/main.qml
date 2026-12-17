// Dock de S.O.I.A. (EXPERIMENTO, no va en la imagen; docs/dock-macos.md).
//
// Es un applet de Plasma sin parte visible: se coloca en la barra superior y crea la
// ventana del Dock (Dock.qml). Así corre dentro de plasmashell, que ya tiene cargadas las
// librerías y el permiso de Wayland para la lista de ventanas: no añade ningún proceso.
import QtQuick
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
        id: tasksModel

        // Un icono por aplicación: la app abierta ocupa el sitio de su lanzador
        // (mismos ajustes que la barra de iconos de Plasma).
        groupMode: TaskManager.TasksModel.GroupApplications
        groupInline: false
        sortMode: TaskManager.TasksModel.SortManual
        separateLaunchers: false
        launchInPlace: true
        hideActivatedLaunchers: true
        filterByVirtualDesktop: true
        virtualDesktop: virtualDesktopInfo.currentDesktop
        filterByActivity: true
        activity: activityInfo.currentActivity

        // Como en Plasma: la lista de lanzadores se asigna al crear el modelo, no por
        // enlace, para que las ventanas ya abiertas se coloquen en el sitio de su lanzador.
        Component.onCompleted: launcherList = Plasmoid.configuration.launchers
    }

    Connections {
        target: Plasmoid.configuration
        function onLaunchersChanged() {
            tasksModel.launcherList = Plasmoid.configuration.launchers;
        }
    }

    Dock {
        tasksModel: tasksModel
        iconSize: Plasmoid.configuration.iconSize
        maxZoom: Plasmoid.configuration.maxZoom
    }
}
