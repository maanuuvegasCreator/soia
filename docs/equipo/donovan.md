# Donovan: tu trabajo en S.O.I.A.

**Rama:** `donovan` · **Especialidad:** agente: daemon, formato de herramientas, permisos y deshacer ·
**Fecha:** 17/12/2026 · Reparto completo: [README.md](README.md)

## Tu misión en una frase

Construir el cerebro del asistente: el modelo solo puede elegir una herramienta de un
catálogo cerrado, y tú te aseguras de que se valide, se pida permiso, se pueda deshacer y
**nunca** se ejecute texto inventado por el modelo.

## Antes de empezar

```bash
git fetch origin
git switch donovan          # la primera vez: git switch -c donovan origin/donovan
git merge origin/main
```

Lee [ONBOARDING.md](../../ONBOARDING.md) (sobre todo el *Frente C*),
[core/README.md](../../core/README.md) y [tools/README.md](../../tools/README.md).
Puedes trabajar en cualquier Linux con Python, contra un `llama-server` local, **sin
construir la imagen**.

## Tus tareas

| Orden | Tarea | Qué es | Está hecha cuando… | Suplente |
|---|---|---|---|---|
| 1 | `f3-formato-herramientas` | Cómo se define una herramienta y cómo se restringe la salida del modelo | Hay formato, una herramienta de ejemplo y la conversión del catálogo a la gramática o JSON Schema; con pruebas | Alejandro |
| 2 | `f3-daemon-agente` | El proceso del agente en `core/` | Recibe la petición, pregunta al modelo por socket Unix, valida la respuesta y llama al ejecutor; una prueba demuestra que no usa red | Ramirazo |
| 3 | `f3-herramienta-hardware` | Herramienta de solo lectura: el equipo | Funciona con el detector de Jorge; con pruebas | Jorge |
| 4 | `f3-herramienta-rendimiento` | Herramienta de solo lectura: CPU y memoria | Dice qué consume más; con pruebas | Jorge |
| 5 | `f3-herramienta-disco` | Herramienta de solo lectura: espacio en disco | Dice qué ocupa más; con pruebas | Alejandro |
| 6 | `f3-caso-lento` | «¿Por qué va lento?» de principio a fin | Desde el chat se obtiene una respuesta útil usando las 3 herramientas. **Cierra la fase 3.** | Manu |
| 7 | `f4-motor-permisos` | Qué puede hacer cada herramienta y cuándo pide confirmación | Cada herramienta declara su permiso y el motor lo hace cumplir; con pruebas de que se rechaza lo no permitido | Alejandro |
| 8 | `f4-plan-apply-undo` | El ciclo que hace reversible todo cambio | Toda herramienta que cambia algo pasa por plan → confirmar → apply y se puede deshacer; con prueba de deshacer | Alejandro |
| 9 | `f4-memoria-preferencias` | Que la IA recuerde las preferencias del usuario | Guarda en local lo que aprende («prefiere modo oscuro»), lo usa en cada conversación y el usuario lo ve, corrige y borra con un clic | Alejandro |

### Detalle

- **Primer paso recomendado:** el esqueleto de `core/`, con un paquete Python con
  `pyproject.toml`, `ruff`, `mypy --strict` y `pytest`, igual que `progress/`.
- **`f3-formato-herramientas`:**
  - Cada herramienta es un `manifest.toml` (nombre, descripción en español, esquema de
    argumentos, permiso, si es reversible y cómo), un `tool.py` (`plan()`, `apply()`,
    `undo()`) y sus pruebas, **incluida la del deshacer**.
  - El catálogo se convierte en la gramática (GBNF o JSON Schema de llama.cpp) que limita
    lo que el modelo puede contestar.
  - Propón el formato y los niveles de permiso en [arquitectura.md](../arquitectura.md)
    antes de programar.
- **`f3-daemon-agente`:** `core/` **no** puede importar librerías de red (`requests`,
  `httpx`, `urllib.request`, `socket` para salir fuera…). Habla con llama.cpp solo por socket
  Unix. Pon una prueba que lo verifique. El servicio del agente también va sin red
  (principio 2).
- **Fase 4:** el ejecutor guarda lo necesario para deshacer **antes** de actuar (principio 4)
  usando la instantánea de Jorge (`f4-snapshot`). Prohibido para siempre: herramientas para
  `bootc switch`/`rebase` o para tocar `policy.json` o las claves de firma
  ([CLAUDE.md](../../CLAUDE.md#seguridad-reglas-que-no-se-negocian)).

- **`f4-memoria-preferencias`** (objetivo de personalización, decisión 33): la memoria vive en
  la carpeta del usuario, sin red, y se muestra entera. El agente la incluye en el contexto
  del modelo; nunca se usa para ejecutar nada fuera del catálogo. Borrarla deja la IA como
  nueva. Alejandro la mostrará en la interfaz.

## Con quién te coordinas

- **Ramirazo:** el socket y el formato con llama.cpp.
- **Jorge:** el detector y las instantáneas.
- **Alejandro:** construye herramientas con tu formato y la interfaz que usa tu daemon.
  Acordad pronto la API entre interfaz y agente.

## Tu progreso y tu IA

- **La página de progreso** (<https://maanuuvegascreator.github.io/soia/progreso/>) tiene tu ficha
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
