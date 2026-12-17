# core/ — agente SOIA

Vacío por ahora: el agente empieza en la fase 3. Aquí vivirá el agente en Python que:

1. Recibe la petición del usuario (desde la interfaz de KDE).
2. Pregunta al modelo local (llama.cpp, por socket Unix, sin red) qué herramienta usar.
3. Valida la llamada contra el manifiesto de la herramienta (esquema de argumentos y permisos).
4. Pide confirmación al usuario cuando el permiso lo exige.
5. Ejecuta la herramienta a través del ejecutor, que guarda el punto de restauración antes de actuar.
6. Registra la acción en un historial local que permite deshacerla.

Reglas que aplican desde el primer commit (ver [CLAUDE.md](../CLAUDE.md)):

- El agente **nunca** ejecuta texto generado por el modelo como código o comando.
- Sin librerías de red; el servicio corre con `PrivateNetwork=yes`.
- Python tipado, `ruff` + `mypy --strict` + `pytest`.

Diseño propuesto: [docs/arquitectura.md](../docs/arquitectura.md).
