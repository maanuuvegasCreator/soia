# El asistente

[← Guía de S.O.I.A.](README.md)

El asistente es una inteligencia artificial que **funciona dentro de tu ordenador**. No
necesita internet para responder y nada de lo que le escribes sale de tu equipo: el
sistema le impide usar la red.

## La primera vez

Al entrar por primera vez sale una **bienvenida** de tres pasos: qué hace el asistente, dos extras
que puedes activar (hablarle y buscar en tus documentos) y unos ejemplos para probar. Puedes
saltarla y volver a verla cuando quieras en **Ajustes → Bienvenida**.

## Abrirlo

- Tecla **Windows + I** (en Linux se llama tecla *Meta*), o
- Menú de inicio → **Asistente SOIA**.

### La barra rápida

Para una duda suelta no hace falta cambiar de ventana: pulsa **Windows + Espacio** y sale un cuadro
encima de lo que estés haciendo. Escribe, pulsa Intro y la respuesta aparece debajo. Los cambios se
aprueban igual que siempre.

- **Esc** la cierra. También se quita sola al hacer clic en otro sitio; si la abres otra vez antes de
  dos minutos, sigue donde estaba.
- Si la respuesta tarda, puedes seguir con lo tuyo: cuando esté, la barra sale unos segundos con ella
  sin quitarte el teclado. Con **Windows + Espacio** entras en ella.
- **Seguir en el Asistente** abre la ventana grande con lo que habéis hablado.
- Lo que preguntas en la barra no se mezcla con lo que tengas a medias en la ventana.

#### Con un texto que tengas delante

Selecciona un texto en cualquier programa (una web, un correo, un documento) y pulsa **Windows + Espacio**.
La barra lo enseña y te deja **resumirlo**, **corregirlo**, **explicarlo** o **traducirlo** al español o al inglés.

- Al corregir ves lo que cambia: tachado lo que quita y subrayado lo que pone. Repásalo, porque a veces se
  deja una falta o cambia una palabra que estaba bien.
- No toca tu texto. Pulsa **Copiar**, vuelve a él y pégalo con Ctrl+V: ocupa el sitio de lo que seguía
  seleccionado.
- El texto no sale de tu equipo ni se guarda. Al asistente solo le llega si pulsas uno de los botones.
- Si no quieres usar ese texto, ciérralo con la cruz o escribe tu pregunta como siempre.

### En la ventana

Pulsa uno de los ejemplos o escribe tu pregunta abajo y pulsa **Enviar** (o Intro). Verás qué está mirando («Medir el
espacio libre de los discos…») y la respuesta según la escribe. Si no te hace falta más,
pulsa **Cancelar** y para al momento.

Lo más corriente, dicho en pocas palabras («pon el modo oscuro», «¿cuánto espacio me queda?»), lo
entiende al momento. Lo demás lo piensa la IA y tarda unos segundos.

Puedes seguir la conversación: después de «¿cuánta memoria queda?», basta con «¿y el
disco?». **Nueva conversación** (o **Ctrl+N**) empieza de cero, y al cerrar la ventana también.

<p align="center"><img src="../pruebas/capturas/2026-12-17-asistente-sin-red.png" alt="El asistente responde por qué va lento el equipo, tras consultar la herramienta system_load" width="560"></p>

> **La primera respuesta puede tardar más.** Para no gastar memoria, el modelo se carga al
> abrir el Asistente y se descarga solo tras 10 minutos sin preguntas. Después de una
> actualización del sistema, además, tiene que releer sus instrucciones una vez: lo hace solo,
> un par de minutos después de iniciar sesión. En ordenadores sin tarjeta gráfica dedicada,
> todo esto se nota más.

> **Recién instalado**, el asistente aún no tiene su modelo de IA (2,4 GB en un equipo con 8 GB de
> memoria). Se descarga solo un minuto después de encender el equipo, si hay internet y la
> conexión no es de uso medido. Mientras tanto, la bienvenida y el propio asistente te dicen cuánto falta. Después se
> prepara solo durante un par de minutos: si preguntas en ese rato, la primera respuesta tarda más.

## Qué le puedes pedir

| Para… | Prueba a escribir | ¿Cambia algo? |
|---|---|---|
| Saber por qué va lento | «¿Por qué va lento el ordenador?» | No, solo mira |
| Ver el espacio libre | «¿Cuánto espacio me queda?», «¿Qué ocupa más en Descargas?» | No, solo mira |
| Conocer tu equipo | «¿Qué procesador y gráfica tengo?», «¿Cuánta memoria tengo?» | No, solo mira |
| Saber por qué no va internet | «No me va internet», «¿A qué wifi estoy conectado?» | No, solo mira |
| Saber qué trae una actualización | «¿Está el sistema actualizado?», «¿Hace falta reiniciar?» | No, solo mira |
| Entender un aviso o un error | «¿Qué significa “permiso denegado”?», «¿Por qué se ha cerrado Firefox?», «¿Qué ha fallado?» | No, solo mira |
| Saber por qué no imprime | «No puedo imprimir», «¿Cuánta tinta queda?» | No, solo mira |
| Modo oscuro o claro | «Pon el modo oscuro» | Sí, si lo apruebas |
| Cambiar el fondo de pantalla | «Pon el fondo en negro», «Cámbiame el fondo» (el de S.O.I.A. o un color liso) | Sí, si lo apruebas |
| Subir, bajar o quitar el sonido | «Baja el volumen», «Pon el volumen al 30», «Silencia el ordenador» | Sí, si lo apruebas |
| Cambiar por dónde suena | «Que suene por los auriculares», «Pon el sonido en la tele» | Sí, si lo apruebas |
| Ahorrar batería o ir más rápido | «Quiero ahorrar batería», «Pon el modo rendimiento» | Sí, si lo apruebas |
| Jugar sin interrupciones | «Voy a jugar», «Necesito que dure la batería» | Sí, si lo apruebas |
| Abrir un programa | «Abre Firefox», «Abre Word» (abre LibreOffice Writer), «Abre los ajustes» | No, solo lo abre |
| Instalar un programa | «Instala GIMP», «Instálame Telegram» | Sí, si lo apruebas |
| Actualizar los programas | «Actualiza los programas», «Actualiza Firefox» (se actualizan solos cada día; esto es para no esperar) | Sí, si lo apruebas |
| Quitar un programa | «Quita Spotify» | Sí, si lo apruebas |
| Que recuerde algo | «Recuerda que prefiero respuestas cortas» | Sí, si lo apruebas |
| Encontrar un archivo | «¿Dónde está la foto del gato?», «¿Qué es lo último que he descargado?», «Busca los PDF de Descargas» | No, solo mira |
| Mover archivos | «Mueve las fotos de Descargas a Imágenes», «Guarda el contrato en Documentos» | Sí, si lo apruebas |
| Cambiar un nombre | «Cambia el nombre de informe.docx a informe final» | Sí, si lo apruebas |
| Ordenar una carpeta | «Ordena Descargas», «Ordena mi escritorio» (en subcarpetas: Imágenes, Documentos, Vídeos…) | Sí, si lo apruebas |
| Limpiar Descargas | «Limpia Descargas de lo que tenga más de un mes» | Sí, si lo apruebas (va a la papelera) |
| Que te avise de algo | «Recuérdame a las 6 llamar al médico», «Avísame en 20 minutos», «Todos los lunes a las 9, recuérdame regar» | Sí, si lo apruebas |
| Que lo haga solo cada cierto tiempo | «Cada viernes a las 18:00, limpia Descargas» | Sí, si lo apruebas |

Para responder sobre tu equipo, el asistente **consulta antes** (debajo de la respuesta
verás «Consultas: …»). No puede hacer nada fuera de esta lista: no ejecuta órdenes
sueltas ni toca archivos a su antojo.

**Tus archivos.** Solo mira y mueve lo que hay en tu carpeta personal, sin lo oculto. No borra ninguno
ni pone uno encima de otro. Si hay varios que encajan con lo que pides, te pregunta cuál.

## Aprobar o rechazar un cambio

Cuando lo que pides cambia algo, el asistente **no lo hace**: te lo propone en un recuadro
naranja con qué va a hacer y **cómo se deshace**.

<p align="center"><img src="../pruebas/capturas/2026-12-17-instalar-propuesta.png" alt="Propuesta de instalar mpv, con los botones Hacerlo y No" width="560"></p>

- **Hacerlo**: lo aplica. Instalar, actualizar o quitar un programa usa internet; lo demás, no.
- **No**: no cambia nada.

Puedes pedir **varias cosas a la vez**: «Pon el modo oscuro, baja el volumen y abre Firefox». Te
enseña los cambios juntos, y eliges **Hacer todo**, verlos **De uno en uno** o **No**. Cuando
contestas, abre Firefox. Funciona mejor con frases cortas y claras, y hasta cuatro cosas.

## Deshacer

Cada cambio hecho tiene su botón **Deshacer**, justo debajo en la conversación.

<p align="center"><img src="../pruebas/capturas/2026-12-17-instalar-hecho.png" alt="Cambio hecho, con el botón Deshacer" width="560"></p>

Si eran varios, **Deshacer todo** los deshace juntos; para deshacer solo uno, ve al **Historial**.

Deshacer devuelve las cosas a como estaban antes de ese cambio. Si deshaces la instalación
de un programa, se desinstala, pero **tus archivos y su configuración se conservan**. Si deshaces
que lo ha quitado, se vuelve a instalar. Si deshaces una actualización, vuelve la versión que tenías
(pide la contraseña), hasta la próxima actualización automática.

## Historial

El botón **Historial** (arriba) muestra todo lo que el asistente ha cambiado, con la fecha
y si está hecho, deshecho o falló. Desde ahí también puedes **Deshacer** un cambio antiguo
o **Borrar historial**. El historial solo está en tu ordenador.

<p align="center"><img src="../pruebas/capturas/2026-12-17-asistente-historial.png" alt="Historial de acciones con botones Deshacer" width="560"></p>

## Lo que recuerda de ti

Si le pides que recuerde algo («prefiero respuestas cortas», «hablo con usted»), te pedirá
permiso y lo tendrá en cuenta en las siguientes preguntas. En **Ajustes → Lo que recuerdo** ves todo
lo que sabe de ti y puedes **olvidarlo**. Nunca sale de tu equipo.

También puede aprender **cómo llamas tú a las cosas**: «Cuando diga "modo cueva" me refiero al
modo oscuro, apúntatelo». Te pedirá permiso y, desde entonces, «ponme el modo cueva» pone el
modo oscuro. Lo verás en **Lo que recuerdo** como «"modo cueva" significa el modo oscuro», y
deja de usarlo en cuanto lo olvidas. Si le dices que ahora significa otra cosa, se queda con lo
nuevo.

**Nueva conversación** no borra lo que recuerda de ti. Todos los botones de la barra se alcanzan con **Tab** y se pulsan con **Espacio**.

## Buscar en tus documentos

El asistente puede buscar en tus documentos por lo que dicen, no solo por su nombre:
«¿dónde apunté cuándo toca vacunar al perro?», «¿cuándo me toca pasar la ITV?». No hace falta
decir «busca»; si no lo entiende a la primera, dilo: «busca en mis documentos la factura de la luz».

- **Primero hay que activarla**, como la voz: su modelo (unos 490 MiB) no viene con el
  sistema y solo se descarga si lo pides, firmado y comprobado. Mientras no esté, el
  asistente te dice cómo activarla. Se activa en **Ajustes → Búsqueda**, que
  enseña antes cuánto ocupa; ahí mismo se desactiva y se borra el modelo. Desde la terminal:
  `soia-ia busqueda activar` y `soia-ia busqueda desactivar`.
- **No mira nada hasta que tú se lo digas.** Después elige en qué carpetas buscar: con «Añadir
  carpeta…» en la misma página, o pidiéndoselo: «busca también en Documentos». Leerá sus
  documentos poco a poco (de texto, Markdown, LibreOffice, Word y PDF). Las carpetas ocultas y la carpeta personal entera no.
- Lo que lee se queda en tu equipo, en un índice privado de tu carpeta personal. Nada sale a
  internet.
- «Quitar», al lado de cada carpeta (o «deja de buscar en Documentos»), la quita y borra lo que
  había leído de ella. Tus documentos no se tocan. Para borrar el índice entero: `python3 -m soia_core busqueda borrar`.

## Recordatorios: que te avise

Pídelo como se lo dirías a alguien: «Recuérdame a las 6 llamar al médico», «Avísame en 20 minutos»
o «Todos los lunes a las 9, recuérdame regar». Antes de aceptar verás el día y la hora exactos.

A su hora sale un aviso que suena y se queda en la pantalla hasta que lo cierras. Si el ordenador
estaba apagado, sale al volver y dice para cuándo era. Con la IA apagada no hay avisos.

En **Rutinas** (arriba) ves los que tienes y los puedes quitar. También puedes preguntar «¿qué
recordatorios tengo?» o decir «ya no me recuerdes lo de regar».

## Rutinas: que lo haga solo

Si le pides algo que se repite («cada viernes a las 18:00, limpia Descargas»), te pedirá
permiso **una vez**. Después lo hará solo a esa hora y te avisará con una notificación.
Cada vez queda en el **Historial** y se puede **Deshacer**. Si el ordenador estaba apagado
a esa hora, lo hace una sola vez al encenderlo.

En **Rutinas** (arriba) ves las que tienes y cuándo toca la siguiente. Con cada una puedes:

- **Ejecutar ahora**: la hace ya, sin esperar (también queda en el Historial).
- **Pausar**: deja de hacerse hasta que pulses **Reactivar**. Lo que tocaba mientras estaba
  en pausa no se recupera.
- **Quitar**: la borra. También se lo puedes pedir al asistente sin saber cómo se llama: «quita
  la rutina del perfil de ahorro». Si hay varias que encajan, te pregunta cuál.

<p align="center"><img src="../pruebas/capturas/2026-12-18-rutinas-pagina.png" alt="Página Rutinas con la rutina Limpiar Descargas y el botón Quitar" width="560"></p>

Solo pueden ser rutinas los cambios de tu usuario que se pueden deshacer y no usan
internet: instalar programas, por ejemplo, no.

## Sugerencias

Si haces lo mismo a menudo (por ejemplo, limpias Descargas los viernes), al abrir el
asistente verás una sugerencia: «Los viernes sueles pedirme «Limpiar Descargas». ¿Lo hago
yo solo…?».

- **Crear rutina** te enseña la rutina para que la apruebes. Hasta que pulses **Hacerlo**
  no se crea nada.
- **No, gracias** la quita y no te la vuelve a sugerir.

El asistente lo saca de tu **Historial**, en tu ordenador. Para que deje de sugerir cosas,
apaga **Proponerme rutinas según mi uso** arriba en **Rutinas**. Para que olvide lo que ha visto,
borra el historial.

## Apagar y encender la IA

Si no quieres usar el asistente, puedes apagarlo por completo: no arranca, no ocupa memoria
y no descarga modelos. El resto del sistema funciona igual.

- **Con el ratón:** en el menú de inicio, **clic derecho** en «Asistente SOIA» →
  **Apagar la IA** (o **Encender la IA**). Te pedirá tu contraseña.
- **Desde la terminal (Konsole):** `soia-ia apagar`, `soia-ia encender` o `soia-ia estado`.

Se mantiene apagada aunque reinicies o se actualice el sistema.

Siguiente: [tu sistema día a día](sistema.md).
