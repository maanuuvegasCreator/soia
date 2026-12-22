# Prueba conjunta del asistente y la voz, en VM (18/12/2026)

**Tareas:** `f6-voz-entrada` (issue #33) y `f6-voz-salida` (issue #34), más un repaso del
asistente entero. **Diseño:** decisiones 46, 47, 50, 51 y 52 ([arquitectura.md](../arquitectura.md)).
La prueba la hizo Manu a mano en la VM; la IA de Manu miró los registros por SSH.

**Entorno**

- VM `SOIA-auto` (VirtualBox, 4 núcleos, 8 GB, sin GPU), actualizada con `bootc upgrade` a la
  imagen publicada desde `produccion` el 18/12 a las 19:59 (`0.1.0.20261218`).
- Modelo de chat elegido por el selector: **medio** (Qwen3-4B Q4_K_M, «el mayor que cabe en el
  60 % de 7905 MiB»).
- Audio de VirtualBox encendido (salida y entrada) con el micrófono del anfitrión.
- Al empezar, la voz estaba **apagada y sin modelos** (`soia-voz desactivar`), como en un equipo
  recién instalado.

## Resultados

| Prueba | Resultado | Detalle |
|---|---|---|
| Primera pregunta («hola») | ✅ con un fallo de fluidez | Respondió bien, pero tardó unos 2 minutos y el escritorio iba a saltos. Ver «Fallo encontrado». |
| Preguntas siguientes | ✅ | Unos 5 s las respuestas cortas. |
| Pregunta que necesita internet («qué tiempo hace en Madrid») | ✅ | Dice que no tiene información en tiempo real y propone una app o una web. No se inventa el dato. |
| Cambiar el fondo de pantalla | ✅ (no hay herramienta) | Responde que no puede cambiarlo y ofrece explicar cómo. Es cierto: el catálogo no tiene esa herramienta. Se apunta como tarea nueva (`f4-herramienta-fondo`). |
| «Pon el modo oscuro» | ✅ | Propone el cambio (`BreezeLight → SOIAOscuro`, con cómo se deshace), lo aplica al confirmar y deja el botón **Deshacer**. |
| Activar la voz desde el Asistente | ✅ | Botón «Activar la voz» de la página Voz. `pkexec` ejecuta `/usr/libexec/soia/soia-voz activar` en el acto (regla de wheel en sesión activa). `soia-modelos` descarga **con firma** `voz-basico` (7 s) y `escucha-basico` (22 s): 33 s en total. |
| Micrófono | ✅ | La escucha arranca bajo demanda (`soia-ia-escucha`, sin red) y transcribe en 0,3 s. |
| Leer las respuestas en voz alta | ✅ | Arranca `soia-ia-voz` (sin red) y se oye por los altavoces del anfitrión. Queda guardado (`voz/leer=true`). |

## Fallo encontrado: el escritorio se congela mientras la IA piensa

La primera pregunta tardó 13 s en cargar el modelo y 110 s en procesar el prompt fijo
(2015 tokens a 18 por segundo). Después, la caché de la decisión 50 evita repetirlo. Dos cosas
lo empeoraron:

1. **La VM tenía la CPU limitada al 50 %** (`cpuexecutioncap`), un ajuste que se le había puesto
   para no molestar al anfitrión. Se quitó durante la prueba. No es un fallo de S.O.I.A.
2. **El escritorio se quedaba sin CPU.** Sin GPU, KWin dibuja con la CPU (llvmpipe), y
   `llama-server` ocupaba los 4 núcleos (`Nice=0`, en `system.slice`). Con el controlador de CPU
   de cgroups activo en la raíz (`cgroup.subtree_control`: `cpu io memory pids`), el sistema y
   la sesión se reparten la CPU a partes iguales y el `nice` no cuenta entre ellos.

Además, como la primera respuesta tardaba tanto, Manu pulsó **Cancelar** en la segunda
pregunta justo antes de que llegara (el agente registró un `BrokenPipeError` al contestar a
una conexión ya cerrada). No es un fallo: es lo que hace Cancelar.

El arreglo del punto 2 está en la sección siguiente.

## Arreglo: la IA cede la CPU al escritorio (decisión 57)

Los servicios que ejecutan `llama-server` (chat, voz y escucha) pasan de `system.slice` a un grupo
propio, `soia.slice`, con `CPUWeight=20` frente a los 100 de la sesión (`user.slice`) y del resto
del sistema. El peso solo cuenta cuando compiten: con el escritorio quieto, la IA sigue usando
todos los núcleos.

**Lo que se midió el 19/12 en la VM, y por qué no sirve para la fluidez.** Con la IA calculando, el
escritorio llegó a pararse 5,7 s seguidos. No lo arregló ni la prioridad mínima. Dejar un núcleo
libre pareció arreglarlo (peor fotograma, 0,14 s), pero al repetir la misma configuración se volvió
a congelar. La causa es la propia VM: VirtualBox corre sobre Hyper-V en ese PC (`VT-x is not
available` en su registro) y, con los 4 núcleos virtuales ocupados, se para el sistema invitado
entero, incluida una tarea de tiempo real. Ningún ajuste dentro de S.O.I.A. puede evitar eso.

Por eso no se deja un núcleo libre: costaba entre un 20 y un 37 % de la velocidad de la IA y la
mejora no se repitió.

**Falta:**

- Comprobar en la VM el reparto de CPU entre la sesión y la IA (`cpu.stat`), que no depende de esos
  parones.
- Comprobar la fluidez en un equipo de verdad (`f5-escritorio-fluido`).
