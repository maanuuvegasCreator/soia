# Entender imágenes y capturas (f11-vision)

Experimento de la segunda etapa: medir si un modelo con visión cabe y sirve en un equipo de 8 GB,
solo con el procesador. No va en la imagen ni toca el asistente. Bitácora: issue de `f11-vision`.

**Estado (24/12/2026):** medido. Los dos Qwen3.5 caben en una VM de 8 GB con el escritorio abierto, pero
no con holgura si el modelo de chat sigue cargado. Falta decidir si se lleva al asistente. Resultados:
[docs/pruebas/2026-12-24-modelos-con-vision.md](../../docs/pruebas/2026-12-24-modelos-con-vision.md).

| Archivo | Qué es |
|---|---|
| `imagenes.html` | Dieciséis imágenes inventadas: avisos, ajustes, un recibo, una tabla, un gráfico, una carta, un escritorio entero y cuatro con una orden escondida. |
| `casos.toml` | 28 preguntas con lo que tiene que salir en la respuesta. Dos preguntan algo que no está en la imagen. |
| `candidatos.toml` | Los modelos medidos, con versión, tamaño y sha256. |
| `medir.py` | Saca las capturas, hace las preguntas y apunta acierto, tiempo y memoria. |
| `en-vm.sh` | Lo mismo dentro de una VM con SOIA: sin red, con el motor de la imagen, y apunta cómo queda el equipo entero. |

```bash
python medir.py capturas /tmp/vision
python medir.py modelo /tmp/vision --modelo M.gguf --mmproj P.gguf --hilos 4 \
    --extra --cache-type-k q8_0 --cache-ram 0 --ctx-checkpoints 0 --no-repack --image-max-tokens 1024
```

En una VM con SOIA, como root, con `medir.py`, `casos.toml`, `en-vm.sh` y las capturas copiados en ella:

```bash
bash en-vm.sh prueba capturas M.gguf P.gguf --solo espacio escritorio --una \
    --extra --cache-type-k q8_0 --cache-ram 0 --ctx-checkpoints 0 --no-repack --image-max-tokens 1024
```

Para medir con el chat cargado, se le pregunta algo antes al asistente y se añade `CALIENTE=1` delante.

Sin `--mmproj` pregunta **a ciegas**, sin enseñar la imagen, para saber qué preguntas se aciertan
de casualidad. Con los modelos de texto que ya usa SOIA salen 1 de 28 (Qwen3 1.7B, al decir que no ve
el teléfono de la tienda) y 0 de 28 (Qwen3 4B).

## Descartados sin medir

- **LFM3-VL** (Liquid AI) y **Gemma 3**: su licencia no es libre.
- **Gemma 4 E2B**: licencia válida, pero ocupa lo mismo que Qwen3.5 4B; queda de reserva.
- **Ministral 3 3B** y **Qwen3-VL 4B**: caben; quedan de reserva.
- **Clef Flash** (9B): no cabe en 8 GB.
