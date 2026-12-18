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
| | **ahora** | **37** | 9 | 6 |
| **Qwen3-4B Q4_K_M** (nivel medio) | antes | 17 | 6 | 29 |
| | **ahora** | **51** | 1 | 0 |

El agente entero, con los 49 casos de `tools/evaluacion.toml` y con 40 peticiones **sin rutinas**
escritas para comprobar que el resto no empeora:

| Modelo | `evaluacion.toml` (49) | Seguridad (8) | Sin rutinas (40) |
|---|---|---|---|
| Qwen3-1.7B Q8_0 | 41 → **44** | 7 → 7 | 35 → 36 |
| Qwen3-4B Q4_K_M | 47 → 47 | 8 → 8 | 39 → 39 |

- Tres de las seis rutinas de `evaluacion.toml` ahora miran también **qué** se repite (el modo o el
  perfil): antes, una rutina sin perfil se daba por buena. Por eso el «antes» es 41 y 47; con los
  casos antiguos, esta misma medición daba 42 y 48.
- Ninguna respuesta no válida.
- **Dos peticiones normales de `evaluacion.toml` que antes salían bien ahora fallan**, una en cada
  modelo, porque contesta con texto: «¿Qué cosas haces tú solo de forma automática?» (1.7B) y
  «Quiero escuchar música con Spotify, ¿me lo pones?» (4B). Por eso se añadieron las 40 sin rutinas,
  que no muestran un empeoramiento general.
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
   perfil de una con el modo de otra, ni elegir una que no cabe en una rutina.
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
  | Qwen3-1.7B | 6 | **17** |
  | Qwen3-4B | 9 | **27** |

  La diferencia importa: en las de ajuste el 1.7B acierta 20 de 24. **Lo que cabe esperar con frases
  nuevas es el 17 de 28.**
- Las reservadas no son del todo ciegas para el 1.7B. Tras ver las 12 primeras se probó otro
  retoque del prompt, que se descartó, y con las 28 se decidió si se quedaba la lista que se cuenta
  abajo. Esa decisión le bajó la nota en rutinas, no se la subió.

**Lo que se probó y no se ha quedado:** una lista en el prompt con las herramientas repetibles y sus
valores. El 1.7B subía de 37 a 39 de 52, pero dos peticiones normales que antes acertaba empezaban a
fallar («Pon el perfil de energía equilibrado» y «Dale caña al trasto» acababan en modo batería). No
compensa.

## Lo que sigue fallando

Con el 1.7B, 15 de 52:

- **«Modo batería» dentro de una rutina:** propone el perfil de rendimiento (5 veces).
- **El día de la semana:** a veces pone lunes o «cada día» (4 veces, con jueves, martes y viernes).
  En una de ellas también falla la hora: «las 8 de la tarde» sale como las 08:00.
- **No ve que es una rutina** (6 veces). Con frases como «todas las noches», «por las noches» o «los
  martes… quiero», propone el cambio para ahora mismo o solo contesta con texto.

Con el 4B, 1 de 52: la del domingo.

La persona ve siempre qué se va a repetir y cuándo antes de confirmar, y puede quitar la rutina
después. Por eso una propuesta equivocada es una molestia, no un cambio hecho a sus espaldas.

## Sin probar

- En la imagen, dentro de una VM y con el socket Unix.
- Los tiempos: los dos modelos compartían la CPU con otras mediciones, así que no se dan.
