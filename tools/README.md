# tools/ — catálogo de herramientas del agente

Vacío por ahora: las primeras herramientas llegan en la fase 3. Cada herramienta será un directorio con:

| Archivo | Contenido |
|---|---|
| `manifest.toml` | Nombre, descripción (en español, es lo que ve el modelo), esquema de argumentos, permiso requerido, si cambia el sistema y cómo se deshace. |
| `tool.py` | Implementación: `plan()` (qué va a hacer, sin efectos), `apply()`, `undo()`. |
| `test_tool.py` | Pruebas, incluida la de `undo()`. |

Niveles de permiso previstos (por decidir en la fase 3):

- `leer` — solo consulta (p. ej. espacio en disco, estado de actualizaciones). Sin confirmación.
- `usuario` — cambia la configuración del usuario (p. ej. tema, fondo). Reversible, confirmación ligera.
- `sistema` — cambia el sistema (p. ej. instalar un Flatpak, programar una actualización).
  Siempre con confirmación explícita y punto de restauración.

Lo que **no** entra en el catálogo: herramientas genéricas tipo "ejecutar comando",
"ejecutar script", "editar archivo arbitrario" o cualquier cosa sin `undo()`.
