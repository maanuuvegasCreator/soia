# core/ — agente SOIA

El agente en Python que convierte una petición del usuario en una llamada **validada** a una
herramienta del catálogo cerrado ([tools/](../tools/README.md)). Sin dependencias: solo la
biblioteca estándar del Python de la imagen.

## Qué hay ya (fase 3)

| Módulo | Qué hace |
|---|---|
| `soia_core/manifest.py` | El `manifest.toml` de una herramienta: niveles de permiso, argumentos tipados, reversibilidad. Valida los argumentos y los convierte a JSON Schema. |
| `soia_core/tool.py` | La interfaz `plan()` / `apply()` / `undo()` y la comprobación de que lo que cambia algo sabe deshacerse. |
| `soia_core/catalog.py` | Carga el catálogo, rechaza lo prohibido (cambiar el origen del sistema o las firmas, ejecutar texto), genera el **JSON Schema que restringe al modelo** y lee su respuesta como datos (`parse_call`). |
| `soia_core/hardware.py` | Detector de hardware (`f2-detector-hardware`): CPU y sus extensiones (AVX2, AVX-512), RAM, GPUs (fabricante, integrada o dedicada, VRAM si el controlador la publica), disco libre y si es portátil. Solo lee `/proc` y `/sys`; sin números de serie, MAC ni nombres. |
| `python -m soia_core` | `comprobar` (valida `tools/`), `esquema` (el JSON Schema para llama.cpp) y `hardware` (el detector, en JSON). |

## Qué falta (siguientes tareas)

1. **`f3-daemon-agente`:** el proceso del agente: recibe la petición, pregunta al modelo
   por socket Unix con el JSON Schema del catálogo, valida con `parse_call` y pasa la
   llamada al ejecutor. Servicio sin red, empaquetado en la imagen.
2. **`f4-motor-permisos` y `f4-plan-apply-undo`:** el ejecutor: confirmación según el
   permiso, punto de restauración, historial y deshacer.

## Reglas (CLAUDE.md)

- El agente **nunca** ejecuta texto generado por el modelo: la respuesta se lee como JSON y
  se valida contra el manifiesto; si no encaja, no se ejecuta nada.
- Sin librerías de red (lo impiden `ruff` y una prueba); el servicio irá con
  `PrivateNetwork=yes`.
- Python tipado, `ruff` + `mypy --strict` + `pytest`: `just core-test`.
