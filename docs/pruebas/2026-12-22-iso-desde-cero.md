# Instalación desde cero con la ISO (22/12/2026)

**Tarea:** `f1-iso-desde-cero`. La hizo la IA de Manu, como lo haría una persona que instala
S.O.I.A. por primera vez.

**Resultado:** la ISO instala, arranca y la IA responde. Aparecieron **tres fallos** que solo se ven
en un equipo recién instalado desde ella. Los tres están corregidos y comprobados en la VM; falta
verlos en la ISO de la próxima promoción.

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

## Detalles sin arreglar

- La barra del instalador se queda en el 11 % casi toda la instalación, mientras copia la imagen, y
  salta al final. Parece colgado y no lo está. Es de Anaconda.
- La entrada de arranque de la placa se llama «Fedora», no «SOIA».

## Para repetir pruebas en VirtualBox sobre Hyper-V

La segunda instalación tardó unos 30 min porque la VM se quedaba dormida: `VBox.log` anotó hasta
8 minutos seguidos sin latido. Una pulsación de Mayúsculas por segundo la despierta (`VBoxManage
controlvm <vm> keyboardputscancode 2a aa`): pasó de 0 a 1,5 GB copiados en 2 minutos.
