# Segunda etapa: de la beta a la 1.0

> **Estado: propuesta del 23/12/2026, sin aprobar.** Decide Manu. Cuando lo haga, las tareas pasan a
> [progress/roadmap.yml](../progress/roadmap.yml) con responsable, y este documento queda como
> explicación del porqué.

La primera etapa (fases 0 a 7) dejó un sistema que se instala, se actualiza solo y trae una IA local
que contesta y hace cambios que se deshacen. La 0.1.0 beta es pública desde el 23/12/2026.

La segunda tiene que conseguir que alguien **quiera quedarse**: que resuelva lo de cada día, que se
vea como un producto propio y que una actualización nunca deje el equipo sin arrancar.

## De dónde partimos

| Lo que hay | Lo que falta |
|---|---|
| Unas diez cosas que se le pueden pedir al asistente: tema, fondo, energía, instalar, limpiar Descargas, buscar en documentos, rutinas… | Lo que más se pregunta en un ordenador: «no tengo internet», «no se oye», «no imprime», «¿dónde está el archivo de ayer?», «quita este programa». |
| Un cambio por petición. | «Pon el modo oscuro y baja el volumen.» |
| El asistente vive en su ventana. | Usarlo desde donde estás: un texto seleccionado, un archivo, el buscador del escritorio. |
| Tema claro y oscuro propios, letra Inter y fondo. | Decidir la barra, un logotipo definitivo (el del instalador es provisional) y una bienvenida. |
| Volver a la versión anterior, con una orden en la terminal. | Hacerlo con un botón. |
| El CI comprueba la imagen como contenedor. | **Arrancarla.** La reconstrucción diaria publica cada día una imagen que nadie ha encendido. |

Dos límites medidos condicionan el orden:

- **Más herramientas pueden empeorar el acierto.** El modelo de los equipos de 8 GB acierta 59 de 61
  peticiones y el pequeño 56, pero cada herramienta nueva alarga las instrucciones y añade
  confusiones ([informe](pruebas/2026-12-22-respuestas-rapidas.md)). Antes de duplicar el catálogo
  hay que cambiar cómo se elige.
- **Solo tenemos máquinas virtuales** (decisión 60). Lo que no se puede probar en una no entra: brillo
  de pantalla, Bluetooth, redes wifi y suspensión.

## Las fases

Cada tarea sigue las reglas de siempre: «hecha» es construida y comprobada en una VM, y si añade una
herramienta, con su forma de deshacer y sus casos en `tools/evaluacion.toml`.

### Fase 8 · Actualizar sin miedo

Va primero porque ya hay gente que puede instalar la beta.

| Tarea | Está hecha cuando… |
|---|---|
| Arrancar la imagen en el CI antes de mover `latest` | Una imagen que no llega a la pantalla de inicio, o con un servicio fallido, no se publica. |
| Probar la actualización, no solo la instalación | El CI pasa de la versión publicada a la nueva y vuelve atrás. |
| Instalar la ISO sola en cada promoción | Una instalación desatendida termina y arranca. Los fallos del 22/12 solo se vieron instalando a mano. |
| Volver a la versión anterior con un botón | Se hace sin terminal, desde el sistema, y dice a qué versión se vuelve. |
| Medir el acierto al cambiar el catálogo | Un cambio que baja la nota de seguridad no se fusiona. |

### Fase 9 · Un escritorio con identidad

| Tarea | Está hecha cuando… |
|---|---|
| Barra definitiva: Dock o barra tipo Windows | Manu elige viendo las dos en la VM. El Dock es el [experimento de Jorge](dock-macos.md). |
| Logotipo e imagen de arranque propios | El mismo logotipo sale en el instalador, el arranque, el menú y la web. |
| Bienvenida del primer inicio | En un minuto enseña qué se le puede pedir al asistente, activa voz y búsqueda si se quiere, y dice cuánto falta para que la IA esté lista. |
| Centro de S.O.I.A. | Una sola ventana para IA, voz, búsqueda, privacidad, actualizaciones y versión anterior, sin terminal. |
| Rediseño del Asistente | Ejemplos para empezar, respuestas con formato y el mismo aspecto que el resto. |

### Fase 10 · El asistente resuelve el día a día

| Tarea | Está hecha cuando… |
|---|---|
| Elegir herramienta en dos pasos (primero el tema, luego la herramienta) | Con el catálogo doblado, ningún modelo baja de su nota de hoy ni tarda más. **Va antes que las demás.** |
| Varios cambios en una petición | Se proponen juntos, se aprueban de una vez y se deshacen juntos o por separado. |
| Internet: qué falla y cómo arreglarlo | Distingue cable, router y DNS, y lo explica en palabras normales. |
| Sonido: volumen, silencio y salida | Lo cambia y lo deshace. |
| Programas: abrir, actualizar y quitar | Quitar conserva los datos, y deshacer lo reinstala. |
| Archivos: encontrar, mover, renombrar y ordenar | Nunca borra: como mucho, a la papelera. |
| Impresoras: por qué no imprime | Ve la cola, la reactiva y cancela un trabajo atascado. |
| Actualizaciones: qué ha cambiado | Responde qué versión hay, qué trae y si falta reiniciar. |
| Recordatorios y alarmas | «Recuérdame a las 6 llamar al médico» avisa a su hora, también tras reiniciar. |

El agente sigue sin red ni permisos de administrador. Estas herramientas hablan con los servicios del
sistema por sus sockets locales, como ya hacen el tema y la energía.

### Fase 11 · La IA en todo el escritorio

| Tarea | Está hecha cuando… |
|---|---|
| Barra rápida | Un atajo abre una línea para preguntar encima de cualquier ventana. |
| Ayuda con el texto seleccionado | Resume, corrige, traduce o explica, y enseña el resultado antes de sustituir nada. |
| Preguntar por un archivo | Clic derecho en un documento → «Resumir» o «Preguntar por esto». |
| Explicar un aviso o un error | Dice qué significa y qué se puede hacer, con las herramientas del catálogo. |
| Conocer mejor a cada persona | Propone recordar algo cuando lo nota, siempre con permiso, visible y borrable. |
| Entender imágenes y capturas (experimento) | Se mide si un modelo con visión cabe en un equipo de 8 GB. Si no cabe, se descarta y se anota. |

### Fase 12 · La 1.0

| Tarea | Está hecha cuando… |
|---|---|
| Lo que cuenten los usuarios de la beta | Cada informe tiene respuesta y cada fallo grave, su arreglo. |
| Accesibilidad | El Asistente y el Centro se usan enteros con teclado y con lector de pantalla. |
| Copias de seguridad | Se activan desde el Centro y se ha restaurado una de verdad. |
| Inglés | La interfaz se traduce con gettext, sin tocar el español. |
| Revisión de seguridad de principio a fin | Alguien que no lo programó revisa el agente, el instalador y las firmas. |
| Descarga en un solo archivo | La ISO se baja sin unir trozos. |
| Guía para crear herramientas | Una persona de fuera añade una siguiendo solo la guía. |

## Orden

```mermaid
flowchart LR
    f8["8 · Actualizar<br/>sin miedo"] --> f9["9 · Escritorio<br/>con identidad"]
    f8 --> f10["10 · Día a día"]
    f10 --> f11["11 · IA en todo<br/>el escritorio"]
    f9 --> f12["12 · La 1.0"]
    f11 --> f12
```

La 9 y la 10 van en paralelo, porque tocan archivos distintos: una el escritorio y la app, la otra el
agente y las herramientas. Versiones: **0.2** con las fases 8 y 9, **0.3** con la 10, **0.4** con la 11
y **1.0** con la 12.

## Lo que no entra

- Probar en equipos físicos y todo lo que dependa de ellos (decisión 60).
- Reentrenar el modelo en cada equipo (decisión 61).
- Nada en la nube, ni siquiera opcional: rompe el principio 2.
- Herramientas para cambiar el origen del sistema o las firmas (decisión 24).

## Lo que tiene que decidir Manu

1. **Si el plan y su orden valen**, o qué va antes.
2. **La barra:** tipo Dock de macOS o la actual, tipo Windows. Cambia la decisión 19.
3. **Cómo se cuenta el progreso.** Con más fases, el 98 % de hoy bajaría. Propuesta: cerrar la primera
   etapa como está y que la página enseñe la segunda aparte, desde cero.
