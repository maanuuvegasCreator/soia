<!--
Destino del PR (docs/ramas.md):
  - Desde tu rama personal → base `main`.
  - Promoción `main` → `produccion`: título "Promoción a producción: AAAA-MM-DD", etiqueta
    "promoción", CI en verde; la deciden Manu o Jorge. Publica la imagen para todos los usuarios.
  - Urgencia `hotfix/<tema>` → `produccion`: etiqueta "hotfix"; después llévalo a main.
-->

## Qué cambia

<!-- Una o dos frases. Enlaza la tarea de progress/roadmap.yml (id: fN-…). -->

## Por qué

## Cómo se ha probado

<!-- Comandos ejecutados, VM usada, capturas. "No probado" también es una respuesta válida. -->

## Privacidad y reversibilidad

<!-- ¿Algo nuevo sale a la red? ¿Se puede deshacer? ¿Cómo se verifica? Si no aplica, dilo. -->

## Comprobaciones

- [ ] `just check` pasa.
- [ ] `just build && just test` pasan (si cambia la imagen).
- [ ] `progress/roadmap.yml` está actualizado y `just progress-check` pasa.
- [ ] Si algo nuevo se conecta a la red: `docs/conexiones.md` y `conexiones.list` actualizados.
- [ ] Sin contraseñas, claves ni tokens en el diff.
- [ ] Si es una decisión de diseño: registrada en `docs/arquitectura.md`.
