# Ramirazo: tu trabajo en S.O.I.A.

**Rama:** `ramirazo` · **Especialidad:** motor de IA: llama.cpp, modelos, voz e interruptor ·
**Fecha:** 17/12/2026 · Reparto completo: [README.md](README.md)

## Tu misión en una frase

Que el modelo de IA funcione dentro del equipo, sin red, con el tamaño adecuado para cada
ordenador, y que se pueda apagar del todo.

## Antes de empezar

```bash
git fetch origin
git switch ramirazo         # la primera vez: git switch -c ramirazo origin/ramirazo
git merge origin/main
```

Lee [ONBOARDING.md](../../ONBOARDING.md) (sobre todo el *Frente B*).

## Tus tareas

| Orden | Tarea | Qué es | Está hecha cuando… | Suplente |
|---|---|---|---|---|
| 1 | `f2-llamacpp-servicio` | llama.cpp como servicio del sistema **sin red** | El servicio arranca en la imagen y una prueba automática demuestra que no tiene red | Jorge |
| 2 | `f2-selector-modelo` | Elegir el modelo según el equipo | Con los datos del detector se elige un nivel de modelo; con pruebas para cada nivel | Jorge |
| 3 | `f2-descargador-modelos` | Instalar modelos verificando su hash | Un modelo con el hash mal no se instala; documentado en [conexiones.md](../conexiones.md) | Jorge |
| 4 | `f2-carga-bajo-demanda` | Que el modelo no ocupe memoria si no se usa | Se carga al pedirle algo y se descarga tras un tiempo sin uso, medido | Alejandro |
| 5 | `f4-interruptor-ia` | Apagar la IA por completo | Con un solo interruptor todos los servicios de IA se paran y no consumen nada; el sistema sigue igual | Alejandro |
| 6 | `f6-voz-entrada` | Hablarle al asistente | La voz se transcribe en el equipo, sin red | Alejandro |
| 7 | `f6-voz-salida` | Que el asistente hable | El texto se lee en voz alta en el equipo, sin red | Alejandro |
| 8 | `f6-lora-local` | Reentrenamiento ligero (LoRA) local y opcional (experimento) | En equipos con GPU potente, ajusta una capa LoRA con las conversaciones del usuario, sin red; pasa las pruebas de uso de herramientas antes y después; borrarla devuelve el modelo original | Jorge |

### Detalle

- **`f2-llamacpp-servicio`** (lo primero: desbloquea a medio equipo):
  - Una unidad systemd para `llama-server` con `PrivateNetwork=yes`, `IPAddressDeny=any`,
    `RestrictAddressFamilies=AF_UNIX`, `DynamicUser=yes`, `ProtectHome=yes` y
    `ProtectSystem=strict`.
  - El agente habla con él **por socket Unix** (principio 2). Comprueba si `llama-server`
    admite escuchar en un socket Unix; si no, propón la alternativa en
    [arquitectura.md](../arquitectura.md) antes de programar.
  - **Decidido (decisión 34):** llama.cpp se **compila** en la construcción de la imagen, en
    una versión fijada y verificada, con **Vulkan** y CPU (no el paquete de Fedora).
  - **Dónde se toca:** un script nuevo `image/build_files/NN-ia.sh`, la unidad en
    `image/system_files/usr/lib/systemd/system/` y una comprobación en
    `image/tests/smoke.sh` (más `systemd-analyze security`).
- **`f2-selector-modelo`:** niveles de modelo Qwen en formato GGUF según la RAM, la VRAM y la
  CPU (AVX2 o AVX-512) que da el detector de Jorge.
- **`f2-descargador-modelos`:** **decidido (decisión 35):** cada nivel de modelo es un
  **artefacto OCI firmado** en GHCR, y la política de firmas exige nuestra firma. Lo descarga el sistema, **nunca el agente**
  (principio 2), y cualquier conexión nueva va a `conexiones.md` y `conexiones.list`.
- **`f4-interruptor-ia`:** principio 5. Una opción es un `soia-ia.target` que agrupe todos los
  servicios de IA; con la IA apagada, el sistema es un Fedora KDE normal.
- **Voz:** el mismo patrón que llama.cpp (servicio sin red, modelos verificados).
  Candidatos: whisper.cpp para la entrada y Piper para la salida. Propón la elección en la
  arquitectura y justifica la licencia.

- **`f6-lora-local`** (objetivo de personalización, decisión 33): es la última capa, después de
  la memoria de preferencias y de la búsqueda en documentos. Solo en equipos que puedan
  (lo dice el detector de Jorge), siempre opcional y con permiso del usuario. Imprescindible:
  pruebas automáticas de que el modelo sigue eligiendo bien las herramientas; si empeora, no
  se activa.

## Con quién te coordinas

- **Jorge:** su detector alimenta tu selector.
- **Donovan:** el agente habla con tu servicio. Acordad pronto el socket y el formato.
- **Alejandro:** el chat es el primer cliente de tu servicio, y la carga bajo demanda afecta
  a lo que ve el usuario.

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
