# Cómo contribuir a S.O.I.A.

Gracias por ayudar. Esta guía resume cómo trabajamos; el detalle está en los documentos
enlazados.

## Antes de empezar

- Si te acabas de unir al equipo, lee primero la guía de incorporación:
  **[ONBOARDING.md](ONBOARDING.md)** (qué es S.O.I.A., estado, primer día y por dónde empezar).
- Lee los **principios no negociables** de [CLAUDE.md](CLAUDE.md#principios-no-negociables):
  privacidad verificable, IA sin red, el modelo no ejecuta texto libre, todo cambio es
  reversible, IA desactivable y español por defecto. Un cambio que choque con ellos no entra.
- Mira qué está en curso y qué falta en [progress/roadmap.yml](progress/roadmap.yml)
  (o en la [página de progreso](https://maanuuvegascreator.github.io/soia/progreso/)).
- Para construir y probar necesitas `podman`, `just`, `shellcheck` y, para VMs, QEMU o
  VirtualBox (ver [README.md](README.md#probar-en-local)).

## Tu primera aportación: una herramienta para el asistente

Es lo más fácil para empezar: tres archivos cortos, sin instalar S.O.I.A. ni construir nada.
Paso a paso, con un ejemplo real: **[Crear una herramienta](docs/crear-una-herramienta.md)**.

## Flujo de trabajo

Cada persona del equipo tiene su rama (`manu`, `jorge`, `ramirazo`, `donovan`,
`alejandro`). Los cambios van de tu rama a `main` (integración) por pull request, y de
`main` a `produccion` (lo que se publica) en una promoción aprobada por Manu o Jorge.

Guía completa, con comandos: **[docs/ramas.md](docs/ramas.md)**.

## Convenciones

- **Idioma:** documentación, comentarios, mensajes al usuario y commits en español;
  identificadores de código en inglés.
- **Commits:** pequeños, en imperativo, con el área delante:
  `imagen: …`, `core: …`, `tools: …`, `ci: …`, `docs: …`, `progreso: …`.
- **Progreso:** al terminar una tarea, actualiza `progress/roadmap.yml` en el mismo commit
  (`hecho` solo si está comprobado). Nunca marques una fase como validada.
- **Red:** si algo nuevo se conecta a internet, añádelo a `docs/conexiones.md` y a
  `image/system_files/usr/share/soia/conexiones.list` (el CI comprueba que coinciden).
- **Dependencias:** ninguna nueva sin justificarla en el PR (licencia libre compatible con
  Apache-2.0, mantenida y sin telemetría).
- **Decisiones de diseño:** se registran en [docs/arquitectura.md](docs/arquitectura.md#decisiones).

Todas las convenciones: [CLAUDE.md](CLAUDE.md#convenciones).

## Antes de abrir un pull request

```bash
just check            # shellcheck, conexiones, ISO pública sin usuarios ni claves
just progress-check   # roadmap.yml válido
just build && just test   # si tocas la imagen
```

Rellena la plantilla del PR: qué cambia, por qué, cómo se ha probado y, si afecta a la
privacidad o a la reversibilidad, cómo se verifica.

## Seguridad

- **Nunca** subas contraseñas, claves privadas ni tokens, ni siquiera de prueba.
- Las vulnerabilidades se reportan en privado: pestaña *Security → Report a vulnerability*
  del repositorio, no en un issue público.

## Licencia

Al contribuir aceptas que tu aportación se publique bajo la licencia
[Apache-2.0](LICENSE) del proyecto.
