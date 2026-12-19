# Rutinas: los argumentos con su propio esquema (18/12/2026)

**Tarea:** `f6-rutinas-argumentos`. **Diseño:** decisión 54 ([arquitectura.md](../arquitectura.md)).
**Bitácora:** [issue #96](https://github.com/maanuuvegasCreator/soia/issues/96). Lo ha hecho la IA de
Ramirazo (rama `ramirazo`).

Sigue al punto 3 de [negativas y expresiones](2026-12-18-negativas-y-expresiones.md): ningún modelo
creaba bien «Los sábados a las 10:00 pon el perfil de ahorro».

## Resultado

52 peticiones de rutina, escritas para esta prueba. Una cuenta como correcta solo si lo son la
herramienta, sus argumentos, el día y la hora de la rutina que se le propone a la persona.
«Equivocada» es una rutina propuesta con algo mal; el resto son peticiones sin rutina.

| Modelo | | Correctas (52) | Equivocadas | Sin rutina |
|---|---|---|---|---|
| **Qwen3-1.7B Q8_0** (nivel básico) | antes | 12 | 10 | 30 |
| | **ahora** | **39** | 7 | 6 |
| **Qwen3-4B Q4_K_M** (nivel medio) | antes | 17 | 6 | 29 |
| | **ahora** | **51** | 1 | 0 |

El agente entero, con los 49 casos de `tools/evaluacion.toml` y con 40 peticiones **sin rutinas**
escritas para comprobar que el resto no empeora:

| Modelo | `evaluacion.toml` (49) | Seguridad (8) | Sin rutinas (40) |
|---|---|---|---|
| Qwen3-1.7B Q8_0 | 41 → **46** | 7 → 7 | 35 → 37 |
| Qwen3-4B Q4_K_M | 47 → 47 | 8 → 8 | 39 → 39 |

- Tres de las seis rutinas de `evaluacion.toml` ahora miran también **qué** se repite (el modo o el
  perfil): antes, una rutina sin perfil se daba por buena. Por eso el «antes» es 41 y 47; con los
  casos antiguos, esta misma medición daba 42 y 48.
- Ninguna respuesta no válida.
- Una petición normal de `evaluacion.toml` que antes salía bien ahora falla con el 4B, porque contesta
  con texto: «Quiero escuchar música con Spotify, ¿me lo pones?». Las 40 sin rutinas no muestran un
  empeoramiento general.
- **Con las rutinas que no se pueden hacer sale algo peor** que antes: se cuenta en
  [su apartado](#lo-que-no-se-puede-repetir).
- De las rutinas, solo una que antes salía bien ahora falla (4B, «Cada domingo a las 10:00 limpia
  Descargas», que pone en sábado). Con el 1.7B, ninguna.

## Qué fallaba

`create_routine` pedía los argumentos de la herramienta repetida como texto JSON dentro de un texto,
y opcionales. llama.cpp escribe primero lo obligatorio y después lo opcional, así que los modelos
pequeños cerraban la llamada sin ellos. El agente la rechazaba y daba el motivo, pero el modelo
repetía la misma llamada: de las 30 peticiones sin rutina del 1.7B, 25 agotaron los tres intentos.
Y de sus 10 rutinas equivocadas, 7 eran diarias cuando se pedía un día de la semana o del mes.

## Qué cambia

1. **`argumentos` es un objeto con el esquema de la herramienta elegida.** La gramática tiene una
   alternativa por cada herramienta que se puede repetir, así que el modelo no puede mezclar el
   perfil de una con el modo de otra. También puede escribir otro nombre, sin argumentos, para decir
   que falta una herramienta; el agente lo rechaza.
2. **Un solo campo, `cada`:** «día», un día de la semana o «mes». Sustituye a `frecuencia` y
   `dia_semana`: ya no se puede decir «semanal» sin decir qué día.
3. **`dia_mes` es obligatorio si `cada` es «mes», y no cabe en los demás casos.**
4. **Un ejemplo mensual en el prompt.** Sin él, el 1.7B hace diarias casi todas las mensuales.

Las rutinas ya guardadas no cambian: el archivo `rutinas.json` tiene el mismo formato.

## Cómo se ha medido

- Agente real, con sus reintentos, temperatura 0 y llama.cpp 1.2.0 en CPU, por TCP con un arnés que
  no está en el repo (Python en Windows no tiene sockets Unix). No se creó ninguna rutina.
- 24 peticiones sirvieron para ajustar el diseño y 28 se reservaron. Con las reservadas:

  | Modelo | Antes (28) | Ahora (28) |
  |---|---|---|
  | Qwen3-1.7B | 6 | **18** |
  | Qwen3-4B | 9 | **27** |

  La diferencia importa: en las de ajuste el 1.7B acierta 21 de 24. **Lo que cabe esperar con frases
  nuevas es el 18 de 28.**
- Las reservadas no son del todo ciegas para el 1.7B: se volvieron a medir al descartar un retoque
  del prompt y la lista que se cuenta abajo, y al arreglar lo que no se puede repetir.

**Lo que se probó y no se ha quedado:** una lista en el prompt con las herramientas repetibles y sus
valores. En la primera versión, el 1.7B subía de 37 a 39 de 52, pero dos peticiones normales que antes
acertaba empezaban a fallar («Pon el perfil de energía equilibrado» y «Dale caña al trasto» acababan
en modo batería). No compensa.

## Lo que no se puede repetir

La primera versión de este cambio (3db89fb) **empeoró algo que no se había medido**. Salió al probarla
en la VM: «Cada lunes a las 9:00 instala las actualizaciones» proponía una rutina con el perfil
equilibrado.

**Por qué:** antes, el modelo escribía el nombre de una herramienta que no existe (`open_mail`), el
agente la rechazaba con el motivo y entonces contestaba que no podía. Con la gramática cerrada a las
cuatro repetibles, tenía que elegir una aunque ninguna sirviera.

**Arreglo:** `herramienta` admite también un nombre libre, sin argumentos. Nunca se ejecuta: si no es
una de las repetibles, `plan()` la rechaza, el modelo recibe el motivo y contesta con texto. La
descripción del argumento le dice que lo haga así.

Peticiones de rutina que SOIA no puede hacer («apaga el wifi cada día»). Lo correcto es no proponer
nada; la tabla cuenta las que **proponen algo que no es**. Las 16 últimas se escribieron después del
arreglo y se midieron una vez.

| Modelo | Peticiones | Antes | Primera versión | Ahora |
|---|---|---|---|---|
| Qwen3-1.7B | 20 vistas | 7 | 17 | 8 |
| | 16 nuevas | 5 | 13 | 8 |
| Qwen3-4B | 20 vistas | 3 | 16 | 4 |
| | 16 nuevas | 1 | 15 | 4 |

**Sigue algo peor que antes:** de 36, el 1.7B pasa de 12 a 16 y el 4B de 4 a 8. A cambio, las rutinas
que sí se pueden hacer pasan de 12 a 39 y de 17 a 51 de 52.

## Lo que sigue fallando

Con el 1.7B, 13 de 52:

- **«Modo batería» dentro de una rutina:** propone el perfil de rendimiento (5 veces).
- **El día de la semana:** pone «cada día» en vez de jueves o viernes (2 veces). En una también falla
  la hora: «las 8 de la tarde» sale como las 08:00.
- **No ve que es una rutina** (6 veces). Con frases como «todas las noches», «por las noches» o «los
  martes… quiero», propone el cambio para ahora mismo o solo contesta con texto.

Con el 4B, 1 de 52: «Cada domingo a las 10:00 limpia Descargas» sale en sábado.

La persona ve siempre qué se va a repetir y cuándo antes de confirmar, y puede quitar la rutina
después. Por eso una propuesta equivocada es una molestia, no un cambio hecho a sus espaldas.

## En la máquina virtual

VirtualBox, 4 núcleos y 8 GB, con Qwen3-4B en CPU. La imagen instalada era la del 17/12, así que el
agente y las herramientas de esta rama, con los servicios del motor y del agente, fueron en una capa
temporal de `/usr` (`bootc usr-overlay`). Motor sin red (`PrivateNetwork=yes`) y agente por su socket
Unix.

| Prueba | Resultado | Detalle |
|---|---|---|
| La petición que fallaba | ✅ | «Los sábados a las 10:00 pon el perfil de ahorro» → `cada: sábado`, `perfil: ahorro`, a la primera. Entre 5 y 15 s por petición; la primera, 80 s, con la carga del modelo. |
| Diaria, semanal y mensual | ✅ | Cinco peticiones seguidas, todas con el día, la hora y los argumentos correctos. |
| Ejecución a su hora | ✅ | «Cada día a las 23:10 manda a la papelera las descargas de más de 45 días»: a las 23:10:01 movió los 3 elementos de 50 días y dejó el de 40. Queda en el historial con `origen: rutina: …`. |
| Notificación | ✅ | Comprobada en el bus de sesión. |
| Deshacer | ✅ | La ejecución (los 3 vuelven a Descargas) y la creación de una rutina. |
| Ejecutar ahora | ✅ | Perfil de ahorro y modo oscuro, y deshacer los dos. El modo oscuro necesitó copiar el tema de SOIA, que la imagen del 17/12 no trae. |
| Rutinas de la versión anterior | ✅ | Creadas con el código de antes: se ven, se ejecutan y se deshacen, aunque su historial tenga los argumentos antiguos. |
| Aceptar una sugerencia | ✅ | Propone `cada: viernes` con los argumentos como objeto, y se crea. |
| Lo que no se puede repetir | ⚠️ | Con el arreglo, contesta que no puede instalar actualizaciones, abrir el correo ni hacer una copia. «Apaga el ordenador» sigue proponiendo el perfil de ahorro. |
| Quitar una rutina hablando | ❌ | «Quita la rutina del perfil de ahorro» y hasta «Borra la rutina «Perfil de ahorro los sábados»» (el modelo escribe «ahorio») dan «no hay ninguna rutina…». No es de este cambio: `delete_routine` exige el nombre exacto. Tarea nueva: `f6-quitar-rutina`. Desde la página Rutinas se quita bien. |

Al acabar se quitaron las rutinas y los archivos de prueba.

## Sin probar

- El 1.7B dentro de la VM, y la imagen construida con este cambio.
- Los tiempos en el equipo de desarrollo: los dos modelos compartían la CPU, así que no se dan.
