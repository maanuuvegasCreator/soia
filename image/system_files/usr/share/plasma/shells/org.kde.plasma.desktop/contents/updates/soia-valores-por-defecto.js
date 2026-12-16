// S.O.I.A.: valores por defecto del escritorio para quien viene de Windows.
//
// Plasma ejecuta los scripts de este directorio UNA sola vez por usuario (quedan anotados
// en ~/.config/plasmashellrc, [Updates] performed), justo después de crear el escritorio
// por defecto. También se ejecutaría una vez en usuarios ya existentes tras actualizar,
// por eso solo cambia lo que siga en su valor por defecto.
// Fedora usa el mismo mecanismo (00-start-here-2.js).

var FONDO_SOIA = "file:///usr/share/wallpapers/SOIA/";

// Fondo de pantalla: solo si el escritorio usa el plugin de imagen y no hay imagen elegida.
desktops().forEach(function (d) {
    if (d.wallpaperPlugin !== "org.kde.image") {
        return;
    }
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    if (!d.readConfig("Image", "")) {
        d.writeConfig("Image", FONDO_SOIA);
    }
});

// Panel fijo pegado al borde (no flotante), como la barra de tareas de Windows.
// La posición (abajo) y el menú de inicio a la izquierda ya son el valor por defecto.
panels().forEach(function (p) {
    p.floating = false;
});
