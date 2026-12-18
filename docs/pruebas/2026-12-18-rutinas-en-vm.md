# Rutinas del asistente, en VM (18/12/2026)

**Tarea:** `f6-automatizaciones`. **Diseño:** decisión 45 ([arquitectura.md](../arquitectura.md)). **Bitácora:** issue #36.

**Entorno**

- VM SOIA-auto (VirtualBox, 4 núcleos, 8 GB), con la imagen publicada `sha256:dbd86d4f…`.
- Sobre una capa temporal de `/usr` (`bootc usr-overlay`, que desaparece al reiniciar) se copió el agente de `main` (01d0e09): `core/soia_core` y `tools/`.
- También se copió la app `soia-asistente` que compila el CI (workflow «Asistente» de ese commit, que lleva el QML dentro).
- `soia_core comprobar` cargó el catálogo con 12 herramientas.
- La VM tiene la hora en UTC.
- Al probar se habló con el agente por su socket, con el mismo protocolo que usa la app. La página Rutinas se manejó con el teclado de la VM.

**Datos de prueba en `~/Descargas`**

| Elemento | Antigüedad |
|---|---|
| `factura-vieja.pdf` | 40 días |
| `foto-antigua.jpg` | 40 días |
| `viejo-carpeta/` (con un archivo dentro) | 40 días |
| `reciente.txt` | de hoy |
| `bajando.part` (descarga a medias) | 40 días |

## Resultados

| Prueba | Resultado | Detalle |
|---|---|---|
| Petición | ✅ | «Cada día a las 10:40, limpia la carpeta Descargas de lo que tenga más de 30 días» → en 3 min 16 s (modelo 4B en CPU), propuesta `create_routine` con `clean_downloads`, `diaria`, `10:40`, `{"dias": 30}`. El plan dice cuándo («cada día a las 10:40»), qué haría si fuera ahora («Mover a la papelera 3 elementos de Descargas con más de 30 días») y que cada vez queda en el historial y avisa. |
| Confirmar | ✅ | «Hecho: Crear la rutina «Limpiar Descargas»». `~/.local/state/soia/rutinas.json` con permisos 0600 y próxima ejecución hoy a las 10:40. |
| Página «Rutinas» | ✅ | Desde la barra del Asistente: «Limpiar Descargas · cada día a las 10:40. Próxima vez: 18/12/26 10:40» y el botón «Quitar» ([captura](capturas/2026-12-18-rutinas-pagina.png)). |
| Ejecución a su hora | ✅ | A las 10:40:00 se ejecutó sola. Fueron a la papelera los 3 elementos viejos, cada uno con su `.trashinfo`. Quedaron en Descargas `reciente.txt` (nuevo) y `bajando.part` (descarga a medias). |
| Historial | ✅ | Entrada `clean_downloads` con `origen: "rutina: Limpiar Descargas"`, los nombres de lo movido y «se puede deshacer». |
| Deshacer | ✅ | «Deshecho: Mover a la papelera 3 elementos…». Los 3 elementos vuelven a Descargas y la papelera queda vacía. |
| Equipo apagado a esa hora | ✅ | Se paró el agente, se puso como última ejecución la de ayer y se volvió a arrancar (10:41:33). Al arrancar hizo la ejecución pendiente **una sola vez** y guardó la nueva hora. |
| Notificación | ✅ | La ejecución anterior se comprobó con `dbus-monitor`. El servicio aislado (sin red, solo `AF_UNIX`) envió `Notify` al escritorio: «Asistente SOIA», título «Rutina «Limpiar Descargas»», texto «Hecho: Mover a la papelera 3 elementos de Descargas con más de 30 días. Puedes deshacerlo desde el Historial del Asistente.» |
| Quitar | ✅ | Con «Quitar» en la página, la rutina desaparece de la lista y de `rutinas.json` (`[]`). La página muestra «No hay rutinas» con un ejemplo de cómo pedir una ([captura](capturas/2026-12-18-rutinas-quitada.png)). |

## Observaciones

- **La página no se actualiza sola.** Tras la ejecución de las 10:40 seguía diciendo «Próxima vez: 10:40» hasta volver a abrirla. Al abrirla siempre lee el estado actual. Mejora propuesta para la continuación: refrescar cada minuto mientras está abierta. Va junto con pausar o reactivar y «ejecutar ahora» (issue #36).
- **La notificación no salió en las capturas.** La pantalla de la VM se apaga a ratos y las capturas llegaban con retraso. Por eso la notificación se comprobó en el bus de sesión y no en pantalla.

## Limpieza

- Se borraron los archivos de prueba de Descargas y de la papelera, y la VM se apagó, así que la capa temporal desaparece.
- El historial de la VM conserva las entradas de la prueba.

## Pausar, reactivar y «Ejecutar ahora» (`f6-rutinas-mejoras`, issue #84)

**Entorno:** la misma VM (2 núcleos, 4 GB), con el agente y la app de la rama `manu` (3e4bd18) sobre `bootc usr-overlay`.

**Datos de prueba:**

- una rutina diaria «Limpiar Descargas» a las 23:00;
- `vieja.pdf` en Descargas, con 40 días de antigüedad.

La página se manejó con el teclado: Tab recorre «Ejecutar ahora», «Pausar» y «Quitar».

| Prueba | Resultado | Detalle |
|---|---|---|
| Ejecutar ahora | ✅ | `vieja.pdf` pasa a la papelera. Queda en el historial con `origen: rutina: Limpiar Descargas`. La página avisa en verde: «Hecho: … Lo puedes deshacer en el Historial» ([captura](capturas/2026-12-18-rutinas-ejecutar-ahora.png)). La próxima vez sigue siendo hoy a las 23:00, así que no cambia cuándo toca. |
| Pausar | ✅ | Pone `pausada: true`. La rutina pasa a «En pausa: no se hará hasta que la reactives» y el botón cambia a «Reactivar» ([captura](capturas/2026-12-18-rutinas-en-pausa.png)). |
| Reactivar | ✅ | Se probó por el protocolo: «He reactivado…», `pausada: false` y `ultima` pasa a ser la hora actual, así que lo de la pausa no se recupera. |
| Se actualiza sola | ✅ | La rutina se reactivó por fuera de la app. Sin tocar la página, al minuto mostraba otra vez «Próxima vez: 18/12/26 23:00» y «Pausar». |

**Corregido tras la prueba (comprobado en el CI):**

- El aviso verde («He pausado…») se quedaba puesto aunque la rutina ya se había reactivado. Ahora los avisos de éxito se borran en la siguiente actualización automática.
- `clean_downloads` decía «1 elementos». Ahora dice «1 elemento».

**Limpieza:** se vaciaron `rutinas.json` y la papelera de prueba. El historial vuelve a tener permisos 0600 (en la prueba de las sugerencias había quedado en 644).
