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
| `soia_core/models.py` | Selector de modelo (`f2-selector-modelo`): con el detector, el mayor nivel de `/usr/share/soia/modelos.toml` que cabe (VRAM dedicada, o la mitad de la RAM), con espacio en disco; el 14B solo con GPU. |
| `soia_core/speech_text.py` | Texto para la voz (`f6-voz-salida`): pasa a palabras en español cifras (enteros, decimales, millares, «un/una»), unidades, horas, fechas, versiones y siglas, y quita Markdown, enlaces, rutas y emojis. Solo transforma texto. |
| `soia_core/voice.py` | Voz de salida (`f6-voz-salida`, decisión 46): catálogo `/usr/share/soia/voz.toml` y selector de nivel (el chat tiene prioridad en la VRAM), cliente del servicio de voz por socket Unix (`/run/soia-ia/voz.sock`, audio en *stream*) y reproducción con `pw-play` (argumentos fijos, sin shell). |
| `soia_core/listen.py` | Voz de entrada (`f6-voz-entrada`, decisión 47): catálogo `/usr/share/soia/escucha.toml` y selector de nivel (en la VRAM van antes el chat y la voz), grabación del micrófono con `pw-record` (argumentos fijos, sin shell) solo mientras corre `soia-escuchar`, detector de voz que para al callarse y cliente del servicio de escucha por socket Unix (`/run/soia-ia/escucha.sock`). El audio no toca el disco. |
| `soia_core/evaluation.py` | Prueba de elección de herramientas: pasa los casos de `tools/evaluacion.toml` contra el modelo real, igual que pregunta el agente pero sin ejecutar nada, da la nota y compara la de antes y la de después de un cambio (`compare`, decisión 64). |
| `soia_core/llm.py`, `agent.py`, `daemon.py` | Daemon del agente (`f3-daemon-agente`): motor por socket Unix, ciclo con salida restringida y socket de la sesión para la interfaz. |
| `soia_core/text_help.py` | Ayuda con un texto seleccionado (`f11-texto`, decisión 77): resumir, corregir, traducir o explicar. Sin herramientas a la vista del modelo y sin guardar nada; párrafo a párrafo cuando el resultado puede ocupar el sitio del texto. |
| `python -m soia_core` | `comprobar`, `esquema`, `hardware`, `modelo`, `voz`, `decir`, `escucha`, `escuchar`, `evaluar`, `comparar`, `agente` y `preguntar` (`decir` y `escuchar` son lo que ejecutan `/usr/bin/soia-decir` y `/usr/bin/soia-escuchar`). |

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
