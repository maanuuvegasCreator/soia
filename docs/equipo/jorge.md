# Jorge: tu trabajo en S.O.I.A.

**Rama:** `jorge` · **Especialidad:** hardware: prueba real, detector, instantáneas y optimización ·
**Fecha:** 17/12/2026 · Reparto completo: [README.md](README.md)

## Tu misión en una frase

Que SOIA funcione bien en equipos reales: lo pruebas en hardware de verdad, enseñas al
sistema a reconocer el equipo y lo ajustas para que vaya rápido incluso en un PC antiguo.

## Antes de empezar

```bash
git fetch origin
git switch jorge            # la primera vez: git switch -c jorge origin/jorge
git merge origin/main
```


## Tus tareas

| Orden | Tarea | Qué es | Está hecha cuando… | Suplente |
|---|---|---|---|---|
| 1 | `f1-prueba-hardware-real` | Instalar SOIA en un PC real | Pasa la guía [hardware-real.md](../pruebas/hardware-real.md) y su informe está en `docs/pruebas/`. **Es lo único que falta de la fase 1.** | Manu |
| 2 | (sin tarea) | Por qué `toolbox create` congela la VM de pruebas | Sabes si pasa también en hardware real (punto H.13) y, si es nuestro, hay una corrección o una *issue* | Ramirazo |
| 3 | `f2-detector-hardware` | Saber qué CPU, RAM, GPU y VRAM tiene el equipo | Hay un comando o módulo que devuelve esos datos en JSON, con pruebas, sin números de serie | Ramirazo |
| 4 | `f4-snapshot` | Instantánea antes de cada cambio del agente | Antes de que una herramienta cambie algo se guarda el estado y se puede restaurar; con prueba de que se restaura | Donovan |
| 5 | `f5-perfiles` | Perfiles por tipo de equipo (antiguo, portátil, sobremesa…) | Cada perfil está definido a partir del detector y se aplica solo | Ramirazo |
| 6 | `f5-zram` | Ajustar la memoria comprimida | zram está ajustado por perfil y medido | Ramirazo |
| 7 | `f5-drivers-gpu` | Drivers de GPU | Cada GPU detectada tiene su driver (o se explica por qué no) y la aceleración de la IA funciona | Ramirazo |
| 8 | `f5-modos` | Modo juego y modo batería | Se pueden activar y desactivar, y se nota en las mediciones | Alejandro |
| 9 | `f5-medicion-pc-antiguo` | Medir antes y después en un PC antiguo real | Hay un informe con arranque, memoria libre, respuesta de la IA y batería | Manu |

### Detalle

- **`f1-prueba-hardware-real`:** la ISO es la de la
  [página de descarga](https://github.com/maanuuvegasCreator/soia/releases/latest): va en
  trozos y se unen con la orden que trae la página. Grábala con Fedora Media Writer o con Rufus en **modo Imagen
  DD**, que **borra el USB entero**. En el equipo ejecuta `soia-informe-hardware` y adjunta
  `~/informe-hardware-soia.txt`. Cuando esté hecha, márcala `hecho` y avisa a Manu para
  validar la fase 1.
- **`f2-detector-hardware`:** parte de [soia-informe-hardware](../../image/system_files/usr/bin/soia-informe-hardware),
  que ya recoge CPU (con AVX/AVX2/AVX-512), memoria, GPU y VRAM. Hace falta una salida que
  lean otros programas (JSON). La usarán el selector de modelo (Ramirazo), los perfiles y la
  herramienta de hardware (Donovan). Pon el formato en [arquitectura.md](../arquitectura.md).
- **`f4-snapshot`:** propón primero cómo hacerlo en un PR a la arquitectura. El sistema es
  atómico (`/usr` de solo lectura) y lo que cambian las herramientas está en `/etc`, `/var` y
  la carpeta del usuario (btrfs). Opciones: instantánea btrfs o copia de lo que la herramienta
  va a tocar. Donovan lo usará en `f4-plan-apply-undo`.
- **Fase 5:** Fedora ya trae zram (`zram-generator`) y `tuned` activos; la tarea es
  **ajustarlos y medir**, no instalarlos. Para NVIDIA, Universal Blue tiene variantes con el
  driver: propón cómo encajarlo. Mide siempre antes y después, y guarda las mediciones en
  `docs/pruebas/`.

## Además te toca

- Eres **suplente de Manu**: revisas PR, promocionas a `produccion` y validas fases (solo
  vosotros dos podéis).

## Con quién te coordinas

- **Ramirazo:** el detector decide qué modelo cabe en cada equipo.
- **Donovan:** las instantáneas son la base del deshacer.
- **Manu:** el resultado de la prueba real y la validación de la fase 1.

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
