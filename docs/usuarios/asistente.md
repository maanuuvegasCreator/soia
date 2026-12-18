# El asistente

[← Guía de S.O.I.A.](README.md)

El asistente es una inteligencia artificial que **funciona dentro de tu ordenador**. No
necesita internet para responder y nada de lo que le escribes sale de tu equipo: el
sistema le impide usar la red.

## Abrirlo

- Tecla **Windows + I** (en Linux se llama tecla *Meta*), o
- Menú de inicio → **Asistente SOIA**.

Escribe tu pregunta abajo y pulsa **Enviar** (o Intro). Mientras piensa verás «Pensando…»;
si tarda demasiado, puedes pulsar **Cancelar**.

<p align="center"><img src="../pruebas/capturas/2026-12-17-asistente-sin-red.png" alt="El asistente responde por qué va lento el equipo, tras consultar la herramienta system_load" width="560"></p>

> **La primera respuesta tarda más.** Para no gastar memoria, el modelo solo se carga cuando
> lo usas y se descarga solo tras 10 minutos sin preguntas. Después de cargarse responde
> más rápido. En ordenadores sin tarjeta gráfica dedicada puede tardar de unos segundos a
> un minuto y medio por respuesta.

## Qué le puedes pedir

| Para… | Prueba a escribir | ¿Cambia algo? |
|---|---|---|
| Saber por qué va lento | «¿Por qué va lento el ordenador?» | No, solo mira |
| Ver el espacio libre | «¿Cuánto espacio me queda?», «¿Qué ocupa más en Descargas?» | No, solo mira |
| Conocer tu equipo | «¿Qué procesador y gráfica tengo?», «¿Cuánta memoria tengo?» | No, solo mira |
| Modo oscuro o claro | «Pon el modo oscuro» | Sí, si lo apruebas |
| Ahorrar batería o ir más rápido | «Quiero ahorrar batería», «Pon el modo rendimiento» | Sí, si lo apruebas |
| Jugar sin interrupciones | «Voy a jugar», «Necesito que dure la batería» | Sí, si lo apruebas |
| Instalar un programa | «Instala GIMP», «Instálame Telegram» | Sí, si lo apruebas |
| Que recuerde algo | «Recuerda que prefiero respuestas cortas» | Sí, si lo apruebas |

Para responder sobre tu equipo, el asistente **consulta antes** (debajo de la respuesta
verás «Ha consultado: …»). No puede hacer nada fuera de esta lista: no ejecuta órdenes
sueltas ni toca archivos a su antojo.

## Aprobar o rechazar un cambio

Cuando lo que pides cambia algo, el asistente **no lo hace**: te lo propone en un recuadro
naranja con qué va a hacer y **cómo se deshace**.

<p align="center"><img src="../pruebas/capturas/2026-12-17-instalar-propuesta.png" alt="Propuesta de instalar mpv, con los botones Hacerlo y No" width="560"></p>

- **Hacerlo**: lo aplica. Instalar un programa usa internet; lo demás, no.
- **No**: no cambia nada.

## Deshacer

Cada cambio hecho tiene su botón **Deshacer**, justo debajo en la conversación.

<p align="center"><img src="../pruebas/capturas/2026-12-17-instalar-hecho.png" alt="Cambio hecho, con el botón Deshacer" width="560"></p>

Deshacer devuelve las cosas a como estaban antes de ese cambio. Si deshaces la instalación
de un programa, se desinstala, pero **tus archivos y su configuración se conservan**.

## Historial

El botón **Historial** (arriba) muestra todo lo que el asistente ha cambiado, con la fecha
y si está hecho, deshecho o falló. Desde ahí también puedes **Deshacer** un cambio antiguo
o **Borrar historial**. El historial solo está en tu ordenador.

<p align="center"><img src="../pruebas/capturas/2026-12-17-asistente-historial.png" alt="Historial de acciones con botones Deshacer" width="560"></p>

## Lo que recuerda de ti

Si le pides que recuerde algo («prefiero respuestas cortas», «hablo con usted»), te pedirá
permiso y lo tendrá en cuenta en las siguientes preguntas. En **Lo que recuerdo** ves todo
lo que sabe de ti y puedes **olvidarlo**. Nunca sale de tu equipo.

**Nueva conversación** empieza de cero (lo que recuerda se mantiene).

## Apagar y encender la IA

Si no quieres usar el asistente, puedes apagarlo por completo: no arranca, no ocupa memoria
y no descarga modelos. El resto del sistema funciona igual.

- **Con el ratón:** en el menú de inicio, **clic derecho** en «Asistente SOIA» →
  **Apagar la IA** (o **Encender la IA**). Te pedirá tu contraseña.
- **Desde la terminal (Konsole):** `soia-ia apagar`, `soia-ia encender` o `soia-ia estado`.

Se mantiene apagada aunque reinicies o se actualice el sistema.

Siguiente: [tu sistema día a día](sistema.md).
