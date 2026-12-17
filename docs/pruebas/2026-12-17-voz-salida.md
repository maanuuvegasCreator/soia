# Voz de salida: elección de voz y prueba en VM — 17/12/2026

Prueba de `f6-voz-salida` ([issue #34](https://github.com/maanuuvegasCreator/soia/issues/34)),
hecha por la IA de Ramirazo. Sostiene la [decisión 42](../arquitectura.md#decisiones).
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

## 4. Pendiente

- Medir Qwen Serena **con GPU** (Vulkan) para fijar el umbral del nivel alto.
- Publicar los modelos como artefactos firmados (decisión 35) y probar el descargador.
- Probar el servicio de voz de la imagen y la reproducción en la sesión del usuario.
