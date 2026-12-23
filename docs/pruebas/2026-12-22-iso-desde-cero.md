# Instalación desde cero con la ISO (22 y 23/12/2026)

**Tarea:** `f1-iso-desde-cero`. La hizo la IA de Manu, como lo haría una persona que instala
S.O.I.A. por primera vez.

**Resultado:** la ISO instala, arranca y la IA responde. Aparecieron **tres fallos** que solo se ven
en un equipo recién instalado desde ella. **La ISO de la promoción siguiente (#115), instalada desde
cero el 23/12, ya no tiene ninguno de los tres** ([segunda vuelta](#segunda-vuelta-la-iso-de-la-promoción-115)).

Las tablas y los fallos de abajo son de la primera ISO.

**Entorno**

- ISO `soia-0.1.0.20261222-x86_64.iso` de la promoción #109 (ejecución 51134876553, `c62301d`), con
  su suma SHA256 comprobada.
- VM nueva `SOIA-iso`: VirtualBox 7.2 en Windows 11, EFI, 4 CPU, 8 GB, disco vacío de 40 GB, NAT.

## Lo que hace una persona nueva

| Paso | | Resultado |
|---|---|---|
| Instalador | ✅ | En español, con «Español (España)», teclado español y Madrid ya elegidos. No deja empezar sin elegir disco y crear usuario. |
| Instalación | ✅ | Sin errores, en 17 min. |
| Primer arranque | ✅ | Directo al inicio de sesión, en español y con el fondo de S.O.I.A. Sin preguntas repetidas. |
| Versión | ✅ | `SOIA 0.1.0 (Fedora 45 KDE)`, `IMAGE_VERSION` 0.1.0.20261222. |
| Servicios | ❌ → ✅ | `systemd-remount-fs` fallaba en cada arranque (fallo 2). |
| Marca de firma en `bootc status` | ❌ → ✅ | No salía `containerPolicy` (fallo 1). |
| Imagen ajena | ✅ | `bootc switch quay.io/fedora/fedora-bootc:45` → «rejected by policy», también antes del arreglo. |
| Preguntar antes de tener el modelo | ❌ → ✅ | Enseñaba un error del sistema (fallo 3). |
| Modelo del chat | ✅ | Empieza solo a los 5 min de arrancar. Qwen3-4B, firmado, 2382 MiB en 86 s. |
| Primera pregunta | ✅ | «¿Cuánto espacio me queda?» → respuesta correcta en unos 85 s. De ellos, 70 son la preparación del prompt, que se hace una sola vez ([captura](capturas/2026-12-22-iso-primera-respuesta.png)). |
| Activar la búsqueda | ✅ | Sin contraseña, a la primera. 488 MiB en 4 min 25 s: la red de la VM iba a tirones y la del PC no. No se ha averiguado por qué. |
| Activar la voz | ✅ | Voz y escucha, sin contraseña. 654 MiB en 55 s. |

No se ha repetido lo ya probado en `SOIA-auto` el mismo día (buscar en documentos, tiempos, `bootc
upgrade`), ni se ha escuchado la voz en esta VM.

## Fallos encontrados y arreglados

1. **Lo instalado con la ISO no quedaba marcado para exigir la firma.** Pasaba desde el cambio de
   generador de la ISO (17/12). Anaconda ejecuta `bootc install` desde el contenedor instalador, que
   no lee el `20-soia.toml` de la imagen que instala. **Las actualizaciones se verificaban igual**:
   lo impone `policy.json`. Faltaba la comprobación extra.
   - Arreglo: el mismo ajuste en `image/installer/Containerfile`, que no se construye si `bootc` no
     lo reconoce, y una comprobación en `check_iso_publica.py`.
   - Comprobado reinstalando la misma ISO con ese archivo puesto por un kickstart: `signature:
     containerPolicy` y origen `ostree-image-signed`. El contenedor instalador se construye con el
     cambio (ejecución 51154846870).
   - Los equipos ya instalados se corrigen a mano: [firma.md](../firma.md).
2. **`systemd-remount-fs` fallaba en cada arranque.** Anaconda apunta `/` en `/etc/fstab`, y en un
   sistema bootc la raíz es una capa de solo lectura que no admite cambios. No afectaba al uso, pero
   el sistema salía como `degraded`. `SOIA-auto` no lo tenía porque su disco no lo crea Anaconda.
   - Arreglo: el servicio no se ejecuta en sistemas bootc. Va en la imagen, así que también llega a
     los equipos ya instalados al actualizar.
   - Comprobado: ningún servicio fallido, `is-system-running` dice `running` y `/`, `/etc`, `/var`,
     `/boot` y `/var/home` se montan con las mismas opciones que antes.
3. **Preguntar antes de tener el modelo enseñaba «[Errno 2] No such file or directory».** Son los
   primeros 6 minutos de cualquiera que instale. Ahora explica qué falta y cuándo se descarga, sin
   prometer que se esté descargando (puede no haber red o ser de uso medido).

![Antes y después](capturas/2026-12-22-sin-modelo-antes-y-despues.png)

## Los primeros minutos, más cortos

Con los tiempos de arriba se vieron dos esperas que sobraban:

- **La IA no se preparaba sola en un equipo nuevo.** El agente lo intenta 90 s después de iniciar
  sesión; si aún no había modelo, no volvía a intentarlo hasta la sesión siguiente y le tocaba esperar
  a la primera pregunta. Ahora espera a que el modelo llegue.
- **La descarga empezaba a los 5 min y, sin red, se reintentaba cada 15.** En un portátil, la wifi se
  pone después de entrar. Ahora empieza al minuto y reintenta a los 30 s, 1 min, 2, 4, 8 y 15. Lo
  mismo con las aplicaciones que vienen con el sistema.

Comprobado en `SOIA-auto` sin modelo ni caché y con la red apagada 95 s: reintentó a los 60 y a los
117 s, descargó el modelo y la IA quedó preparada 94 s después, sin que nadie preguntara. **La primera
pregunta («¿Cuánto espacio me queda?») acabó en 11 s, frente a los 85 de la instalación.**

La descarga tardó 6 min porque la red de la VM se cortó a mitad; `skopeo` la reanudó sola donde iba.

## Segunda vuelta: la ISO de la promoción #115

ISO de la ejecución 51175788413 (`a5c5c62`), suma SHA256 comprobada, instalada a mano en una
`SOIA-iso` nueva con el disco vacío y sin tocar nada antes de medir.

| Qué | | Resultado |
|---|---|---|
| Instalación | ✅ | Sin errores, en 26 min (la VM iba más lenta que el día anterior). |
| Marca de firma | ✅ | `signature: containerPolicy`, origen `ostree-image-signed`. |
| Servicios del sistema | ✅ | Ninguno fallido, `is-system-running` dice `running`. |
| Servicios de la sesión | ❌ → ✅ | `grub-boot-success` fallaba a los 2 min de entrar (fallo 4). |
| Preguntar antes de tener el modelo | ✅ | Explica que falta el modelo y que se descarga solo. |
| Modelo | ✅ | Empezó a bajar 1 min después de encender y estaba activo a los 3 min 38 s. |
| IA preparada sola | ✅ | Sin preguntar nada, 9 min 35 s después de encender. Fue lento por la VM, no por el sistema (ver abajo). |
| Preguntar | ✅ | Respuesta correcta las dos veces: unos 40 s con la ventana de la VM detrás y 15 s con ella delante. |
| Imagen ajena | ✅ | `bootc switch quay.io/fedora/fedora-bootc:45` → «rejected by policy», y sigue apuntando a la nuestra. |
| Aplicaciones | ✅ | Firefox, LibreOffice y VLC, instaladas solas. |

**Fallo 4: `grub-boot-success` fallaba en cada sesión.** Es un servicio de Fedora que, a los 2 minutos
de entrar, apunta en `/boot` que el arranque fue bien. En un sistema bootc `/boot` es de solo lectura.
No afecta a nada, porque nuestro `grub.cfg` no usa ese dato, pero dejaba un servicio en rojo. En la
primera vuelta no se vio por mirar demasiado pronto; el punto 1.10 de
[pruebas-virtualbox.md](../pruebas-virtualbox.md) pide ahora esperar 2 minutos y mirar también los
servicios de la sesión.

- Arreglo: el temporizador solo se activa si se puede escribir en `/boot`. Comprobado en la VM. Va en
  la imagen, así que llega a los equipos instalados al actualizar.
- Comprobado el 23/12/2026 en esa misma instalación: con su versión, el servicio fallaba a los 2 min;
  tras `bootc upgrade` a la imagen de la promoción #120 (`0.1.0.20261223`, bajó y se preparó en 3 min)
  y reiniciar, ningún servicio fallido, ni del sistema ni de la sesión, pasado ese tiempo. La firma
  sigue exigida (`containerPolicy`) y la IA respondió bien en 13,5 s.

### Un equipo ya instalado que se actualiza

Se partió de la instalación hecha con la primera ISO, sin ningún arreglo puesto a mano.

| | Antes | Después de `bootc upgrade` |
|---|---|---|
| `is-system-running` | `degraded` | `running` |
| Empieza a bajar el modelo | 5 min tras arrancar | 1 min |
| `signature` | vacío | vacío: solo lo cambia la orden manual de [firma.md](../firma.md) |

Bajó 89,5 MB en 1 min 18 s, con la firma aceptada. La primera pregunta en el Asistente se contestó en
unos 10 s. Después se borraron el modelo y la preparación guardada, y se reinició sin preguntar nada: la
IA quedó lista sola 3 min 43 s después de encender (sin aplicaciones instalándose a la vez).

## Detalles sin arreglar

- La barra del instalador se queda en el 11 % casi toda la instalación, mientras copia la imagen, y
  salta al final. Parece colgado y no lo está. Es de Anaconda.
- La entrada de arranque de la placa se llama «Fedora», no «SOIA».

## Para repetir pruebas en VirtualBox sobre Hyper-V

La segunda instalación tardó unos 30 min porque la VM se quedaba dormida: `VBox.log` anotó hasta
8 minutos seguidos sin latido. Una pulsación de Mayúsculas por segundo la despierta (`VBoxManage
controlvm <vm> keyboardputscancode 2a aa`): pasó de 0 a 1,5 GB copiados en 2 minutos.

**La ventana de la VM tiene que estar delante para medir tiempos.** Windows frena lo que está en segundo
plano: el motor leía 8-9 tokens por segundo con la ventana detrás y 29 al traerla al frente, en la misma
VM y con dos minutos de diferencia. La instalación del 23/12 y la preparación de la IA se hicieron con la
ventana detrás, así que esos dos tiempos no valen para comparar.
