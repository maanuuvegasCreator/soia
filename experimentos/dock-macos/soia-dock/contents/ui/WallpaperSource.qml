// Qué fondo de escritorio hay en una pantalla, para que el cristal líquido muestre lo que
// tiene detrás (LiquidGlass.qml).
//
// Se lo pregunta a Plasma por D-Bus (org.kde.PlasmaShell.wallpaper, dentro del mismo
// plasmashell, sin red) y escucha la señal wallpaperChanged: no sondea. Entiende el fondo
// de imagen (un archivo o un paquete de fondos, eligiendo la imagen que mejor encaja con la
// pantalla y la variante oscura si el tema es oscuro) y el de color liso. Con cualquier otro
// (pase de diapositivas, imagen del día…) no da nada y el cristal se queda esmerilado.
import QtQuick
import Qt.labs.folderlistmodel
import org.kde.plasma.workspace.dbus as DBus

QtObject {
    id: wp

    required property int plasmaScreen      // número de pantalla de Plasma
    required property size screenSize       // px lógicos
    property bool darkTheme: false

    // Resultado
    property url imageUrl: ""
    property int fillMode: Image.PreserveAspectCrop
    property color fillColor: "black"
    property bool solidColor: false
    readonly property bool ready: solidColor || imageUrl.toString() !== ""

    // Paquete de fondos (carpeta con contents/images y, a veces, contents/images_dark).
    property string packagePath: ""

    function refresh() {
        DBus.SessionBus.asyncCall({
            "service": "org.kde.plasmashell",
            "path": "/PlasmaShell",
            "iface": "org.kde.PlasmaShell",
            "member": "wallpaper",
            "signature": "(u)",
            "arguments": [new DBus.uint32(Math.max(0, wp.plasmaScreen))]
        }, reply => wp.apply(reply.value), () => wp.clear());
    }

    function clear() {
        imageUrl = "";
        solidColor = false;
        packagePath = "";
    }

    // Los valores con tipo de D-Bus llegan envueltos ({value: …}) y las estructuras como
    // vectores: se desenvuelven.
    function unwrap(v) {
        for (let i = 0; i < 4; ++i) {
            if (Array.isArray(v) && v.length === 1) {
                v = v[0];
            } else if (v !== null && typeof v === "object" && !Array.isArray(v) && "value" in v) {
                v = v.value;
            } else {
                break;
            }
        }
        return v;
    }

    // El color llega como entero ARGB.
    function argb(value, fallback) {
        let v = unwrap(value);
        if (typeof v !== "number") {
            return fallback;
        }
        v = v >>> 0;
        return Qt.rgba(((v >>> 16) & 255) / 255, ((v >>> 8) & 255) / 255, (v & 255) / 255, 1);
    }

    function apply(config) {
        if (!config) {
            clear();
            return;
        }
        const plugin = String(unwrap(config["wallpaperPlugin"]));
        fillColor = argb(config["Color"], "black");
        if (plugin === "org.kde.color") {
            imageUrl = "";
            packagePath = "";
            solidColor = true;
            return;
        }
        solidColor = false;
        if (plugin !== "org.kde.image") {
            clear();
            return;
        }
        const mode = Number(unwrap(config["FillMode"]));
        fillMode = isNaN(mode) ? Image.PreserveAspectCrop : mode;
        let path = String(unwrap(config["Image"]) || "");
        if (path === "") {
            clear();                        // fondo por defecto de Plasma: no se sabe cuál es
            return;
        }
        if (!path.startsWith("file:") && path.startsWith("/")) {
            path = "file://" + path;
        }
        if (/\.(png|jpe?g|webp|avif|jxl|bmp|svgz?)$/i.test(path)) {
            packagePath = "";
            imageUrl = path;                // una imagen suelta
        } else {
            imageUrl = "";
            packagePath = path.endsWith("/") ? path : path + "/";
        }
    }

    // Del paquete se elige la imagen más pequeña que cubre la pantalla (o la mayor, si
    // ninguna la cubre), por el nombre «ANCHOxALTO.ext», como hace Plasma.
    function pickFrom(model) {
        let best = "";
        let bestArea = 0;
        let biggest = "";
        let biggestArea = 0;
        for (let i = 0; i < model.count; ++i) {
            const name = String(model.get(i, "fileName"));
            const m = /^(\d+)x(\d+)\./.exec(name);
            if (!m) {
                continue;
            }
            const w = Number(m[1]);
            const h = Number(m[2]);
            const area = w * h;
            if (w >= screenSize.width && h >= screenSize.height && (best === "" || area < bestArea)) {
                best = String(model.get(i, "fileUrl"));
                bestArea = area;
            }
            if (area > biggestArea) {
                biggest = String(model.get(i, "fileUrl"));
                biggestArea = area;
            }
        }
        return best !== "" ? best : biggest;
    }

    function choosePackageImage() {
        if (packagePath === "") {
            return;
        }
        const dark = darkTheme && darkImages.count > 0 ? pickFrom(darkImages) : "";
        const chosen = dark !== "" ? dark : pickFrom(lightImages);
        imageUrl = chosen;
    }

    onPackagePathChanged: choosePackageImage()
    onDarkThemeChanged: choosePackageImage()
    onScreenSizeChanged: choosePackageImage()
    onPlasmaScreenChanged: refresh()
    Component.onCompleted: refresh()

    property FolderListModel lightImages: FolderListModel {
        folder: wp.packagePath !== "" ? wp.packagePath + "contents/images/" : ""
        showDirs: false
        nameFilters: ["*.png", "*.jpg", "*.jpeg", "*.webp", "*.avif", "*.jxl"]
        onStatusChanged: if (status === FolderListModel.Ready) wp.choosePackageImage()
        onCountChanged: wp.choosePackageImage()
    }

    property FolderListModel darkImages: FolderListModel {
        folder: wp.packagePath !== "" ? wp.packagePath + "contents/images_dark/" : ""
        showDirs: false
        nameFilters: ["*.png", "*.jpg", "*.jpeg", "*.webp", "*.avif", "*.jxl"]
        onStatusChanged: if (status === FolderListModel.Ready) wp.choosePackageImage()
        onCountChanged: wp.choosePackageImage()
    }

    // Cuando se cambia el fondo de esta pantalla, se vuelve a preguntar.
    property DBus.SignalWatcher watcher: DBus.SignalWatcher {
        service: "org.kde.plasmashell"
        path: "/PlasmaShell"
        iface: "org.kde.PlasmaShell"
        function dbuswallpaperChanged(screen) {
            if (Number(screen) === wp.plasmaScreen) {
                wp.refresh();
            }
        }
    }
}
