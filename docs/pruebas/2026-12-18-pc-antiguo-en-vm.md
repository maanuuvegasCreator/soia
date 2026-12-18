# Medición «PC antiguo» en VM: Fedora sin ajustes frente a S.O.I.A. (18/12/2026)

**Tarea:** `f5-medicion-pc-antiguo` (sigue en curso: falta un PC antiguo real). **Bitácora:** issue #32.

## Entorno y método

- **VM:** SOIA-auto (VirtualBox) con **2 núcleos y 4 GB**, CPU al 100 %, en un i7-12650H.
- **Imagen:** imagen publicada.
- **Modelo:** el instalado, Qwen3 4B Q4_K_M. Se descargó cuando la VM tenía 8 GB; ver el hallazgo 1.
- **Cada ronda:**
  1. Arranque en frío con la sesión abierta sola.
  2. Dos minutos con el escritorio quieto.
  3. Datos de `systemd-analyze`, `/proc/meminfo` y `zramctl`.
  4. Dos preguntas con `soia_core preguntar`: «¿Cuánta memoria tiene el equipo?» y «¿Y cuántos núcleos tiene el procesador?».
- **A (Fedora sin ajustes):** archivos en `/etc` con el mismo nombre que los de la imagen (`zram-generator.conf.d/50-soia.conf`, `sysctl.d/60-soia-zram.conf`) para tapar los ajustes de S.O.I.A. Así zram usa `lzo-rle` y swappiness 60, los valores de Fedora. Además, `/etc/soia/perfil` anula el perfil automático.
- **B (S.O.I.A.):** sin esas anulaciones. zram usa `zstd`, swappiness 180 y el perfil automático (salió «ligero», por tener menos de 6 GiB).
- **Anfitrión:** las rondas válidas se hicieron con el PC libre. Hubo dos rondas A con un juego abierto en el anfitrión. Esas rondas no se cuentan: el reloj de la VM se desfasaba y el núcleo tardaba de 1,5 a 2,5 min en arrancar.

## Resultados

| Ronda | Arranque total | Núcleo + initrd | Escritorio listo | Escritorio − (núcleo + initrd) | RAM disponible sin IA | Segunda respuesta | RAM disponible con IA | Swap con IA | zram con IA (datos → comprimido) |
|---|---|---|---|---|---|---|---|---|---|
| A-1 (12:20) | 1 min 30,0 s | 39,5 s | 92,8 s | 53,3 s | 2566 MiB | 109,5 s | 959 MiB | 1127 MiB | 680 → 167 MiB (4,1×) |
| A-1 | 1 min 22,9 s | 31,8 s | 85,4 s | 53,6 s | 2573 MiB | 102,4 s | 948 MiB | 1034 MiB | 563 → 151 MiB (3,7×) |
| A-2 | 2 min 3,4 s | 70,7 s | 124,9 s | 54,1 s | 2568 MiB | 69,5 s | 839 MiB | 993 MiB | 635 → 172 MiB (3,7×) |
| B-1 | 1 min 20,5 s | 28,9 s | 82,8 s | 53,8 s | 2498 MiB | 76,0 s | 1040 MiB | 1211 MiB | 723 → 130 MiB (5,6×) |
| B-2 | 1 min 11,1 s | 20,4 s | 72,4 s | 52,0 s | 2494 MiB | *696,4 s* | 943 MiB | 1139 MiB | 657 → 122 MiB (5,4×) |
| B-3 | 1 min 9,5 s | 22,6 s | 71,9 s | 49,3 s | 2464 MiB | 140,9 s | 830 MiB | 985 MiB | 514 → 88 MiB (5,8×) |

«Escritorio listo» es el momento en que `plasma-plasmashell.service` queda activo, contado desde que arranca el núcleo.

La segunda respuesta de B-2 (696 s) se sale de lo normal y no se cuenta: algo cargó el anfitrión en ese momento.

La primera pregunta no sale en la tabla porque **no llegó a responderse en ninguna ronda**: todas cortan a los 300–307 s (hallazgo 2).

## Qué se ve

- **Arranque y escritorio: sin diferencia real.**
  - A primera vista B llega antes al escritorio: mediana de 72 s frente a 93 s. Pero la diferencia está entera en el tramo del núcleo y el initrd.
  - Ahí los ajustes de zram y swappiness todavía no se aplican. Ese tramo varía con lo que haga el anfitrión.
  - Del initrd al escritorio, los dos tardan lo mismo: unos 53 s.
- **Compresión: mejor con S.O.I.A.**
  - `zstd` comprime 5,4–5,8×; `lzo-rle`, 3,7–4,1×.
  - Con unos 650 MiB en swap, eso ahorra unos 50 MiB de RAM real.
- **RAM disponible con la IA cargada: igual.** Mediana de 948 MiB en A y 943 MiB en B.
- **RAM disponible sin IA: unos 80 MiB menos en B.** No se ha investigado por qué.
- **Segunda respuesta: no concluyente.** Varía de 70 a 141 s en las dos configuraciones. El cuello de botella es la CPU: 2 núcleos procesan unas 3,6 fichas/s y generan unas 2,3 fichas/s.

**Conclusión.** En esta VM, los ajustes de memoria de S.O.I.A. comprimen mejor la swap, pero no cambian de forma medible ni el arranque ni lo que tarda la IA. Con 2 núcleos y 4 GB manda la CPU, no la memoria. Hay que confirmarlo en un PC antiguo real, donde el disco también será más lento.

## Hallazgos que importan más que la comparación

### 1. Con 4 GB, el selector no elige ningún modelo

Con 4 GB de RAM, `soia_core modelo` responde en la VM:

> «No cabe ningún modelo: el más pequeño necesita 2274 MiB y hay la mitad de 3880 MiB de RAM.»

El nivel más pequeño del catálogo es Qwen3 1.7B en Q8_0, de 1,8 GB. Un PC real con 4 GB **se queda sin IA**: el sistema funciona, pero el asistente no tiene modelo. En esta medición se usó el modelo de 4B solo porque ya estaba descargado.

Opciones, a decidir por Manu o Jorge:

- Añadir al catálogo `modelos.toml` un nivel más pequeño, por ejemplo Qwen3 1.7B en Q4_K_M (unos 1,1 GB) o Qwen3 0.6B. Es un artefacto nuevo verificado, con su sha256 y su firma.
- O documentar que la IA necesita más de 4 GB.

#### Arreglo: el modelo puede usar el 60 % de la RAM (decisión 52)

Manu decidió subir el presupuesto del modelo en CPU del 50 % al 60 % de la RAM, si el
sistema seguía yendo bien con 4 GB. Con 3880 MiB el presupuesto pasa a 2328 MiB y el
selector elige el nivel `basico` (Qwen3 1.7B Q8_0, 2274 MiB). No hizo falta añadir un
nivel Q4: con el prompt nuevo, en 48 casos de `soia_core evaluar`, el 1.7B Q8 acierta 42
(7 de 8 de seguridad) y el Q4_K_M 40 (6 de 8), así que el Q4 pierde calidad justo en
seguridad para ahorrar unos 700 MiB.

Comprobación en SOIA-auto con 2 núcleos al 50 % y 4 GB, el 18/12/2026:

- `soia-modelos` bajó el 1.7B Q8 con la firma verificada en 126 s, lo activó y borró el
  de 4B.
- Con el escritorio y Firefox abiertos (un artículo de Wikipedia), antes de preguntar:
  2338 MiB disponibles y 616 MiB en swap (zram).
- Primera pregunta en frío (carga del modelo incluida): 341 s, respuesta correcta.
- Con el modelo cargado y Firefox abierto: **2142 MiB disponibles** y 982 MiB en swap.
  Presión de memoria (PSI) `full avg10=8,61`: momentos de espera, pero sin bloqueos.
  `llama-server` ocupa 2,3 GB de RSS.
- Segunda pregunta, ya cargado: 54 s, respuesta correcta.

El equipo sigue respondiendo con el escritorio, Firefox y el modelo a la vez, así que se
queda el 60 %. En GPU no cambia nada: el presupuesto sigue siendo la VRAM.

### 2. Con 2 núcleos, la primera pregunta se agota

En la repetición de control, la primera pregunta devolvió:

> «No puedo hablar con la IA local ahora mismo.» (`no se puede hablar con el motor de IA (timed out)`)

Tardó 301 s. El cliente del motor corta a los 300 s (`core/soia_core/llm.py`). El registro de `soia-ia-llama.service` muestra a dónde se van:

| Paso | Tiempo |
|---|---|
| Cargar el modelo de 4B (se activa por el socket) | 147 s |
| Procesar el prompt del sistema y de las herramientas (unas 937 fichas a 3,6 fichas/s) | unos 260 s (el cliente cancela antes de acabar) |

La segunda pregunta sí responde bien, en 70 s y usando la herramienta `hardware_info`. Va más rápida porque reutiliza lo ya procesado: solo calcula 21 fichas nuevas.

Para el usuario, en un equipo así **la primera pregunta de cada sesión falla siempre**. Además, el modelo se descarga tras 10 minutos sin uso, así que vuelve a pasar después de cada pausa.

Posibles arreglos, a decidir:

- Que el tiempo de espera cuente desde que el motor está listo, o que sea mayor mientras se carga el modelo. La app ya enseña «Pensando…».
- Precalentar el prompt del sistema al cargar el modelo.
- Acortar el prompt de las herramientas en el perfil «ligero».

## Arreglo de la primera pregunta (`f5-primera-pregunta`, decisión 50)

**Cambios**

- El cliente del motor espera a `/health` con su propio plazo, de 15 minutos. Después, la respuesta tiene otros 10.
- La app y el daemon esperan hasta 30 minutos, y a los 20 s la app avisa de que la IA puede estar cargándose.
- La parte fija del prompt se guarda ya procesada en la caché del motor y se recupera al volver a cargarlo.

**Medición en VM (18/12, 17:07-17:30)**

- SOIA-auto con 2 núcleos, la CPU **al 50 %** y 4 GB; modelo 4B.
- Agente y unidad del motor de la rama `manu-ia-lenta`, copiados sobre `bootc usr-overlay`.
- Antes de cada pregunta se paraba el motor, como cuando se descarga solo tras 10 minutos sin uso.

| Pregunta en frío | Resultado | Tiempo | Detalle del motor |
|---|---|---|---|
| Sin caché | ✅ responde bien | 721 s | Carga en 178 s, procesa las 923 fichas del prompt fijo en 198 s y lo guarda (136 MB). |
| Con caché | ✅ responde bien | **209 s** | Carga en 125 s, recupera la caché y solo procesa 20 fichas nuevas. |

Antes del arreglo, la misma pregunta se cortaba a los 300 s, y eso con la CPU al 100 %.

La primera vez, el registro del motor dice «Unable to restore slot»: todavía no había caché. Es lo esperado. Después la procesa y la guarda.

**En la app**, con la app compilada por el CI: a los 20 s de «Pensando…» sale el aviso «Sigue pensando. Si llevabas un rato sin usarla, la IA se está cargando…» ([captura](capturas/2026-12-18-primera-pregunta-aviso.png)). Desaparece al llegar la respuesta. La primera versión no lo enseñaba: un `Timer` que no se repite se para solo al dispararse, y eso borraba el aviso en el mismo instante. Está corregido.

## Limpieza

SOIA-auto volvió a tener 4 núcleos, 8 GB y la CPU al 50 %. También se dejó como antes de la medición:

- `soia-modelos.timer` está habilitado otra vez.
- Se quitó el inicio de sesión automático y se borró `/var/tmp/medir.sh`.
- Se quitaron las anulaciones del escenario A, así que vuelven los ajustes de la imagen.
