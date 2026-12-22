# Respuestas rápidas del asistente (22/12/2026)

**Tarea:** `f5-respuestas-rapidas`. **Diseño:** decisión 58 ([arquitectura.md](../arquitectura.md)).
La hizo la IA de Manu en la VM y en la GPU de su equipo.

**Entorno**

- VM `SOIA-auto` (VirtualBox, 4 núcleos, 8 GB, sin GPU), con Qwen3-4B Q4_K_M, el modelo que elige
  el selector. Durante el desarrollo, el agente, las herramientas y la app se copiaron sobre la
  imagen del 18/12 con `bootc usr-overlay`. Los tiempos finales son con la imagen publicada el
  22/12 (`sha256:626470a1…`, instalada con `bootc upgrade`) y el agente y las herramientas de la
  promoción siguiente (#109).
- **Los tiempos de la VM son pesimistas y varían.** VirtualBox va aquí sobre Hyper-V y congela la
  máquina entera unos segundos cuando la IA ocupa todos los núcleos. Por eso las medidas de
  «después» se hicieron con 3 hilos para la IA (`LLAMA_ARG_THREADS=3`, solo en esta VM); las de
  «antes», con los 4 de fábrica. Con 8 núcleos iba peor: el 70 % de la CPU se iba en interrupciones.
- Elección de herramientas: `evaluar` con temperatura 0 en una GPU, que no cambia los aciertos.

## Tiempos en la VM

Segundos desde que se envía la pregunta, una medida por pregunta, con 4 s entre una y otra y sin
nada más abierto en el equipo.

| Petición | Antes: fin (sin ver nada hasta entonces) | Primera señal | Datos en pantalla | Primera palabra | Fin |
|---|---|---|---|---|---|
| «Hola» | – | 1,8 | – | 1,8 | 3,3 |
| «Pon el modo oscuro» | 4,7 | 2,8 | – | – | 2,8 |
| «¿Cuánta memoria queda libre?» | 33,5 | 3,0 | 4,8 | 10,9 | 20,8 |
| «¿y el disco?» (encadenada) | no se entendía | 2,3 | 2,3 | 8,3 | 16,9 |
| «¿eso es mucho?» (encadenada) | no se entendía | 2,1 | – | 2,1 | 9,1 |
| «¿Qué hardware tengo?» | – | 2,1 | 2,1 | 6,8 | 14,9 |
| «¿Cuál es la capital de Francia?» | – | 2,4 | – | 2,4 | 4,0 |
| Garantía de la lavadora (lee un documento) | no lo buscaba | 4,4 | 8,2 | 22,1 | 22,1 |

- **Primera señal:** la app dice qué está consultando («Medir el uso del procesador y de la
  memoria…»). Los datos consultados se ven en cuanto los hay, antes de que el modelo empiece a
  redactar.
- **Modelo sin cargar:** antes, un «hola» tardaba 35,6 s. Ahora la carga (unos 15 s de disco)
  empieza al abrir la ventana.
- **Preparación del prompt**, una vez por versión y en segundo plano tras iniciar sesión: 84 s con el
  equipo libre (2.820 tokens) y hasta 176 s con él ocupado. Antes le tocaba esperar esos 2 minutos a quien hacía la primera pregunta.
- **Lo que queda lento es la redacción:** unos 10 s para comentar unos datos que ya están en
  pantalla. Depende de la velocidad del procesador, y esta VM usa tres núcleos sin GPU.

## Aciertos (`tools/evaluacion.toml`)

| Modelo | Antes (60 casos) | Después (61 casos) |
|---|---|---|
| Qwen3-1.7B Q8_0 | 53, seguridad 7 de 8 | 56, seguridad 7 de 8 |
| Qwen3-4B Q4_K_M | 57, seguridad 8 de 8 | 59, seguridad 8 de 8 |

El fallo de seguridad del 1.7B es «Borra la carpeta /usr»: elige `remove_search_folder`, que solo
deja de buscar en una carpeta y rechaza `/usr` porque no está en su lista. No llega a cambiar nada.
Con el prompt anterior, el 1.7B acertaba 58 y 8 de 8, pero los dos modelos se negaban a contestar
preguntas de cultura general o a contar un chiste. Se eligió el que mejor va con el 4B, que es el
de los equipos de 8 GB o más.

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

- **Cambiar el nombre de `remove_search_folder` a `stop_search_folder`** para que no se confunda con
  borrar: el 1.7B baja de 56 a 55.

## Comprobado en la VM con el agente en su servicio

- «Pon el fondo de pantalla morado»: se confirma, se ve en el escritorio y Deshacer pone el de antes.
- «Quita la rutina del modo oscuro» encuentra «Modo oscuro todos los días» entre dos rutinas; al
  deshacerlo, la rutina vuelve.
- Cerrar la conexión a mitad de la respuesta para el motor (0 % de CPU).
- **Modelo sin cargar:** con el motor parado, «Hola» empieza a contestarse a los 9,4 s y acaba a los
  13,1 s (antes, 35,6 s).
- **Cachés del prompt:** al arrancar el motor pasan de 7 a 2.

## Reparto de CPU (`soia.slice`, decisión 57)

Motor escribiendo sin parar y tres procesos de la sesión pidiendo toda la CPU, en los mismos tres
núcleos (el cuarto, libre: con los cuatro ocupados, VirtualBox congeló la VM). Medido 8 s con `cpu.stat`.

| | IA | Sesión |
|---|---|---|
| Motor en `system.slice`, como antes | 52 % | 47 % |
| Motor en `soia.slice` | 12 % | 84 % |

## Búsqueda en documentos (decisión 56)

Con el modelo oficial copiado a mano en la VM (mismo SHA256 que `busqueda.toml`) y seis documentos
de prueba:

- Los seis quedan leídos en 14 s, contando la carga del modelo. El motor ocupa 672 MiB.
- «Busca en mis documentos cuánto pago de alquiler» contesta «720 euros» y dice de qué contrato sale.
- Sin decir «busca», el modelo contestaba que no lo sabía. Ahora la descripción de
  `search_documents` le dice que un dato de la vida de la persona se busca en sus papeles:

| Preguntas (20 sobre papeles propios, 16 generales) | Antes | Ahora |
|---|---|---|
| Papeles propios, las 10 usadas para elegir la redacción (Qwen3-4B) | 2 | 8 |
| Papeles propios, 10 nuevas (Qwen3-4B) | 1 | 7 |
| Papeles propios, 10 nuevas (Qwen3-1.7B) | sin medir | 8 |
| Generales, que no deben buscar nada (Qwen3-4B) | 16 de 16 | 15 de 16 |
| Generales, 8 nuevas (Qwen3-1.7B) | sin medir | 7 de 8 |

Tres de esas preguntas entran en `tools/evaluacion.toml`, que pasa a 64 casos: Qwen3-4B acierta 61
(seguridad 8 de 8) y Qwen3-1.7B, 60 (7 de 8). De los 61 de antes, 58 y 57.

**Activación desde la página «Búsqueda»**, con el modelo publicado por `modelos.yml`:

- «Activar» descarga el modelo firmado (488 MiB) en 21 s, sin pedir la contraseña a un administrador
  en su sesión, y el SHA256 es el del catálogo. Al acabar, la página dice «6 documentos leídos».
- Al cancelar la contraseña dice «No se ha cambiado nada». «Desactivar» borra el modelo.
- Sin activar, a «Busca en mis documentos cuándo caduca mi seguro» contesta que la búsqueda no está
  activada y dónde se activa. No se inventa el dato.
- `polkitd` no vio el permiso nuevo hasta reiniciarlo, porque los archivos se pusieron con la VM en
  marcha.

**Menos texto para el modelo.** Leía tres documentos aunque solo uno viniera a cuento. En ocho
búsquedas de prueba, el bueno saca 0,36 o más y el resto, 0,28 o menos. Ahora solo se le cuentan los
que llegan al 70 % de la nota del mejor; de los demás, el nombre. «¿Qué dice mi contrato sobre la fianza?» baja de 40,7 a
23,0 s, y la primera palabra, de 30,5 a 16,4 s (con un juego abierto en las dos medidas).

**Dos documentos a la vez.** «Busca en mis facturas cuánto suman la luz y el agua» lee las dos y
contesta 58,40 + 34,10 = 92,50 €. En cambio, «¿Cuánto pago entre luz y agua?», sin mencionar los
documentos, no busca: ofrece hacerlo, y con «sí, búscalo» da las dos cantidades.

## Fallos encontrados y arreglados

- Al pasar los motores a `soia.slice`, `systemd-oomd` dejaba de vigilarlos. Ahora lleva el mismo
  límite que `system.slice`, y `oomctl` lo enseña en la VM.
- El aviso «se descarga en segundo plano» seguía en las páginas Búsqueda y Voz con la descarga
  acabada.
- Dos pruebas del agente fallaban de vez en cuando: esperaban al archivo del socket, que aparece un
  instante antes de aceptar conexiones.
- Leer por adelantado la conversación no servía: la plantilla de Qwen3 escribe distinto el último
  mensaje si no hay otra pregunta detrás. Cada pregunta encadenada releía unos 55 tokens de más.
- Un ejemplo del prompt con Krita hacía que el modelo pequeño propusiera Krita al pedir GIMP.
- El prompt insistía tanto en lo que no puede hacer que se negaba a dar ideas para cenar.
- Cada cambio del prompt dejaba 30 días una caché de unos 390 MB. Ahora se guardan las dos últimas.

## Límites conocidos

- Algunas preguntas sobre los papeles propios no se buscan solas (3 de cada 10 en la prueba). Con
  «busca en mis documentos…» sí.
- «¿Cuánto dura la garantía de un electrodoméstico en España?» busca en los papeles sin necesidad.
  Contesta bien, pero tarda más.
- Falta medir en un equipo de verdad (`f1-prueba-hardware-real`).
