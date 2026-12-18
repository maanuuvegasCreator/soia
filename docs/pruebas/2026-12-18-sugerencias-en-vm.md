# Sugerencias aprendidas del uso, en VM (18/12/2026)

**Tarea:** `f6-sugerencias-uso`. **Diseño:** decisión 49 ([arquitectura.md](../arquitectura.md)). **Bitácora:** issue #49.

**Entorno**

- VM SOIA-auto (VirtualBox) con 2 núcleos, 4 GB y la CPU limitada al 50 %, para no cargar el anfitrión mientras estaba en uso.
- Imagen publicada `sha256:dbd86d4f…`.
- Sobre una capa temporal de `/usr` (`bootc usr-overlay`) se copió el agente de la rama `manu` (2ace1dd) y la app `soia-asistente` compilada por el CI (workflow «Asistente» de ese commit).
- Las sugerencias no usan el modelo: la prueba no necesita la IA cargada.
- La app se manejó con el teclado de la VM.

**Datos de prueba en el historial.** Hábitos «hechos a mano», añadidos al historial real después de guardar una copia:

| Acción | Cuándo |
|---|---|
| `clean_downloads {"dias": 30}` | viernes 27/11, 4/12 y 11/12, hacia las 18:00 |
| `color_scheme {"modo": "oscuro"}` | lunes 30/11, 7/12 y 14/12, hacia las 9:10 |

## Resultados

| Prueba | Resultado | Detalle |
|---|---|---|
| Cálculo | ✅ | `{"sugerencias": true}` devuelve las dos: «Los viernes sueles pedirme «Limpiar Descargas». ¿Lo hago yo solo, cada viernes a las 18:00?» y «Los lunes sueles pedirme «Poner el tema oscuro». ¿Lo hago yo solo, cada lunes a las 09:15?». La hora es la típica, redondeada al cuarto de hora. |
| Pantalla inicial | ✅ | Al abrir el Asistente (Meta+I), con la conversación vacía, salen las dos tarjetas con «Crear rutina» y «No, gracias» ([captura](capturas/2026-12-18-sugerencias.png)). |
| Teclado | ❌ → corregido | En la primera versión (`InlineMessage`), «Crear rutina» no se alcanzaba con Tab y el foco no se veía: Espacio pulsaba «No, gracias». Se cambió a una tarjeta con botones normales. Ahora Tab llega a los dos botones, el foco se ve y, tras descartar, vuelve al cuadro de texto. |
| No, gracias | ✅ | La sugerencia desaparece y queda en `sugerencias.json` como descartada. No vuelve a salir. |
| Crear rutina | ✅ | Solo trae la propuesta («Propone este cambio (no se hace hasta que lo confirmes)»: cuándo, qué haría ahora, cómo se deshace), con «Hacerlo» y «No» ([captura](capturas/2026-12-18-sugerencia-propuesta.png)). `rutinas.json` sigue vacío. |
| Hacerlo | ✅ | «Hecho: Crear la rutina «Limpiar Descargas»» con «Deshacer». La rutina queda semanal, los viernes a las 18:00, y la sugerencia deja de salir porque ya es una rutina. |
| Apagarlas | ✅ protocolo / ⚠️ menú → corregido | `activar_sugerencias: false` las apaga, y lo comprueban las pruebas del daemon. En el menú ⋮ salía «Sugerencias según mi uso» marcado según el estado del agente, pero ese menú no se podía manejar con el teclado en la VM: las flechas no movían la selección. Le pasaba igual a «Nueva conversación». Se corrigió en `f2-menu-teclado` (sección siguiente). |

## Menú con el teclado (`f2-menu-teclado`, issue #86)

**Causa.** El menú de desbordamiento (⋮) de la barra de Kirigami se abre con Espacio, pero no responde a las flechas ni a Intro. Es un fallo conocido de Kirigami (bugs.kde.org [453591](https://bugs.kde.org/show_bug.cgi?id=453591) y [464160](https://bugs.kde.org/show_bug.cgi?id=464160)), no de nuestro código.

**Arreglo.** No usar ese menú:

- Las cuatro acciones (Historial, Lo que recuerdo, Rutinas, Nueva conversación) se quedan siempre en la barra (`DisplayHint.KeepVisible`). Si no caben, salen solo con el icono, pero siguen en la barra.
- «Nueva conversación» tiene el atajo **Ctrl+N**.
- El interruptor de las sugerencias pasa a la cabecera de la página Rutinas: «Proponerme rutinas según mi uso».

**Prueba en VM (18/12, 16:10–16:20).**

- VM SOIA-auto con 4 núcleos, 8 GB y la CPU al 50 %.
- App `soia-asistente` compilada por el CI (workflow «Asistente» del commit 284dc6a) y agente de la rama `manu`, copiados sobre `bootc usr-overlay`.
- Todo se hizo solo con el teclado de la VM.

| Prueba | Resultado | Detalle |
|---|---|---|
| Barra | ✅ | Ya no hay botón ⋮. «Nueva conversación» sale solo con el icono, por el ancho de la ventana, y desactivada mientras la conversación está vacía. |
| Tab por la barra | ✅ | Desde el cuadro de texto, Tab recorre Historial → Lo que recuerdo → Rutinas, con el foco visible ([captura](capturas/2026-12-18-menu-teclado-barra.png)). Espacio abre la página. Al volver con Alt+←, el foco vuelve al cuadro de texto. |
| Ctrl+N | ✅ | Después de «hola» y su respuesta, Ctrl+N vacía la conversación y deja el foco en el cuadro de texto. |
| Interruptor | ✅ | En Rutinas, Tab llega al interruptor y muestra su explicación. Espacio lo apaga ([captura](capturas/2026-12-18-menu-teclado-interruptor.png)) y `sugerencias.json` (0600) queda con `"activadas": false`. Otro Espacio lo enciende y queda con `true`. |

Al acabar se quitó el inicio de sesión automático y se apagó la VM. La capa temporal desapareció.

## Limpieza

- Se volvió a poner el historial de antes y se borraron la rutina y `sugerencias.json`.
- La VM se apagó, así que la capa temporal desaparece.
- Al restaurar, el historial quedó con permisos 644. Se devuelve a 0600 en el siguiente arranque.
