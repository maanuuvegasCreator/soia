# Experimento: barra estilo macOS

**No va en la imagen.** Es una prueba para ver si nos gusta antes de decidir nada
(investigación y propuesta: [docs/dock-macos.md](../../docs/dock-macos.md); la barra actual
es la decisión 19 de [arquitectura.md](../../docs/arquitectura.md)).

`soia-probar-dock` cambia la configuración **de tu usuario** y guarda antes una copia, así que
todo se deshace con `soia-probar-dock restaurar`.

| Modo | Qué pone | Aumento al pasar el ratón | Rebote al abrir | Minimizar tipo genio |
|---|---|---|---|---|
| `panel` | Barra de menú arriba + Dock nativo de Plasma abajo (centrado, flotante, se aparta de las ventanas) | No | No | Sí (Lámpara mágica) |
| `crystal` | Barra de menú arriba + [Crystal Dock](https://github.com/dangvd/crystal-dock) abajo (paquete oficial de Fedora, GPL-3.0) | Sí (×2) | Sí | Sí |

La barra de menú lleva el lanzador, el **menú global** (los menús de las aplicaciones KDE pasan
a la barra de arriba, como en macOS), la bandeja del sistema y el reloj.

## Cómo probarlo en la VM

1. Instala S.O.I.A. en la VM e inicia sesión.
2. Abre **Konsole** y descarga el script:
   ```bash
   curl -LO https://raw.githubusercontent.com/maanuuvegasCreator/soia/jorge/experimentos/dock-macos/soia-probar-dock
   chmod +x soia-probar-dock
   ```
3. Prueba un modo:
   ```bash
   ./soia-probar-dock panel     # o: ./soia-probar-dock crystal
   ```
   El modo `crystal` instala `crystal-dock` con `rpm-ostree` (pide tu contraseña). Si dice que
   reinicies, reinicia y vuelve a ejecutarlo.
4. Para volver a la barra original:
   ```bash
   ./soia-probar-dock restaurar
   ```
   El paquete `crystal-dock` queda instalado hasta que lo quites:
   `sudo rpm-ostree uninstall crystal-dock && systemctl reboot`.

## Qué mirar (y anotar)

- **Fluidez:** mueve el ratón despacio y rápido por el Dock. ¿Tiembla en los bordes? ¿Los iconos
  saltan? ¿Va a tirones? (En VirtualBox sin aceleración 3D puede ir peor que en un equipo real.)
- **Rebote** al abrir Firefox o LibreOffice desde el Dock.
- **Minimizar** una ventana: ¿el "genio" va hacia su icono del Dock?
- **Ventanas maximizadas:** ¿se meten debajo del Dock o de la barra de arriba?
- **Menú global:** abre Dolphin; su menú debe aparecer en la barra de arriba.
- **Suspender y reanudar** (si la VM lo permite): ¿el Dock sigue ahí?
- **Privacidad:** `sudo soia-privacy-check`. Crystal Dock no debe tener conexiones de red
  (su comprobador de versiones queda desactivado: `showVersionChecker=false`).

## Lo que este experimento no cubre

- **Krema** (más parecido a macOS, pero usa APIs privadas de Qt y se rompe al actualizar Qt):
  no se incluye.
- El **dock propio** (`soia-dock`) con la curva de la patente de Apple, que sería la única forma
  de garantizar las mismas animaciones: ver la etapa 3 de [docs/dock-macos.md](../../docs/dock-macos.md).
