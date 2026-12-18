# Voz de salida: elección de voz y prueba en VM — 17/12/2026

Prueba de `f6-voz-salida` ([issue #34](https://github.com/maanuuvegasCreator/soia/issues/34)),
hecha por la IA de Ramirazo. Sostiene la [decisión 46](../arquitectura.md#decisiones).
**Resultado:** el `llama-server` de la imagen (llama.cpp v1.2.0) genera voz en español sin red,
con un servicio aislado por systemd. Para equipos modestos se elige **Pocket TTS, voz «lola»**
(×8 tiempo real con 2 hilos, 211 MiB). Para equipos con GPU, **Qwen3-TTS 0.6B clonando la voz
«Serena»**: en CPU es demasiado lento (×0,16-0,36), así que queda solo para GPU (falta medirlo
con GPU).

## 1. Cómo se eligió la voz

La voz se eligió de oído (Ramirazo) con la misma frase en todos los motores. Licencias
comprobadas antes de probar nada.

| Motor | Licencia | Resultado |
|---|---|---|
| Piper (VITS): voces `carlfm`, `davefx`, `sharvard`, `claude` | MIT, voces CC0/CC-BY | Descartado: suena robótico. |
| Kokoro-82M: `ef_dora`, `em_alex`, `em_santa` | Apache-2.0 | Natural, pero en llama.cpp necesita fonemas de `espeak-ng` para el español y va 4 veces más lento que Pocket. |
| Pocket TTS (Kyutai), español: «lola» | código MIT, pesos CC-BY-4.0 | **Elegida para equipos modestos.** |
| Qwen3-TTS 0.6B CustomVoice: «Serena», «Ryan» | Apache-2.0 | **La mejor valorada.** llama.cpp solo admite el modelo *Base*, que clona una muestra de referencia: se usa una muestra generada con «Serena» (un modelo Apache-2.0, sin voces de terceros). |
| Qwen3-TTS 1.7B VoiceDesign | Apache-2.0 | Buena, pero más pesada y sin ventaja clara. |
| Reverb-TTS, LFM | CC BY-NC 4.0 / restrictiva | Excluidos por licencia. |

## 2. Prueba en VM

| | |
|---|---|
| **ISO** | `soia-0.1.0.20261217-x86_64.iso` (CI de `produccion`, `398d4f3`, SHA256 `04c51403…af11b4`) |
| **Imagen arrancada** | `ghcr.io/maanuuvegascreator/soia:latest`, versión `0.1.0.20261217` (`sha256:97f6c6a3…`) |
| **VM** | VirtualBox 7.2.6 en Windows 11, EFI, 4 vCPU (anfitrión Ryzen 9 9900X; la VM ve AVX2, no AVX-512), 8 GB, red NAT, sin GPU |
| **Motor** | `llama-server` de la imagen (`/usr/lib/soia/llama/bin/`, llama.cpp v1.2.0); en imágenes posteriores, `/usr/libexec/soia/` |
| **Aislamiento** | servicio de usuario con `systemd-run --user -p PrivateNetwork=yes -p RestrictAddressFamilies=AF_UNIX -p NoNewPrivileges=yes`, escuchando en un socket Unix. Dentro, `ip link` solo muestra `lo`. |
| **Modelos** | convertidos a GGUF con `convert_hf_to_gguf.py` de llama.cpp (sin cambios en el conversor entre v1.2.0 y la versión usada) desde los pesos oficiales en una revisión fijada, con el SHA256 de cada archivo comprobado. Kokoro y Pocket en F16; Qwen3-TTS en Q8_0 con el mmproj en F16. |
| **Frase** | «Listo, he puesto el modo oscuro. Si no te gusta cómo queda, dímelo y lo dejo como estaba.» |
| **Cómo** | script de prueba por SSH: arranca el servidor, mide el tiempo hasta el primer audio, el total, la duración del audio y el pico de memoria del servicio (`MemoryPeak`). |

| Voz | Hilos | Carga | Primer audio | Total | Audio | Velocidad | Memoria |
|---|---|---|---|---|---|---|---|
| **Pocket lola** | 2 | 0,5 s | 0,77 s | 0,77 s | 6,4 s | **×8,3** | **211 MiB** |
| Pocket lola | 4 | 0,5 s | 0,52 s | 0,52 s | 5,9 s | ×11,4 | 403 MiB |
| Kokoro Dora | 2 | 0,3 s | 2,53 s | 2,53 s | 5,2 s | ×2,1 | 346 MiB |
| Kokoro Dora | 4 | 3,5 s | 1,52 s | 1,52 s | 5,2 s | ×3,4 | 742 MiB |
| Qwen Serena (CPU) | 2 | 4,1 s | 41,7 s (13,6 s en *stream*) | 41,7 s | 6,6 s | ×0,16 | 5,9 GB |
| Qwen Serena (CPU) | 4 | 5,2 s | 27,9 s (10,4 s en *stream*) | 27,9 s | 6,6 s | ×0,24 | 5,9 GB |

Fuera de la VM, en el anfitrión con 1 hilo, `llama-tts` (misma familia de versión) clonó a
Serena a ×0,35 tiempo real.

## 3. Lo aprendido

- **La imagen ya trae lo necesario:** llama.cpp v1.2.0 incluye Pocket TTS, Kokoro y Qwen3-TTS y
  el endpoint `/tts` (con `stream`). `espeak-ng` 1.52 y `pw-play` ya vienen en la base.
- **Qwen3-TTS en `llama-server`:** la muestra de referencia y su transcripción van **en cada
  petición** (`speaker_ref` y `speaker_ref_text`); `--tts-speaker-file` solo existe en `llama-tts`.
- **La memoria de Qwen (5,9 GB) sale de la configuración por defecto** (contexto y 4 *slots*);
  hay que medirla con `--ctx-size` pequeño y `--parallel 1` antes de fijar los requisitos del
  nivel alto.
- **Pocket TTS:** llama.cpp avisa de que no tiene ajustes afinados para la variante española
  (`no tuned settings for pocket-tts variant "spanish"`); aun así fue la preferida de oído.
- **Kokoro en español** necesita los fonemas de `espeak-ng` (llama.cpp solo convierte texto a
  fonemas en inglés); se probó con las sustituciones de misaki y la puntuación devuelta a su
  sitio, y suena bien, pero queda como alternativa.

## 4. Cifras y siglas: el texto se pasa a palabras

Pocket TTS lee mal las cifras y las siglas: «Tienes 3,5 GB libres en el disco y la CPU está al
87 %. Firefox usa 1.200 MB de RAM.» **no se entendía** (valoración de Ramirazo). El cliente pasa
el texto a palabras antes de sintetizarlo (`core/soia_core/speech_text.py`, con pruebas):
«Tienes tres coma cinco gigas libres en el disco y la ce pe u está al ochenta y siete por
ciento. Firefox usa mil doscientos megas de ram.» Con eso, y con respuestas en Markdown,
fechas, horas, versiones, rangos y rutas, **se entiende bien** (valoración de Ramirazo).

## 5. Servicio y cliente en la VM

Misma VM, actualizada con `bootc upgrade` a la imagen `sha256:eecfce07…` (con
`/usr/libexec/soia/llama-server` y `soia-ia-proxyd`). Los archivos de la rama se instalaron en
sus rutas de la imagen sobre una capa temporal de `/usr` (`bootc usroverlay`), y los modelos
en `/var/lib/soia/voz/<nivel>/`, como los dejará el descargador. Se probó con un usuario
normal, sin privilegios, con su sesión de KDE.

| Comprobación | Resultado |
|---|---|
| Pruebas de `core/` en Linux (Python 3.15 de la imagen) | 130 pasan, también las del socket Unix |
| `soia-decir "…"` por los altavoces | Se oye bien. 15,4 s de audio en 18,2 s, contando el arranque del servicio |
| Aislamiento del servicio en marcha | usuario dinámico `soia-ia-voz`; solo ve la interfaz `lo`; `PrivateNetwork`, `IPAddressDeny` y solo `AF_UNIX` |
| Primer audio, servicio ya cargado | 0,1-0,4 s (más ~0,1 s de Python y ~0,2 s de `pw-play`) |
| Primer audio en frío (carga el modelo) | 1,04 s; **0,74-0,78 s** tras comprobar la salud cada 0,1 s en vez de 0,5 s (Pocket carga en 0,26 s) |
| Memoria de Pocket con `--ctx-size 4096 --parallel 1` | 210-465 MiB |
| Interruptor de la IA (`/etc/soia/ia-desactivada`) | el socket no se abre y `soia-decir` avisa sin hablar |
| Nivel alto por el servicio (Qwen Serena, en CPU) | funciona con la referencia de la imagen; 2,6 s de audio en 35 s y 4,5 GiB: solo para GPU |

**VirtualBox:** con la tarjeta de sonido HDA (la que pone por defecto) el sonido de la VM iba
muchísimo más lento (un WAV de 3 s no acababa en 30 s) y sonaba fatal; el registro de la VM
mostraba avisos `Scheduling hint … bigger than used period size`. Con **ICH AC97**
(`VBoxManage modifyvm <vm> --audio-controller ac97`, con la VM apagada) va bien.

**Arreglo posterior (signos de pregunta y exclamación):** al pasar la voz por el reconocedor de
la [voz de entrada](2026-12-17-voz-entrada.md#4-arreglo-de-paso-en-la-voz-de-salida) se vio que
Pocket «lola» se inventa sílabas con «¿» y «¡» al principio y con «?» al final («¿Cuánto
espacio…?» sonaba como «Inconto espacio… Inca»). El cliente ya los quita antes de mandar el texto
a Pocket (`pocket_text`); Qwen recibe el texto tal cual.

## 6. Pendiente

- Medir Qwen Serena **con GPU** (Vulkan) para fijar `memoria_mib` del nivel alto; probar una
  grabación de referencia más corta, que en cada petición se vuelve a procesar.
- Publicar los modelos de voz como artefactos firmados (decisión 35) y el descargador (hoy
  los modelos se colocaron a mano).
- Que el Asistente lea sus respuestas (y precargue la voz mientras el modelo piensa).
