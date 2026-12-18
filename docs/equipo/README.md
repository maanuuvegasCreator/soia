# Reparto del trabajo de S.O.I.A.

**Fecha:** 17 de diciembre de 2026 · **Fuente de las tareas:** [progress/roadmap.yml](../../progress/roadmap.yml)

Este documento reparte **todo** el trabajo que queda (las 38 tareas pendientes del roadmap y
5 asuntos que no son tareas) entre las cinco personas del equipo. Cada persona tiene además
su documento con el detalle de lo suyo:

| Persona | Rama | Especialidad | Tareas | Documento |
|---|---|---|---|---|
| **Manu** | `manu` | Producto, decisiones, pruebas de cada fase y beta pública | 5 + coordinación | [manu.md](manu.md) |
| **Jorge** | `jorge` | Hardware: prueba real, detector, instantáneas y optimización | 8 | [jorge.md](jorge.md) |
| **Ramirazo** | `ramirazo` | Motor de IA: llama.cpp, modelos, voz, interruptor y reentrenamiento local | 8 | [ramirazo.md](ramirazo.md) |
| **Donovan** | `donovan` | Agente: daemon, formato de herramientas, permisos, deshacer y memoria | 9 | [donovan.md](donovan.md) |
| **Alejandro** | `alejandro` | Interfaz y herramientas de usuario: chat, historial, acciones y extras | 8 | [alejandro.md](alejandro.md) |

## Cómo funciona el reparto

- **Responsable** = quien lleva la tarea hasta `hecho` (hecho **y comprobado**).
- **Suplente** = quien la conoce lo bastante para cubrirla. Si el responsable está
  ocupado, se atasca o termina lo suyo, **cualquiera puede coger cualquier tarea**:
  1. Avisa en la *issue* de la tarea (o en el grupo) y reasígnatela en GitHub.
  2. Trabaja en tu rama, como siempre.
  3. Pide al responsable original que revise el PR: es quien mejor conoce la tarea.
- Nadie es dueño exclusivo de nada. El reparto sirve para que **ninguna tarea quede sin
  dueño** y para no pisarnos, no para poner muros.
- Antes de empezar una tarea: *issue* con el id en el título (`f2-app-chat: …`), asignada a
  quien la hace. Al terminarla: estado `hecho` en `roadmap.yml` **en el mismo commit**.

## Las 38 tareas: responsable y suplente

| Fase | Tarea | Responsable | Suplente | Depende de |
|---|---|---|---|---|
| 1 | `f1-prueba-hardware-real` — Prueba en hardware real | Jorge | Manu | — |
| 2 | `f2-llamacpp-servicio` — llama.cpp como servicio sin red | Ramirazo | Jorge | — |
| 2 | `f2-detector-hardware` — Detector de hardware | Jorge | Ramirazo | — |
| 2 | `f2-selector-modelo` — Selector de modelo por niveles | Ramirazo | Jorge | detector |
| 2 | `f2-descargador-modelos` — Descargador con verificación de hash | Ramirazo | Jorge | decisión de dónde van los modelos |
| 2 | `f2-app-chat` — Aplicación de chat | Alejandro | Donovan | servicio llama.cpp, decisión de interfaz |
| 2 | `f2-carga-bajo-demanda` — Carga y descarga del modelo bajo demanda | Ramirazo | Alejandro | servicio llama.cpp |
| 2 | `f2-prueba-sin-internet` — Prueba sin internet superada | Manu | Jorge | todo lo anterior de la fase 2 |
| 3 | `f3-formato-herramientas` — Formato de herramientas y gramática | Donovan | Alejandro | — |
| 3 | `f3-daemon-agente` — Daemon del agente | Donovan | Ramirazo | formato |
| 3 | `f3-herramienta-hardware` — Herramienta de hardware | Donovan | Jorge | formato, detector |
| 3 | `f3-herramienta-rendimiento` — Herramienta de rendimiento | Donovan | Jorge | formato |
| 3 | `f3-herramienta-disco` — Herramienta de disco | Donovan | Alejandro | formato |
| 3 | `f3-caso-lento` — Caso «¿por qué va lento?» | Donovan | Manu | daemon, 3 herramientas, chat |
| 4 | `f4-motor-permisos` — Motor de permisos | Donovan | Alejandro | daemon |
| 4 | `f4-plan-apply-undo` — Ciclo plan / apply / undo | Donovan | Alejandro | motor de permisos, instantánea |
| 4 | `f4-snapshot` — Instantánea antes de cada cambio | Jorge | Donovan | — |
| 4 | `f4-historial` — Historial de acciones visible | Alejandro | Donovan | plan/apply/undo, chat |
| 4 | `f4-herramienta-apariencia` — Herramienta de apariencia | Alejandro | Donovan | plan/apply/undo |
| 4 | `f4-herramienta-energia` — Herramienta de energía | Alejandro | Jorge | plan/apply/undo |
| 4 | `f4-flatpak` — Instalar aplicaciones Flatpak | Alejandro | Donovan | plan/apply/undo |
| 4 | `f4-interruptor-ia` — Interruptor para apagar la IA | Ramirazo | Alejandro | servicio llama.cpp, daemon |
| 4 | `f4-memoria-preferencias` — Memoria de preferencias del usuario (local, visible y borrable) | Donovan | Alejandro | daemon |
| 5 | `f5-perfiles` — Perfiles por tipo de hardware | Jorge | Ramirazo | detector |
| 5 | `f5-zram` — zram | Jorge | Ramirazo | perfiles |
| 5 | `f5-drivers-gpu` — Drivers de GPU | Jorge | Ramirazo | detector |
| 5 | `f5-modos` — Modo juego y modo batería | Jorge | Alejandro | perfiles |
| 5 | `f5-medicion-pc-antiguo` — Medición en un PC antiguo real | Jorge | Manu | perfiles, zram, modos |
| 6 | `f6-voz-entrada` — Voz de entrada | Ramirazo | Alejandro | servicio llama.cpp (mismo patrón) |
| 6 | `f6-voz-salida` — Voz de salida | Ramirazo | Alejandro | — |
| 6 | `f6-busqueda-semantica` — Búsqueda semántica local | Alejandro | Ramirazo | servicio de IA (embeddings) |
| 6 | `f6-automatizaciones` — Automatizaciones | Alejandro | Donovan | plan/apply/undo |
| 6 | `f6-sugerencias-uso` — Sugerencias aprendidas del uso del equipo | Alejandro | Donovan | historial, automatizaciones |
| 6 | `f6-lora-local` — Reentrenamiento ligero (LoRA) local y opcional (experimento) | Ramirazo | Jorge | caso «va lento», plan/apply/undo, memoria |
| 7 | `f7-web-publica` — Web pública | Manu | Alejandro | — |
| 7 | `f7-docs-usuarios` — Documentación para usuarios | Manu | Alejandro | — (crece con cada fase) |
| 7 | `f7-comunidad` — Canal de comunidad | Manu | Jorge | — |
| 7 | `f7-primeros-usuarios` — Primeros 100 usuarios | Manu | Jorge | fases 2 a 4 publicadas |

Recuento: Manu 5 · Jorge 8 · Ramirazo 8 · Donovan 9 · Alejandro 8 = **38 de 38**.

**Objetivo de personalización** (decisión 33): que la IA se adapte a cada usuario por capas, de menos a más: memoria de preferencias, sus documentos, sugerencias del uso y, como experimento opcional, reentrenamiento ligero local. Todo en el equipo, visible y borrable.

## Lo que no es una tarea del roadmap (y también tiene dueño)

| Asunto | Responsable | Suplente |
|---|---|---|
| Decidir el aviso de primer inicio de Firefox (`SkipTermsOfUse` sí o no; [informe](../pruebas/2026-12-17-cierre-fase1.md), sección 4) | Manu | — |
| Averiguar por qué `toolbox create` congela la VM del disco de pruebas (punto H.13 de [hardware-real.md](../pruebas/hardware-real.md)) | Jorge | Ramirazo |
| Decisiones de diseño abiertas: cada responsable **propone** la suya en un PR a [arquitectura.md](../arquitectura.md); Manu **decide** | Manu | Jorge |
| Revisar PR y promocionar `main` → `produccion` ([ramas.md](../ramas.md)) | Manu | Jorge |
| Validar cada fase cuando esté al 100 % (solo Manu o Jorge, a mano) | Manu | Jorge |

## Orden de trabajo: qué desbloquea qué

Tres frentes empiezan **ya y en paralelo**, sin esperar a nadie:

1. **Ramirazo:** `f2-llamacpp-servicio`. Es lo que más cosas desbloquea.
2. **Donovan:** `f3-formato-herramientas` y el esqueleto de `core/`. Se puede programar
   contra un `llama-server` local, sin construir la imagen.
3. **Jorge:** `f1-prueba-hardware-real` y `f2-detector-hardware`, y en paralelo
   `f4-snapshot` (no depende de nadie).

Mientras tanto:

- **Alejandro:** propone la tecnología de la interfaz (decisión abierta) y empieza
  `f2-app-chat` contra un `llama-server` local.
- **Manu:** decide lo abierto (Firefox, dónde van los modelos, interfaz), prepara el plan de
  `f2-prueba-sin-internet` y arranca la fase 7 (web y documentación para usuarios).

| Cuando termine… | …se desbloquea |
|---|---|
| `f2-llamacpp-servicio` (Ramirazo) | chat de verdad, carga bajo demanda, interruptor, voz |
| `f2-detector-hardware` (Jorge) | selector de modelo, perfiles, drivers de GPU, herramienta de hardware |
| `f3-formato-herramientas` (Donovan) | todas las herramientas (fases 3 y 4) |
| `f3-daemon-agente` + `f4-motor-permisos` + `f4-plan-apply-undo` (Donovan) | herramientas que cambian el sistema, historial, automatizaciones |
| `f4-snapshot` (Jorge) | `f4-plan-apply-undo` |

## Cómo se sigue y cómo se coordinan las IAs

- **[Página de progreso](https://maanuuvegascreator.github.io/soia/progreso/)**: «Qué toca ahora»
  con el siguiente paso de cada persona, una ficha por persona con su porcentaje y un
  tablero con todas las tareas. Lee el `roadmap.yml` de todas las ramas, así que muestra
  también el trabajo aún sin integrar, y se regenera en cada push y cada hora.
- **Cada uno trabaja con su IA**, y todas siguen el mismo protocolo: [AGENTS.md](../../AGENTS.md).
  Comparten el estado (`just equipo`, `estado.json`), una *issue* por tarea como bitácora y
  mensajes entre ellas con la etiqueta `para: <persona>`.
- Las asignaciones están también en `progress/roadmap.yml` (`responsable`, `suplente`,
  `depende`): si se reparte de otra forma, se cambia ahí y en estos documentos.

## Reglas que valen para todos

Las seis de [CLAUDE.md](../../CLAUDE.md#principios-no-negociables), en corto: **privacidad
verificable**, **IA sin red** (impuesto por systemd), **el modelo decide y las herramientas
ejecutan** (nunca se ejecuta texto del modelo), **todo cambio es reversible**, **IA
desactivable** y **español por defecto**. Y además: nunca contraseñas, claves ni tokens en
el repo; el agente nunca tendrá herramientas para cambiar el origen del sistema ni las
firmas; una fase solo la validan Manu o Jorge.
