# Voz de entrada: elección del modelo y prueba en VM — 17/12/2026

Prueba de `f6-voz-entrada` ([issue #33](https://github.com/maanuuvegasCreator/soia/issues/33)),
hecha por la IA de Ramirazo. Sostiene la [decisión 47](../arquitectura.md#decisiones).
**Resultado:** el `llama-server` de la imagen (llama.cpp v1.2.0) transcribe español sin red,
desde un servicio que tampoco tiene micrófono. En equipos modestos, **Cohere Transcribe 2 Nano**
transcribe una orden en unos 0,2 s con el servicio cargado (0,7 s si estaba parado) y ocupa
unos 700 MiB. Con GPU, **Cohere Transcribe 2** (2B) acierta mejor los nombres de programas.
Grabando de un micrófono de PipeWire, el texto llega menos de un segundo después de acabar
de hablar.

## 1. Cómo se eligió el modelo

llama.cpp v1.2.0 ya trae `POST /v1/audio/transcriptions` (formulario *multipart* con `file`,
`language`, `response_format=json` y `temperature`) y admite varias familias de reconocimiento
de voz: Qwen3-ASR, Voxtral, Cohere Transcribe 2, Granite Speech, VibeVoice y otras. Así no
hace falta un motor aparte como whisper.cpp. Tasa de error por palabra (WER) en el español de
FLEURS, según las mediciones publicadas por Cohere:

| Modelo | Tamaño | Licencia | WER español | Resultado |
|---|---|---|---|---|
| **Cohere Transcribe 2 Nano** | 450M | Apache-2.0 | 2,68 % | **Elegido para el nivel básico** (CPU). |
| **Cohere Transcribe 2** | 2B | Apache-2.0 | 2,06 % | **Elegido para el nivel alto** (solo GPU). |
| Qwen3-ASR 0.6B | 0,6B | Apache-2.0 | 4,35 % | Más errores que el Nano, con un tamaño parecido. |
| Qwen3-ASR 1.7B | 1,7B | Apache-2.0 | 2,73 % | Como el Nano, pero casi cuatro veces más grande. |
| whisper-large-v3 | 1,55B | MIT | 2,53 % | Más de tres veces el Nano para acertar casi igual, y necesitaría whisper.cpp. |

Los dos modelos de Cohere se convirtieron a GGUF (Q8_0) con `convert_hf_to_gguf.py` de
llama.cpp v1.2.0 (necesita transformers 5) desde los pesos oficiales, en las revisiones
fijadas en `escucha.toml`, comprobando el SHA256 de cada archivo descargado.

| Nivel | Revisión | `modelo.gguf` | `mmproj.gguf` |
|---|---|---|---|
| básico (Nano) | `d99838e2…` | 85 MiB | 366 MiB |
| alto (2B) | `e7a14c47…` | 153 MiB | 2008 MiB |

Antes de la VM, en el anfitrión (Windows, `llama-server` 1.2.0) y con audio real de FLEURS,
el Nano transcribió sin fallos 10 s de audio en 0,64 s y 25 s en 1,65 s. El registro del
servidor no contiene el texto transcrito.

## 2. Prueba en VM

| | |
|---|---|
| **VM** | VirtualBox 7.2.6 en Windows 11, EFI, 4 vCPU (anfitrión Ryzen 9 9900X), 8 GB, red NAT, sin GPU, sonido ICH AC97 |
| **Imagen arrancada** | `ghcr.io/maanuuvegascreator/soia`, `sha256:eecfce07…` (con `/usr/libexec/soia/llama-server` y `soia-ia-proxyd`) |
| **Cómo** | los archivos de la rama en sus rutas de la imagen, sobre una capa temporal de `/usr` (`bootc usroverlay`), y los modelos en `/var/lib/soia/escucha/<nivel>/`, como los dejará el descargador. Se probó con un usuario normal, sin privilegios. |
| **Audio** | dos frases de FLEURS en español (10 s y 25 s) y diez órdenes cortas del asistente generadas con la voz de salida (Pocket «lola»). |

| Comprobación | Resultado |
|---|---|
| Selector (`python -m soia_core escucha`) | elige **básico**: cabe en la cuarta parte de la RAM (7905 MiB) y no hay GPU dedicada |
| Primera orden tras arrancar el equipo (carga el modelo del disco) | 4,4 s |
| Orden corta, servicio parado y modelo en la caché del disco | **0,68-0,75 s** |
| Orden corta, servicio ya cargado | **0,19-0,27 s** |
| 10 s y 25 s de audio de FLEURS, servicio ya cargado | 0,67 s y 1,8-2,4 s, sin fallos |
| Memoria del servicio (`MemoryPeak`) | 633-706 MiB |
| Aislamiento | usuario dinámico `soia-ia-escucha`; solo ve la interfaz `lo`; `PrivateNetwork`, `IPAddressDeny` y solo `AF_UNIX` |
| Micrófono desde el servicio | no ve `/dev/snd` (`InaccessiblePaths`); con el mismo aislamiento pero sin esa línea, abrir `/dev/snd/pcmC0D0c` da «Permiso denegado» (`DevicePolicy=closed`) |
| ¿Queda el texto en el registro del servicio? | no: 0 coincidencias en `journalctl` |
| Pruebas de `core/` en Linux (Python 3.15 de la imagen) | 215 pasan, también las del socket Unix |

### Órdenes cortas

| Lo que se dijo | Lo que entendió |
|---|---|
| Pon el modo oscuro. | Pon el modo oscuro. |
| Instala GIMP, por favor. | Instala HIMP, por favor. |
| Abre Firefox y baja el brillo de la pantalla. | igual |
| Activa el modo de ahorro de batería. | igual |
| Deshaz el último cambio. | igual |
| Recuerda que prefiero el tema claro por las mañanas. | igual |
| Apaga la inteligencia artificial. | igual |
| ¿Cuánto espacio libre me queda en el disco? | Inconto espacio libre me queda en el disco Inca. |
| ¿Cuántos gigas de RAM tiene este ordenador? | y con 2 gigas de RAM tiene este ordenador esto |

Las preguntas salieron mal, pero el fallo no era del reconocimiento, sino de la **voz de
salida** que generó el audio de prueba: Pocket «lola» se inventa sílabas con los signos de
interrogación y de exclamación (sección 4). Con el texto sin esos signos, el Nano transcribe
la pregunta exacta y le devuelve él mismo los «¿?».

### Grabación real con PipeWire

`soia-escuchar` grabó con `pw-record` (argumentos fijos) de un micrófono virtual de PipeWire,
en la sesión del usuario. Para «hablarle», la salida de `pw-play` se conectó a mano a ese
micrófono con `pw-link`, con 1,5 s de silencio antes de cada frase.

| Comprobación | Resultado |
|---|---|
| Cuatro órdenes dichas al micrófono | **las cuatro exactas** |
| Desde que acaba la frase hasta que sale el texto | **0,81-1,0 s** (0,9 s son el silencio que espera el detector para saber que has acabado) |
| Sin decir nada | se rinde a los **8,0 s** con «No he oído nada.» (código de salida 2) |
| ¿Quedan archivos de audio en el disco? | ninguno |

### Nivel alto en CPU (solo para medir)

Cohere Transcribe 2 (2B) por el mismo servicio: 6,2 s la primera vez, 0,36 s por orden corta
y 4,95 s para 25 s de audio, con un pico de **2,44 GB**. Acierta «GIMP». Es unas 2,6 veces más
lento que el Nano y usa más de tres veces su memoria: por eso el nivel alto queda para GPU.

## 3. Lo aprendido

- **El servicio no necesita micrófono.** Graba el programa que lanza la persona, y el audio
  llega al servicio por el socket. Así el servicio no puede escuchar a escondidas, y solo se
  graba mientras corre lo que la persona ha lanzado.
- **`--no-warmup` cuelga el servicio** con estos modelos (no llega a estar sano y systemd lo
  cancela a los 300 s): se deja el calentamiento por defecto.
- **llama.cpp construye solo el prompt de Cohere** (`<|verbatim|><|es|>`) a partir del campo
  `language`; el `prompt` del usuario se ignora.
- **Para probar sin micrófono real**, `pw-play` no puede elegir como destino un
  `Audio/Source/Virtual`: hay que crear el nodo sin autoconexión
  (`pw-play -P '{ node.autoconnect = false, node.name = … }'`) y unirlo con `pw-link`.
- **Sesión de usuario en la VM:** sin nadie conectado al escritorio, PipeWire solo corre si se
  arranca `user@1000.service`.

## 4. Arreglo de paso en la voz de salida

Al escuchar la voz de salida con el reconocedor se vio que **Pocket «lola» lee mal los
signos**: «¿» o «¡» al principio añaden una sílaba que no existe («In», «En», «Y») y «?» al
final añade una cola («Inca», «IKEN»; unos 0,3 s). «!» al final no molesta. Con la misma frase:

| Texto que recibe Pocket | Lo que se oye (según el reconocedor) |
|---|---|
| «¿Cuánto espacio libre me queda en el disco?» | «Inconto espacio libre me queda en el disco Inca.» |
| «¡Cuánto espacio libre me queda en el disco!» | «Incon tu espacio libre me queda en el disco.» |
| «Cuánto espacio libre me queda en el disco?» | «¿Cuánto espacio libre me queda en el disco IKEN?» |
| «Cuánto espacio libre me queda en el disco.» | «¿Cuánto espacio libre me queda en el disco?» |

El cliente de la voz (`pocket_text` en `core/soia_core/voice.py`, con pruebas) quita «¿» y «¡»
y cambia «?» por «.» solo para Pocket; Qwen «Serena» recibe el texto tal cual.

**Comprobado el 18/12/2026 en la misma VM**, con la rama ya fusionada con `main`: cada frase
se dijo con `soia-decir --salida` y se transcribió con `soia-escuchar --archivo`.

| Texto que se le da a `soia-decir` | Lo que entiende la escucha |
|---|---|
| ¿Cuánto espacio libre me queda en el disco? | ¿Cuánto espacio libre me queda en el disco? |
| ¿Qué programa está usando más memoria? | ¿Qué programa está usando más memoria? |
| ¿Cuántos gigas de RAM tiene este ordenador? | ¿Cuántos gigas de RAM tiene este ordenador? |
| ¿Quieres que lo instale? | ¿Quieres que lo instale? |
| ¡Hecho! Ya tienes el modo oscuro. | Hecho. Ya tienes el modo oscuro. |
| ¿Y ahora...? | Y ahora. |

Ya no aparece ninguna sílaba inventada, y en las preguntas la escucha vuelve a poner los «¿?»
ella sola. Pasan las 251 pruebas de `core/` en la VM (Python 3.15.2).

## 5. Pendiente

- Probar con un micrófono de verdad (VirtualBox con `--audio-in on`) y con ruido de fondo.
- Medir el nivel alto **con GPU** (Vulkan) para ajustar `memoria_mib`.
- Publicar los modelos de la escucha como artefactos firmados (decisión 35), junto con los de
  la voz, y el descargador (hoy se colocan a mano).
- Botón de micrófono en el Asistente (con Manu).
