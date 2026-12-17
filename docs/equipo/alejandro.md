# Alejandro: tu trabajo en S.O.I.A.

**Rama:** `alejandro` · **Especialidad:** interfaz y herramientas de usuario: chat, historial, acciones y extras ·
**Fecha:** 17/12/2026 · Reparto completo: [README.md](README.md)

## Tu misión en una frase

Que el asistente se pueda usar: la ventana donde se habla con la IA, el historial de lo que
ha hecho con su botón de deshacer, y las primeras herramientas que cambian el equipo
(apariencia, energía, instalar aplicaciones).

## Antes de empezar

```bash
git fetch origin
git switch alejandro        # la primera vez: git switch -c alejandro origin/alejandro
git merge origin/main
```

Lee [ONBOARDING.md](../../ONBOARDING.md) y [tools/README.md](../../tools/README.md).

## Tus tareas

| Orden | Tarea | Qué es | Está hecha cuando… | Suplente |
|---|---|---|---|---|
| 1 | `f2-app-chat` | La aplicación de chat | Se habla con el modelo local desde una app integrada en KDE, en español | Donovan |
| 2 | `f4-herramienta-apariencia` | Cambiar tema, fondo, tamaño de letra… | Herramienta con el formato de Donovan, reversible y con prueba de deshacer | Donovan |
| 3 | `f4-herramienta-energia` | Ajustes de energía y suspensión | Igual: reversible y con prueba de deshacer | Jorge |
| 4 | `f4-historial` | Historial de acciones visible | El usuario ve qué ha hecho el asistente y lo deshace con un clic | Donovan |
| 5 | `f4-flatpak` | Instalar aplicaciones Flatpak | Instala con confirmación y se deshace desinstalando; documentado en [conexiones.md](../conexiones.md) | Donovan |
| 6 | `f6-busqueda-semantica` | Buscar documentos por significado, en local | Se indexan y buscan archivos del usuario sin que nada salga del equipo | Ramirazo |
| 7 | `f6-automatizaciones` | Rutinas («cada viernes, limpia descargas») | Se crean y ejecutan con las mismas herramientas, permisos y deshacer | Donovan |
| 8 | `f6-sugerencias-uso` | Sugerencias aprendidas del uso («los viernes sueles limpiar Descargas, ¿lo hago?») | Aprende en local del historial, propone sin actuar solo y el usuario puede desactivarlo y borrarlo | Donovan |

### Detalle

- **Lo primero, la decisión de la interfaz:** propón en
  [arquitectura.md](../arquitectura.md) si el chat es una aplicación Qt/QML, un plasmoide o
  KRunner (o una combinación), y por qué. Lo decide Manu.
- **`f2-app-chat`:**
  - Puedes empezar ya contra un `llama-server` local. Cuando estén listos, la app pasa a
    hablar con el servicio de Ramirazo y con el agente de Donovan.
  - La interfaz **no** tiene red y **no** ejecuta nada: solo muestra, pide confirmación y
    envía peticiones al agente.
  - Español por defecto, con textos traducibles (gettext).
- **Herramientas de la fase 4:** usa el formato de Donovan (`manifest.toml` + `tool.py` con
  `plan()`, `apply()`, `undo()` + pruebas, incluida la del deshacer). Hasta que esté, puedes
  prototipar la lógica de cada cambio con comandos de KDE (`plasma-apply-colorscheme`,
  `kwriteconfig6`…).
- **`f4-flatpak`:** instalar una aplicación conecta con Flathub. Esa conexión la hace el
  ejecutor del sistema, **no** el agente ni el modelo, y se documenta en
  `conexiones.md` y `conexiones.list`.
- **Búsqueda semántica:** los embeddings se calculan en local con el servicio de IA de
  Ramirazo. El índice vive en la carpeta del usuario y se puede borrar entero.

- **`f6-sugerencias-uso`** (objetivo de personalización, decisión 33): se calcula en local a
  partir del historial de acciones; el asistente **propone** y el usuario decide. Se puede
  apagar y borrar lo aprendido. Muestra también la memoria de preferencias de Donovan.

## Con quién te coordinas

- **Donovan:** la API entre interfaz y agente, y el formato de herramientas.
- **Ramirazo:** el servicio de llama.cpp y la carga bajo demanda (lo que ve el usuario
  mientras el modelo se carga).
- **Manu:** la decisión de interfaz y los textos para usuarios.

## Tu progreso y tu IA

- **La página de progreso** (<https://maanuuvegascreator.github.io/soia/>) tiene tu ficha
  con tu porcentaje, lo que puedes empezar ya, lo bloqueado y a qué espera. Cuenta también
  lo que llevas en tu rama aunque no esté integrado, y se actualiza sola en cada push.
- **Si trabajas con una IA** (Claude Code, Cursor, Copilot…), sigue el protocolo de
  [AGENTS.md](../../AGENTS.md): al empezar, `just equipo <TuNombre>` y `just buzon <tunombre>`;
  antes de una tarea, su *issue* (es la bitácora compartida); al terminar, el relevo en la
  issue. Así ninguna IA repite lo que ya ha hecho otra.

## Cómo marcar el progreso

Al terminar una tarea, ponla en `estado: hecho` con `fecha` en
[roadmap.yml](../../progress/roadmap.yml) en el mismo commit, ejecuta `just progress-check`
y abre el PR a `main`. Si está escrita pero sin probar, va como `en_curso` con una `nota`.
