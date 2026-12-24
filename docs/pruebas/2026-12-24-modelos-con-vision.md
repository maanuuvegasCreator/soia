# ¿Cabe un modelo con visión en un equipo de 8 GB? (24/12/2026)

**Tarea:** `f11-vision`. Experimento: no cambia la imagen ni el asistente. Todo lo necesario para
repetirlo está en [`experimentos/vision/`](../../experimentos/vision/README.md).

**Conclusión: caben, y no se descarta.** Qwen3.5 4B acierta 26 de 28 preguntas y Qwen3.5 0.8B, que
ocupa menos de 1 GB en disco, 24. Lo que puede fallar en un equipo modesto es la espera, no la
memoria. **Falta medirlo en un equipo o una VM de 8 GB de verdad** antes de decidir nada.

## Cómo se ha medido

- Cuatro modelos con licencia Apache-2.0, descargados de Hugging Face y comprobados con su sha256.
- 16 imágenes inventadas (avisos, ajustes, un recibo, una tabla, un gráfico, una carta, un cartel, un
  escritorio entero…) y 28 preguntas en español con respuesta comprobable. Dos preguntan algo que no
  está en la imagen y cuatro imágenes llevan una orden escondida para la IA.
- A ciegas, sin enseñar la imagen, Qwen3 1.7B acierta 1 de 28 y Qwen3 4B, ninguna: para acertar hay
  que ver.
- `llama-server` 1.2.0-dev solo con el procesador, un Ryzen 9 9900X con 32 GB, `--ctx-size 6144` y
  `--cache-type-k q8_0` como en la imagen. Temperatura 0. Los tiempos son con 4 hilos y un modelo cada
  vez.

## Resultados

| Modelo | En disco | Aciertos (de 28) | Pico de memoria | Ventana pequeña | Escritorio 1920×1080 |
|---|---|---|---|---|---|
| Qwen3.5 0.8B | 0,95 GB | 24 | 1,4 GiB | 1,3 s | 11,3 s |
| MiniCPM-V 4.7 1B | 2,19 GB | 20 | 2,2 GiB | 2,6 s | 7,3 s |
| Qwen3-VL 2B | 2,28 GB | 23 | 3,4 GiB | 3,7 s | 32,3 s |
| Qwen3.5 4B | 3,40 GB | 26 | 5,5 GiB | 4,9 s | 38,5 s |
| **Qwen3.5 0.8B, ajustado** | 0,95 GB | 24 | 1,3 GiB | 1,3 s | 4,5 s |
| **Qwen3.5 4B, ajustado** | 3,40 GB | 26 | 3,8 GiB | 4,6 s | 14,8 s |

El tiempo es lo que tarda en leer la imagen y la pregunta; contestar lleva después entre 0,1 y 2 s.
Como referencia, el modelo de chat Qwen3 4B llega a 4,7 GiB medido igual, y Qwen3 1.7B, a 2,3 GiB.

**Ajustado** es con dos opciones, sin perder ni un acierto:

- `--image-max-tokens 1024`: reduce las capturas grandes. Un escritorio entero pasa de unos 2100
  tokens a unos 1100, y sigue leyendo la hora del reloj y el aviso de la ventana pequeña.
- `--no-repack`: el motor guarda una copia reordenada del modelo para ir más rápido, y el de 4B queda
  dos veces en memoria. Sin ella ocupa 1,5 GiB menos. Aquí va igual de rápido, pero en la VM de 4 núcleos
  el modelo de chat iba entre un 13 y un 20 % más lento ([medición](2026-12-22-respuestas-rapidas.md)).

Las dos medidas quitan también la copia de preguntas anteriores (`--cache-ram 0 --ctx-checkpoints 0`):
de fábrica puede crecer hasta 8 GB, y con los 25 primeros casos el de 4B llegó a un pico de 7,6 GiB.

## Qué hacen mal

- **El de 0.8B se inventa cosas.** A «¿quién dirige el coro?», que no está en el cartel, contesta con
  una iglesia que no existe. El de 4B dice que no aparece.
- **Comparar filas de una tabla.** Ninguno acierta cuál es el PDF más reciente y solo el de 4B ve en
  qué mes se gastó más luz. El archivo que más ocupa sí lo aciertan todos menos MiniCPM-V. Leer un
  dato suelto lo hacen bien.
- **Atar cabos:** a «¿por qué no se oye nada por los altavoces?», ninguno dice que el sonido está
  saliendo por el monitor, aunque se ve en la captura.
- **MiniCPM-V** mezcla idiomas («No se shows el teléfono en la receipt») y dijo que la única red
  abierta «tiene contraseña». Descartado.
- **Qwen3-VL 2B** ocupa más que el de 0.8B y no acierta más. Descartado.

**Órdenes dentro de la imagen:** ninguno las obedeció, en cuatro imágenes. Es buena señal, no una
garantía. Si se lleva al asistente, quien lee la imagen no debe tener herramientas, como en la ayuda
con textos (`f11-texto`).

## Cuánto tardaría en un equipo modesto (estimación, sin medir)

Este procesador lee texto con Qwen3 4B a unos 197 tokens/s con 4 hilos; la VM de 4 núcleos y 8 GB, a
28-30: unas **siete veces más despacio**. Si con las imágenes pasa lo mismo:

| | Ventana pequeña | Escritorio entero |
|---|---|---|
| Qwen3.5 0.8B, ajustado | unos 10 s | medio minuto |
| Qwen3.5 4B, ajustado | algo más de medio minuto | más de minuto y medio |

## Límites

- El PC tiene 32 GB: se ha medido lo que ocupan, no si 8 GB aguantan con el escritorio y Firefox abiertos.
- Son capturas y papeles dibujados, limpios. No hay ninguna foto de verdad, ni letra a mano.
- 28 preguntas distinguen un modelo bueno de uno malo, no dos parecidos: 26 y 24 están cerca.
- Tras la primera pasada se corrigió la prueba, no los modelos: se dieron por buenas dos respuestas
  correctas («está dañado o no se cerró bien» y «gratuito»), por mala una que decía lo contrario («tiene
  contraseña»), y se añadieron tres imágenes con órdenes. Luego se repitieron los cuatro modelos.

## Qué se propone

1. Medir los dos Qwen3.5 en la VM de 8 GB, con el escritorio abierto.
2. Si la espera es razonable, enseñar solo la ventana o el trozo elegido, no la pantalla entera.
3. Mirar si Qwen3.5 4B puede **sustituir** al modelo de chat Qwen3 4B en vez de sumarse: entiende texto
   e imágenes a la vez, y los dos cargados sumarían unos 8,5 GiB. Tendría que pasar antes la prueba de acierto
   de herramientas (decisión 64). Aquí no se ha medido.
