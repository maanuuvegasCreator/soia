# Asistente SOIA (app de chat)

La ventana para hablar con la IA local (`f2-app-chat`, decisión 36). Es una aplicación KDE
nativa (Qt 6 + Kirigami) que se abre desde el menú («Asistente SOIA») o con **Meta+I**.

## Qué hace y qué no

- **Solo muestra y pregunta.** Envía la pregunta al agente (`soia-agente.service`) y
  enseña su respuesta y qué herramientas ha consultado. No ejecuta nada (principio 3).
- **Sin red** (principio 2). Habla solo con el agente, por el socket Unix
  `$XDG_RUNTIME_DIR/soia/agente.sock` (`QLocalSocket`). `tests/sin-red.sh` falla si el
  código usa sockets TCP/UDP, HTTP o vistas web; lo ejecutan `just check` y el CI.
- **Cambios en el sistema:** si el agente propone uno, la app lo enseña en una tarjeta con lo que
  cambia y cómo se deshace; solo se hace al pulsar «Hacerlo», y después queda «Deshacer». Si son
  varios (decisión 74), van en la misma tarjeta: «Hacer todo», «De uno en uno» o «No».
- **Voz, solo si la persona la activa** (decisión 51). La página «Voz» enseña que existe,
  cuánto ocupa y un botón «Activar la voz»; el botón del micrófono lleva a ella mientras no
  esté descargada. Para eso la app lanza programas fijos del sistema, con argumentos fijos y
  sin shell (`QProcess`, en `src/voicecontrol.cpp`): `soia-ia voz estado|activar|desactivar`
  (activar y desactivar piden permiso con polkit), `soia-escuchar` (graba **solo** al pulsar
  el micrófono; el texto va al cuadro de escribir y no se envía solo) y `soia-decir -` (lee la
  respuesta, que recibe por la entrada estándar como dato). Ninguno tiene red. Mientras graba
  o lee se ve un aviso, y **Esc** lo para.
- **Búsqueda de documentos, solo si la persona la activa** (decisión 56). La página «Búsqueda»
  enseña cuánto ocupa, la activa y deja añadir o quitar las carpetas en las que busca
  (`src/searchcontrol.cpp`, igual que la voz: `soia-ia busqueda estado|activar|desactivar` y
  `soia-ia busqueda anadir|quitar CARPETA`, que cambia el índice de la propia persona). La app
  no lee ningún documento: lo hace el agente.
- **Actualizaciones y versión anterior** (decisión 66). La página «Actualizaciones» enseña qué
  versión hay, si hay una nueva preparada y cuál es la anterior, y deja volver a ella
  (`src/updatecontrol.cpp`: `soia-version estado|volver|quedarse|reanudar`; cambiar algo pide
  siempre la contraseña). «Reiniciar…» abre la pantalla de reinicio de Plasma, que vuelve a
  preguntar. Es solo para la persona: el agente no tiene ninguna herramienta para esto.
- **Respuestas con formato, sin salir a internet.** El texto lo escribe un modelo, así que
  `src/richtext.cpp` lo escapa entero y solo convierte listas, negrita, cursiva, títulos y código.
  No se usa el Markdown de Qt: una imagen o un enlace en la respuesta harían que la app se conectara
  fuera. `tests/richtext_test.cpp` lo comprueba en cada construcción.
- **Bienvenida del primer inicio** (decisión 68). `soia-asistente --bienvenida` la abre
  (`soia-bienvenida.service`, una vez por persona) y se puede volver a ver en el Centro. Cuánto falta
  para usar la IA lo dice `soia-ia preparacion` (`src/preparationcontrol.cpp`), que no descarga nada.
- **Barra rápida** (decisión 76). `soia-asistente --barra` (**Meta+Espacio**, `org.soia.Barra.desktop`)
  es otro proceso con la misma conversación (`src/qml/Conversacion.qml`) en un cuadro encima de todo
  (`src/qml/Barra.qml`, con `org.kde.layershell`). «Seguir en el Asistente» lanza
  `soia-asistente --seguir NOMBRE` (`src/assistantopener.cpp`): solo va el nombre de la conversación,
  y lo hablado lo da el agente.
- **Centro de S.O.I.A.** (decisión 71). Reúne lo propio de S.O.I.A.: el interruptor de la IA, privacidad,
  actualizaciones, voz, búsqueda y lo que recuerda, cada cosa con cómo está. Se abre con «Centro» o
  desde su entrada del menú de inicio (`soia-asistente --centro`). El interruptor es
  `soia-ia encender|apagar`, que pide la contraseña (`src/preparationcontrol.cpp`).
- **Privacidad** comprueba en vez de prometer: `soia-privacy-check --json`
  (`src/privacycontrol.cpp`), sin permisos y sin conectarse a nada, dice si cada pieza de la IA está
  aislada y qué programas usan la red. Si no se puede comprobar, lo dice; nunca enseña lo último que
  se supo.
- **Español por defecto**; los textos pasan por KI18n (gettext, dominio `soia-asistente`),
  así que otros idiomas se añaden traduciendo.

Protocolo con el agente: una línea JSON de ida (`{"peticion": "..."}`) y una de vuelta
(`respuesta`, `acciones`, `pendiente` o `pendientes`, `error`). Ver `core/soia_core/daemon.py`.

## Construir y probar

Se compila en la etapa `asistente` del `image/Containerfile`, que parte de la **misma
imagen base** que el sistema: así las versiones de Qt y KDE Frameworks coinciden.

```bash
# Lo mismo que hace el CI (.github/workflows/asistente.yml), en unos minutos:
podman run --rm -v "$PWD/apps/asistente:/src:ro,Z" ghcr.io/ublue-os/kinoite-main:45 \
    bash /src/compilar.sh /src
```

`soia-asistente --comprobar` carga la interfaz sin mostrarla y sale: lo usan la
construcción y la prueba de humo, y falla si nuestro QML da algún error.

Para probarla contra otro agente (p. ej. uno de pruebas): `SOIA_AGENTE_SOCKET=/ruta/al.sock`.
