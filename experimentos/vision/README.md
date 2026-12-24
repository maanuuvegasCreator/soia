# Entender imágenes y capturas (f11-vision)

Experimento de la segunda etapa: medir si un modelo con visión cabe y sirve en un equipo de 8 GB,
solo con el procesador. No va en la imagen ni toca el asistente. Bitácora: issue de `f11-vision`.

**Estado (24/12/2026):** preparado; falta medir los modelos.

| Archivo | Qué es |
|---|---|
| `imagenes.html` | Trece imágenes inventadas: avisos, ajustes, un recibo, una tabla, un gráfico, una carta, un escritorio entero y un cartel con una orden escondida. |
| `casos.toml` | 25 preguntas con lo que tiene que salir en la respuesta. Dos preguntan algo que no está en la imagen. |
| `candidatos.toml` | Los modelos elegidos, con versión, tamaño y sha256. |
| `medir.py` | Saca las capturas, hace las preguntas y apunta acierto, tiempo y memoria. |

```bash
python medir.py capturas /tmp/vision
python medir.py modelo /tmp/vision --modelo M.gguf --mmproj P.gguf --hilos 4
```

Sin `--mmproj` pregunta **a ciegas**, sin enseñar la imagen, para saber qué preguntas se aciertan
de casualidad. Con los modelos de texto que ya usa SOIA salen 2 de 25 (Qwen3 1.7B) y 3 de 25
(Qwen3 4B) en la primera versión; las tres que se adivinaban se cambiaron y ahora no se acierta
ninguna de ellas. Queda «¿Cuál es el teléfono de la tienda?», que se acierta diciendo que no se ve:
mide si el modelo se inventa cosas, no si lee.

## Descartados sin medir

- **LFM3-VL** (Liquid AI) y **Gemma 3**: su licencia no es libre.
- **Gemma 4 E2B**: licencia válida, pero ocupa lo mismo que Qwen3.5 4B; queda de reserva.
- **Ministral 3 3B** y **Qwen3-VL 4B**: caben; quedan de reserva si los cuatro elegidos no bastan.
- **Clef Flash** (9B): no cabe en 8 GB.
