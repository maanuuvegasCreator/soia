# Roadmap de S.O.I.A.

Cada fase tiene criterios de salida comprobables. No se empieza una fase con la anterior a medias.

## Fase 0 — Cimientos ✔

- Estructura del repo, CLAUDE.md, licencia Apache-2.0.
- Imagen mínima derivada de Kinoite que solo cambia el nombre del sistema a "SOIA".
- CI que construye la imagen en cada push y la publica en GHCR desde `main`.

## Fase 1 — Imagen base endurecida y distribuible (en curso)

Hecho en el repositorio (pendiente de validar en CI y en VM):

- Firma obligatoria con cosign y política de verificación en el sistema ([firma.md](firma.md)).
- countme desactivado; inventario de conexiones ([conexiones.md](conexiones.md)) y
  `soia-privacy-check`.
- Versión propia en os-release, fondo de pantalla provisional, español y teclado `es` por defecto.
- Valores por defecto de KDE para quien viene de Windows.
- LibreOffice y VLC (Flatpak) en el primer arranque ([apps.md](apps.md)).
- ISO pública como artefacto de CI, que obliga a crear el usuario al instalar.
- Lista de comprobación para VirtualBox ([pruebas-virtualbox.md](pruebas-virtualbox.md)).

Pendiente:

- Decidir sobre la comprobación de conectividad de NetworkManager, la unificación de los
  mecanismos de actualización y las consultas a LVFS (ver [arquitectura.md](arquitectura.md)).
- Prueba automática de "silencio de red": arrancar la VM en CI y ejecutar
  `soia-privacy-check` sin elementos en rojo.
- Verificar en CI la firma de la imagen base de ublue antes de construir.
- Rechunking (chunkah) para actualizaciones más pequeñas.
- Migrar de bootc-image-builder (en desuso) a `osbuild/image-builder`, cuyo tipo
  `anaconda-iso` también está marcado para desaparecer.
- Decidir sobre Firefox (ver [apps.md](apps.md)).

**Criterio de salida**: todas las casillas de [pruebas-virtualbox.md](pruebas-virtualbox.md)
en verde por Manu y Jorge; `soia-privacy-check` sin rojos en una instalación limpia.

**Salto de versión de Fedora** (p. ej. 45 → 46): cambiar `BASE_TAG` en `image/Containerfile`
en una rama, pasar la lista de VirtualBox completa y solo entonces fusionar a `main`.

## Fase 2 — Runtime de IA local

- llama.cpp (`llama-server`) empaquetado en la imagen como servicio aislado sin red.
- Decidir cómo se distribuyen los modelos Qwen (dentro de la imagen o artefacto firmado aparte).
- Detección de hardware y elección de modelo/cuantización.
- Interruptor para desactivar la IA por completo.

**Criterio de salida**: `systemd-analyze security` del servicio en verde; prueba que demuestra
que el proceso no puede abrir conexiones de red; respuesta del modelo en español en VM.

## Fase 3 — Agente y herramientas de solo lectura

- `core/`: agente con salida restringida a llamadas de herramientas válidas.
- Formato de manifiesto de herramientas y ejecutor.
- Primeras herramientas `leer` (estado del disco, actualizaciones pendientes, información del equipo).

**Criterio de salida**: batería de pruebas de prompts maliciosos/ambiguos que no consiguen
ejecutar nada fuera del catálogo.

## Fase 4 — Herramientas con cambios y rollback

- Herramientas `usuario` y `sistema` con `undo()` probado.
- Historial de acciones con "deshacer" desde la interfaz.

**Criterio de salida**: cada herramienta tiene prueba automática de aplicar → deshacer →
estado idéntico al inicial.

## Fase 5 — Integración en KDE

- Plasmoide / KRunner, confirmaciones, historial visible, interruptor de IA.

## Fase 6 — Beta pública

- Documentación de usuario, proceso de publicación, canal estable/pruebas.
