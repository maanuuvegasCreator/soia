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
| **Descarga pública de la ISO** | Ahora se baja de los artefactos de Actions: hace falta una cuenta de GitHub, caducan a los 14 días y la ISO comprimida ocupa 4,4 GB. Una *release* de GitHub admite como mucho 2 GiB por archivo. | Decide Manu (ver abajo) |
| Una promoción reciente en `produccion` | La ISO que se anuncia tiene que ser la última probada en VM (`docs/pruebas-virtualbox.md`). | Manu o Jorge |
| Probar la ISO de Jorge (`f1-iso-origen-firmado`) | Que el sistema instalado verifique siempre la firma. Mejor que los 100 primeros ya la tengan. | Jorge |

### Opciones para la descarga (decide Manu)

| Opción | A favor | En contra |
|---|---|---|
| **A. Release de GitHub en trozos** (`.iso.001`, `.002`… de menos de 2 GiB, con `SHA256SUMS` y cómo unirlos) | Sin servicios nuevos ni cuentas. El CI de `produccion` lo puede publicar solo. | Unir los trozos es un paso más para alguien que no sabe de informática, y es distinto en Windows y en Linux. |
| **B. Un espejo de descargas** (un servicio de alojamiento de proyectos libres, o almacenamiento propio) | Un solo archivo y un enlace directo. | Un servicio de terceros: hay que elegirlo, cuidar sus condiciones y apuntarlo en `docs/conexiones.md` (lo usa quien descarga, no el sistema). |
| **C. Seguir con los artefactos de Actions**, conservándolos 90 días | No hay nada que hacer. | Pide una cuenta de GitHub, que es una barrera para el público general. |

Recomendación: **A** para empezar, porque no depende de nadie más. Hay que acompañarla de
una página que explique cómo unir los trozos en Windows (`copy /b`) y en Linux (`cat`). Si
la beta crece, se pasa a **B**.

## Borradores de anuncio

Antes de publicar, cambia el enlace de descarga por el definitivo. Los textos no prometen
nada que no esté comprobado en `docs/pruebas/`.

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
