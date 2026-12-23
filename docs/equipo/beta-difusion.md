# Beta pública: cómo conseguir los 100 primeros usuarios

Tarea `f7-primeros-usuarios` (responsable: Manu; suplente: Jorge). El objetivo es llegar a
**100 instalaciones reales con un canal para que nos cuenten fallos, sin telemetría**
([manu.md](manu.md)).

## Cómo se cuenta

Cada formulario [«Lo he probado»](https://github.com/maanuuvegasCreator/soia/issues/new?template=beta.yml)
es una instalación. La etiqueta `beta` la pone la plantilla, y la cuenta está en
[esta lista](https://github.com/maanuuvegasCreator/soia/issues?q=label%3Abeta). El sistema
no envía nada, así que ese es el único dato que tenemos (principio 1). Si alguien manda dos
informes del mismo equipo, cuenta una vez.

Al recibir cada informe:

1. Responder en el propio informe. Si cuenta un fallo, abrir o enlazar su aviso de fallo.
2. Lo que pidan, como tarea en `progress/roadmap.yml`, en la fase que toque.
3. Cerrar el informe cuando esté respondido. Cerrado sigue contando: la etiqueta se queda.

## Lo que falta antes de anunciarla

| Qué | Por qué | Quién |
|---|---|---|
| **Publicar la primera versión** | Manu eligió el 23/12/2026 publicar la ISO en las versiones de GitHub, en trozos (decisión 59). La automatización la deja en borrador; falta revisarla y pulsar *Publish release* ([cómo se hace](../ramas.md#publicar-una-versión)). | Manu o Jorge |
| Probar en un ordenador real (`f1-prueba-hardware-real`) | Hasta ahora todo se ha probado en máquinas virtuales. Conviene al menos una instalación real antes de llamar a 100 personas. | Jorge |

Si la beta crece y unir los trozos resulta una barrera, el siguiente paso es un espejo de descargas con
un solo archivo.

## Borradores de anuncio

Los textos no prometen nada que no esté comprobado en `docs/pruebas/`. La web enlaza a la
[página de descarga](https://github.com/maanuuvegasCreator/soia/releases/latest): comprueba que
funciona antes de anunciar nada.

### Corto (Mastodon, X, Bluesky)

> Estamos haciendo S.O.I.A., un sistema operativo libre (Fedora + KDE) con un asistente de
> IA que funciona **dentro de tu ordenador**: nada sale de él, propone los cambios antes de
> hacerlos y todo se puede deshacer. Buscamos a las 100 primeras personas que lo prueben y
> nos cuenten cómo les va 👉 https://maanuuvegascreator.github.io/soia/#probar

### Medio (foros y Reddit en español)

> **Título:** Buscamos 100 personas para probar S.O.I.A., un Linux en español con IA local
> (sin nube)
>
> Hola. Somos un grupo pequeño que está haciendo S.O.I.A., un sistema operativo libre
> basado en Fedora Atomic con KDE Plasma. Lo distinto es un asistente de IA que funciona
> **en tu propio ordenador**, con llama.cpp y modelos Qwen:
>
> - Le preguntas en español («¿por qué va lento?», «pon el modo oscuro», «instálame un
>   editor de fotos»), mira tu equipo y te explica qué pasa.
> - No ejecuta comandos libres: solo usa un catálogo cerrado de herramientas. **Te propone
>   el cambio y no hace nada hasta que lo apruebas**, y todo se puede deshacer.
> - Sus servicios no tienen red: lo impone el sistema (systemd) y lo comprueban las pruebas
>   automáticas. Sin telemetría.
> - Se puede apagar por completo, y queda un Fedora KDE normal.
>
> Está en beta: pruébalo en una máquina virtual o en un ordenador de pruebas. Si lo
> pruebas, cuéntanos cómo te ha ido en un formulario de 3 minutos, aunque todo vaya bien.
> El sistema no nos manda nada, así que solo sabemos lo que nos contéis.
>
> Web: https://maanuuvegascreator.github.io/soia/ · Código: https://github.com/maanuuvegasCreator/soia

### LinkedIn

> Llevamos unas semanas construyendo S.O.I.A., un sistema operativo libre con un asistente
> de IA que funciona dentro del ordenador, sin enviar nada fuera.
>
> Partimos de una idea sencilla: un asistente puede ayudar a usar el equipo sin quedarse con
> el control ni con los datos. Por eso el modelo solo propone; los cambios se ejecutan con
> herramientas cerradas, la persona los aprueba y siempre se pueden deshacer.
>
> Ahora buscamos a las 100 primeras personas que lo prueben y nos den su opinión. Si te
> interesa la privacidad, el software libre o la IA local, nos ayudaría mucho:
> https://maanuuvegascreator.github.io/soia/#probar
