# Manu: tu trabajo en S.O.I.A.

**Rama:** `manu` · **Especialidad:** producto, decisiones, pruebas de cada fase y beta pública ·
**Fecha:** 17/12/2026 · Reparto completo: [README.md](README.md)

## Tu misión en una frase

Que el equipo sepa siempre qué hacer y por qué: decides lo que está abierto, compruebas que
cada fase funciona de verdad antes de darla por buena y preparas la llegada de los primeros
usuarios.

## Antes de empezar

```bash
git fetch origin
git switch manu
git merge origin/main
```

Revisa [ONBOARDING.md](../../ONBOARDING.md) y [docs/ramas.md](../ramas.md) para tenerlos
frescos: son lo que leerá el resto del equipo el primer día.

## Tus tareas

| Orden | Tarea | Qué es | Está hecha cuando… | Suplente |
|---|---|---|---|---|
| 1 | (decisiones) | Decidir lo que está abierto (ver abajo) | Cada decisión está en [arquitectura.md](../arquitectura.md) | Jorge |
| 2 | `f7-docs-usuarios` | Documentación para usuarios, en español y sin jerga | Hay una guía de instalación y de primeros pasos publicada, probada por alguien que no es del equipo | Alejandro |
| 3 | `f7-web-publica` | Web pública del proyecto | Está publicada, explica qué es SOIA y enlaza la ISO de `produccion` y la página de progreso | Alejandro |
| 4 | `f2-prueba-sin-internet` | La prueba que cierra la fase 2 | La IA responde con el equipo sin red y se demuestra que sus servicios no tienen red | Jorge |
| 5 | `f7-comunidad` | Canal de comunidad | Existe, con normas y enlazado desde la web | Jorge |
| 6 | `f7-primeros-usuarios` | Primeros 100 usuarios | 100 instalaciones reales con un canal para que nos cuenten fallos (sin telemetría) | Jorge |

### Decisiones que tienes que tomar (los responsables te las proponen en un PR)

| Decisión | Quién la propone | Cuándo hace falta |
|---|---|---|
| Aviso de primer inicio de Firefox: activar `SkipTermsOfUse` o no ([informe](../pruebas/2026-12-17-cierre-fase1.md), sección 4) | Tú (ya está analizada) | Antes de la próxima promoción |
| ¿Los modelos van dentro de la imagen o como artefacto aparte firmado? | Ramirazo | Antes de `f2-descargador-modelos` |
| ¿llama.cpp del paquete de Fedora o compilado por nosotros? | Ramirazo | Al empezar `f2-llamacpp-servicio` |
| Tecnología de la interfaz: aplicación Qt/QML, plasmoide o KRunner | Alejandro | Antes de `f2-app-chat` |
| Niveles de permiso de las herramientas y formato del catálogo | Donovan | Antes de `f3-formato-herramientas` |
| Cómo se hacen las instantáneas antes de cada cambio | Jorge | Antes de `f4-snapshot` |

### Detalle

- **`f2-prueba-sin-internet`:** escribe la lista de comprobación como
  [pruebas-virtualbox.md](../pruebas-virtualbox.md). Que la IA conteste con el cable quitado,
  que `systemd-analyze security` y `ss` demuestren que llama.cpp y el agente no tienen red, y
  una captura de tráfico de 30 minutos con la IA en uso.
- **Fase 7:** la web puede salir del mismo GitHub Pages que la página de progreso o ir
  aparte. La documentación de usuarios crece con cada fase, así que empieza ya por la
  instalación (la fase 1 ya está). Nada de analíticas en la web: misma regla de privacidad
  que el sistema.
- **Canal de comunidad y primeros usuarios:** elige herramientas sin rastreo. La forma de
  recoger fallos tiene que ser voluntaria y manual, nunca automática (principio 1).

## Además te toca

- **Revisar PR** del equipo, sobre todo los que tocan privacidad, red, firma o
  reversibilidad.
- **Promocionar** `main` → `produccion` cuando haya algo probado que merezca llegar a los
  usuarios ([ramas.md](../ramas.md#promoción-a-produccion)).
- **Validar fases** a mano en `roadmap.yml` cuando estén al 100 % y probadas. Ninguna IA lo
  hace. Fase 1: falta solo `f1-prueba-hardware-real` (Jorge).
- **Coordinar:** si alguien se atasca o termina, recoloca tareas según el reparto (cada una
  tiene suplente).

## Con quién te coordinas

- **Jorge:** es tu suplente en todo y el otro que valida y promociona.
- **Todos:** te traen sus propuestas de decisión.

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
