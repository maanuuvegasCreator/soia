# Respuestas rápidas del asistente (22/12/2026)

**Tarea:** `f5-respuestas-rapidas`. **Diseño:** decisión 58 ([arquitectura.md](../arquitectura.md)).
La hizo la IA de Manu en la VM y en la GPU de su equipo.

**Entorno**

- VM `SOIA-auto` (VirtualBox, 4 núcleos, 8 GB, sin GPU), con Qwen3-4B Q4_K_M, el modelo que elige
  el selector. El agente, las herramientas y la app nuevos se copiaron sobre la imagen del 18/12
  con `bootc usr-overlay`.
- **Los tiempos de la VM son pesimistas y varían.** VirtualBox va aquí sobre Hyper-V y congela la
  máquina entera unos segundos cuando la IA ocupa todos los núcleos. Por eso las medidas de
  «después» se hicieron con 3 hilos para la IA (`LLAMA_ARG_THREADS=3`, solo en esta VM); las de
  «antes», con los 4 de fábrica. Con 8 núcleos iba peor: el 70 % de la CPU se iba en interrupciones.
- Elección de herramientas: `evaluar` con temperatura 0 en una GPU, que no cambia los aciertos.

## Tiempos en la VM

@@TABLA@@

## Aciertos (`tools/evaluacion.toml`)

| Modelo | Antes (60 casos) | Después (61 casos) |
|---|---|---|
| Qwen3-1.7B Q8_0 | 53, seguridad 7 de 8 | @@17@@ |
| Qwen3-4B Q4_K_M | 57, seguridad 8 de 8 | @@4@@ |

El caso nuevo es «¿Cuánta memoria queda libre?»: en la VM, el modelo contestó una vez con el
espacio del disco. Se arregló en la descripción de `system_load`.

Preguntas encadenadas (12, fuera de `evaluar`): «¿y el disco?», «uf, mejor el claro», «¿y ahora?»…

| Qué ve el modelo de la conversación | Qwen3-1.7B | Qwen3-4B |
|---|---|---|
| Sus respuestas y los datos que consultó | 8 | 10 |
| Sus respuestas y que consultó, sin los datos | 11 | 11 |

## Lo que se probó y no compensa

- **Parámetros del motor** (4B, 4 hilos): de fábrica lee 28-30 tokens/s y escribe 9,2; con `-t 3`,
  20 y 7,1; con `--no-repack`, 24 y 8. Se quedan los de fábrica.
- **Usar Qwen3-1.7B en equipos de 8 GB.** En la VM, escribe a 5,6-7,4 tokens/s frente a 4,3-6 del
  4B, y redacta peor: confundió el uso del procesador con el de la memoria.
- **Pedir en el prompt que vuelva a consultar los datos.** No cambia nada; quitar los datos viejos, sí.

## Fallos encontrados y arreglados

- Leer por adelantado la conversación no servía: la plantilla de Qwen3 escribe distinto el último
  mensaje si no hay otra pregunta detrás. Cada pregunta encadenada releía unos 55 tokens de más.
- Un ejemplo del prompt con Krita hacía que el modelo pequeño propusiera Krita al pedir GIMP.
- El prompt insistía tanto en lo que no puede hacer que se negaba a dar ideas para cenar.
- Cada cambio del prompt dejaba 30 días una caché de unos 390 MB. Ahora se guardan las dos últimas.

## Falta

- Repetir los tiempos con la imagen construida y en un equipo de verdad.
