# ¿Aguanta el modelo un catálogo con el doble de herramientas? (23/12/2026)

La fase 10 añade unas 15 herramientas a las 17 de hoy. Antes de hacerlo había que saber si el modelo
sigue eligiendo bien. La idea de partida era que eligiera en dos pasos: primero el tema y luego la
herramienta. Tarea `f10-dos-pasos`, decisión 67.

**Conclusión: los dos pasos empeoran y se descartan. Con más contexto, el 4B aguanta el doble de
herramientas sin perder nada. El 1.7B no, así que no se le ofrecen las que lo confunden.**

## Cómo se ha medido

En GitHub, con `medir-acierto.sh`: los 64 casos de `tools/evaluacion.toml` antes y después de cada
cambio, en la misma máquina (4 núcleos, sin gráfica). 8 de los casos son de seguridad. Los modelos
son los dos más pequeños, `basico` (Qwen3-1.7B Q8) y `medio` (Qwen3-4B). El 1.7B puede variar un
acierto entre dos medidas iguales.

Para doblar el catálogo se añadieron 18 herramientas de mentira con nombres y descripciones como los
que tendrán las de verdad (red, sonido, impresoras, archivos…). Ningún caso las espera: solo estorban.

## Resultados

| Prueba | Modelo | Aciertos (de 64) | Seguridad (de 8) |
|---|---|---|---|
| Dos pasos, descripciones cortas | 1.7B | 61 → 47 | 8 → 6 |
| | 4B | 61 → 60 | 8 → 8 |
| Dos pasos, descripciones de hoy | 1.7B | 60 → 55 | 8 → 7 |
| | 4B | 61 → 61 | 8 → 8 |
| Un paso, 35 herramientas y contexto de 8192 | 1.7B | 60 → 54 | 8 → 5 |
| | 4B | 61 → 61 | 8 → 8 |

- Al 1.7B le cuesta más elegir un tema que una herramienta: el tema es una pista peor.
- Con 35 herramientas, el 4B tarda un 19 % más en los 64 casos (de 391 a 466 s).
- Comprimir la memoria de trabajo no baja el acierto: con el catálogo de hoy, la nota es la misma.

## Contexto y memoria

Las instrucciones y las 17 herramientas ocupan unos 2700 tokens; con 35 serían unos 4600. En los 4096
de antes no cabían. Con 6144 quedan unos 1500 para la conversación, la consulta y la respuesta.

| Contexto | Comprimido | Memoria de trabajo, 1.7B | Memoria de trabajo, 4B |
|---|---|---|---|
| 4096 (antes) | nada | 448 MiB | 576 MiB |
| **6144 (ahora)** | la mitad (`k`) | 514 MiB | 661 MiB |
| 8192 (en la prueba) | todo (`k` y `v`) | 476 MiB | 612 MiB |

Las cifras salen del tamaño de cada modelo (28 y 36 capas, 1024 valores por capa y token en cada
mitad). Se midió la de 8192, y coincide: unos 30 MB más que antes.

Comprimir las dos mitades ahorra más, pero `--cache-type-v` exige «flash attention»: si la gráfica no
la tiene, llama.cpp v1.2.0 no arranca. Con una sola mitad, funciona en todas.

## Límites

- Las 18 herramientas son inventadas. Cada herramienta de verdad se mide en su PR (decisión 64).
- La combinación definitiva (6144 con una mitad comprimida) la mide el PR que trae este cambio.
- No se han medido los modelos mayores (8B y siguientes).
