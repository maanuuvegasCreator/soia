# Tu sistema día a día

[← Guía de S.O.I.A.](README.md)

## El escritorio

KDE Plasma con una disposición conocida: la **barra abajo**, el **menú de inicio a la
izquierda** y el reloj, la red, el sonido y la batería a la derecha. En el Explorador de
archivos (Dolphin), **un clic selecciona y doble clic abre**, como en Windows.

Para cambiar el aspecto, el fondo o el teclado: menú de inicio → **Preferencias del
sistema**. Lo que elijas ahí siempre manda sobre los valores de S.O.I.A.

## Aplicaciones

Vienen instaladas **Firefox** (sin telemetría ni contenido patrocinado), **LibreOffice** y **VLC**, además del Explorador de archivos, la terminal
(Konsole), editores de texto, capturas de pantalla y el Monitor del sistema.

Para instalar más tienes dos caminos:

- **Pedírselo al asistente:** «Instala GIMP». Te enseña qué va a instalar y cuánto ocupa,
  y lo hace solo si pulsas **Hacerlo**. Se puede deshacer.
- **Discover**, la tienda de aplicaciones (menú de inicio → Discover).

Las aplicaciones vienen de **Flathub** y funcionan aisladas del resto del sistema.

## Actualizaciones

No tienes que hacer nada:

- Una hora después de encender y cada día a las **4:00**, el sistema prepara la versión nueva en segundo plano (solo en
  redes que no sean de uso medido, como los datos del móvil). Después actualiza también las
  aplicaciones.
- La versión nueva se aplica **la próxima vez que reinicies**. Nunca reinicia por su cuenta.
- Cada versión está **firmada**: el sistema rechaza cualquier actualización que no venga
  de S.O.I.A.

### Volver a la versión anterior

Si después de una actualización algo va mal, puedes volver a la versión de antes. Abre la
terminal (Konsole) y escribe:

```bash
sudo bootc rollback
```

Te pedirá tu contraseña. Después, reinicia: arrancará la versión anterior, con tus archivos
intactos.

## Rendimiento

S.O.I.A. se ajusta solo a tu equipo:

- Usa **memoria comprimida**, para que quepan más programas abiertos antes de ir lento.
- En equipos modestos (menos de 6 GB de memoria, o 2 núcleos o menos) acorta las animaciones y
  quita los efectos de transparencia.
- Para jugar o ahorrar batería, díselo al asistente: «voy a jugar», «necesito que dure la
  batería».

Detalle técnico: [hardware.md](../hardware.md).

## Tu privacidad

- **Sin telemetría:** S.O.I.A. no envía estadísticas de uso, informes de errores ni nada
  parecido. Firefox viene configurado igual.
- **El asistente no tiene internet.** Lo impide el propio sistema, no una promesa.
- **Lo que sí se conecta**, y para qué: las actualizaciones del sistema y de las
  aplicaciones, Flathub (aplicaciones), la información de firmware de tu hardware, la hora
  y la descarga del modelo del asistente. La lista completa, con cómo desactivar cada cosa,
  está en [conexiones.md](../conexiones.md).
- **Compruébalo tú:** en la terminal, `sudo soia-privacy-check` compara lo que tu equipo
  tiene configurado para conectarse con esa lista. Si algo no está en la lista, sale
  marcado en rojo.
