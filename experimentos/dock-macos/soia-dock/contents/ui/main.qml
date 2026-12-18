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

    // Número de pantalla de Plasma (para preguntarle su fondo de escritorio): el de la barra
    // del applet para su pantalla; las demás, en el orden de Qt, con los números que quedan.
    // Con más de dos pantallas Plasma podría numerarlas en otro orden: en ese caso el cristal
    // de alguna mostraría el fondo de otra (solo con fondos distintos por pantalla).
    readonly property int panelPlasmaScreen: {
        const n = Plasmoid.containment ? Number(Plasmoid.containment.screen) : 0;
        return isNaN(n) || n < 0 ? 0 : n;
    }
    // Espacio libre de la pantalla de la barra (sin las barras de Plasma), relativo a la
    // pantalla. El compositor centra el Dock en ese espacio, no en la pantalla entera: con
    // una barra arriba, un Dock lateral queda la mitad de su alto más abajo. De las demás
    // pantallas Plasma no lo dice: se usa la pantalla entera.
    readonly property rect panelFreeArea: {
        const c = Plasmoid.containment;
        const a = c ? c.availableScreenRect : undefined;
        const g = c ? c.screenGeometry : undefined;
        if (!a || !g || !(a.width > 0) || !(a.height > 0)) {
            return Qt.rect(0, 0, 0, 0);
        }
        // Viene en coordenadas globales; si ya cabe en la pantalla desde su origen, se toma
        // como relativa.
        const global = a.x >= g.x && a.y >= g.y && a.x + a.width <= g.x + g.width && a.y + a.height <= g.y + g.height;
        return global ? Qt.rect(a.x - g.x, a.y - g.y, a.width, a.height) : a;
    }
    function freeAreaOf(qtScreen) {
        if (!qtScreen) {
            return Qt.rect(0, 0, 0, 0);
        }
        if (qtScreen.name === panelScreenName && panelFreeArea.width > 0) {
            return panelFreeArea;
        }
        return Qt.rect(0, 0, qtScreen.width, qtScreen.height);
    }

    function plasmaScreenOf(qtScreen) {
        if (!qtScreen || qtScreen.name === panelScreenName) {
            return panelPlasmaScreen;
        }
        const list = Qt.application.screens;
        let n = 0;
        for (let i = 0; i < list.length; ++i) {
            if (list[i].name === panelScreenName) {
                continue;
            }
            if (n === panelPlasmaScreen) {
                n += 1;
            }
            if (list[i].name === qtScreen.name) {
                return n;
            }
            n += 1;
        }
        return 0;
    }

    // Un Dock en la pantalla principal o uno en cada pantalla. En el primer modo el modelo es
    // un número (1) y no un vector nuevo: conectar otra pantalla no cierra y vuelve a crear
    // el Dock. En el segundo, al conectar o quitar una pantalla se crean o se cierran Docks.
    Instantiator {
        model: Plasmoid.configuration.screenMode === 1 ? Qt.application.screens : (root.panelScreen ? 1 : 0)
        delegate: Dock {
            required property var modelData
            // Al cambiar de modo, los Docks viejos aún pueden reevaluar esto antes de cerrarse
            // (modelData pasa a ser un número): siguen en su pantalla hasta entonces.
            targetScreen: Plasmoid.configuration.screenMode === 1 && typeof modelData === "object" && modelData ? modelData : root.panelScreen
            primary: targetScreen !== null && targetScreen.name === root.panelScreenName
            plasmaScreen: root.plasmaScreenOf(targetScreen)
            freeArea: root.freeAreaOf(targetScreen)
            tasksModel: taskList             // otro nombre: dentro del delegado, tasksModel es su propiedad
            cfg: Plasmoid.configuration
            onConfigureRequested: Plasmoid.internalAction("configure").trigger()
        }
    }
}
