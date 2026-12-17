# IA local en VM: motor, modelos, agente y fase 4 (17 de diciembre de 2026)

**Resultado:** la IA local funciona de extremo a extremo en `SOIA-auto` con un modelo real
(Qwen3-4B) y **sin red**:
- el modelo se descarga firmado y verificado;
- se carga solo cuando se usa;
- el agente consulta el equipo con las herramientas del catálogo;
- los cambios se proponen, se confirman y se deshacen.

Lo de este informe que no está aún en la imagen publicada (#58) se probó con una copia del
código en `/tmp`, ejecutada con el mismo aislamiento que el servicio. Queda indicado en cada
punto.

| | |
|---|---|
| **Imagen** | `produccion` de la promoción #57 (`sha256:f08d868e…`), con `bootc upgrade` desde la instantánea `SOIA-auto-limpia`; firma verificada (`containerPolicy`) |
| **Equipo** | VirtualBox 7.2 en Windows 11, 4 vCPU (i7-12650H), 8 GB, **sin GPU** (gráfica virtual VMware), red NAT |
| **Modelos** | Publicados por `modelos.yml` (los 4 niveles, SHA256 de Hugging Face comprobado, firmados con cosign) |
| **Cómo** | SSH con la clave de pruebas; preguntas con `python -m soia_core preguntar` y los botones de la app con `confirmar` / `deshacer` (el mismo protocolo) |

✅ hecho y comprobado · ⚠️ parcial o pendiente · ❌ fallo

## 1. Motor, modelo y carga bajo demanda

| Prueba | | Resultado |
|---|---|---|
| Arranque sin modelo | ✅ | `soia-ia.target` activo. El socket no escucha (`ConditionPathExists`) y el motor no arranca con el equipo. |
| Selector | ✅ | Nivel `medio` (Qwen3-4B-Q4_K_M): «el mayor modelo que cabe en la mitad de 7905 MiB de RAM», sin GPU. |
| Descargador (`soia-modelos.service`) | ✅ | `skopeo` aceptó nuestra firma. Blob `sha256:7485fe6f…` = SHA256 del catálogo. 2,5 GB en 1 min 41 s; `actual.gguf` cambiado de forma atómica. |
| Política de firmas | ✅ | Comprobado antes en esta misma VM: sin nuestra firma, `podman artifact pull` y `skopeo` lo rechazan (`rejected by policy`). |
| Carga bajo demanda | ✅ | Tras la descarga solo escucha `/run/soia-ia/llama.sock`. La primera pregunta arrancó el motor: modelo cargado en **5,5 s**. |
| Descarga sin uso | ✅ | Con la imagen publicada: 10 minutos después de la última pregunta se pararon el puente y el motor (12:23 UTC) y la memoria usada bajó de 3,9 GB a 1,2 GB; el socket siguió escuchando para la próxima pregunta. |
| Aislamiento | ✅ | Motor y puente con `PrivateNetwork`, `IPAddressDeny=any` y solo `AF_UNIX`. Puente: 0.6 SAFE en `systemd-analyze security`. |

## 2. El agente con el modelo real

| Pregunta | | Herramienta | Tiempo | Respuesta (resumida) |
|---|---|---|---|---|
| «¿Por qué va lento mi ordenador?» | ✅ | `system_load` | 177 s → **86 s** | Datos reales de memoria y procesos. Al principio culpaba a `llama-server` (la propia IA); ahora la herramienta lo marca y el asistente explica que se libera sola. |
| «¿Cuánto espacio libre me queda?» | ✅ | `disk_usage` | 133 s → **40 s** | Antes enseñaba `/etc` (en bootc, el mismo disco se monta en varios sitios); ahora, «15 GB libres en /var, donde guardas archivos y aplicaciones». |
| «¿Qué procesador y gráfica tengo?» | ✅ | `hardware_info` | 24 s | «Intel i7-12650H y una tarjeta gráfica virtual de VMware». |

Los tiempos son de una VM **sin GPU**, a 5–6 tokens/s. Casi todo el tiempo era generar la
respuesta: llegaba a 530 tokens. Por eso el prompt pide ahora 3 o 4 frases y que no se
inventen cifras (código de #58). En un equipo con GPU o con AVX2 completo será varias veces más rápido.

## 3. Fase 4: proponer, confirmar, deshacer (código de #58)

| Prueba | | Resultado |
|---|---|---|
| «Pon el escritorio en modo oscuro» | ✅ | El modelo propone `color_scheme` (`oscuro`) en 6 s y **no cambia nada**. `confirmar` → `ColorScheme=BreezeDark`; `deshacer` → `BreezeLight`. Historial: `deshecho`, 0600 en una carpeta 0700. |
| Fallo de una herramienta | ✅ (corregido) | `plasma-apply-colorscheme` abortaba sin pantalla y el agente cerraba la conexión sin responder. Ahora se lanza con `QT_QPA_PLATFORM=offscreen`, el ejecutor recoge cualquier fallo (queda `fallo` en el historial, con la instantánea) y el daemon siempre responde. |
| «Quiero ahorrar batería» | ✅ ⚠️ | El modelo propone `power_profile` (`ahorro`). Al confirmar, polkit lo rechaza (`Unauthorized`) porque la sesión SSH es remota; en la sesión del escritorio se permite, como en el applet de batería. Falta probarlo con sesión gráfica. El mensaje de error ya se entiende. |
| «Recuerda que prefiero respuestas muy cortas» | ✅ | El modelo propone `remember_preference`. Al confirmar se guarda en `memoria.json` (0600) y entra en el prompt de las preguntas siguientes. |

## 4. Sin internet (`f2-prueba-sin-internet`)

Con la imagen publicada: un script lanzado con `systemd-run` apagó la red
(`nmcli networking off`), comprobó que no había conexión (`curl https://ghcr.io` → «Could
not resolve host») e hizo dos preguntas al agente como el usuario `soia`; después volvió a
encender la red.

| Pregunta | Resultado | Tiempo |
|---|---|---|
| «¿Por qué va lento el equipo?» | ✅ Consulta `system_load` y explica con datos reales (CPU y memoria por programa). | 191 s (incluye cargar el modelo) |
| «¿Cuánto espacio libre me queda en el disco?» | ✅ ⚠️ Consulta `disk_usage` y responde, pero dice que `/boot/efi` tiene poco espacio cuando está ocupada al 2,6 %: error de interpretación del modelo de 4B. La imagen publicada aún informa de `/etc` en vez de `/var` (corregido en #58). | 141 s |

Conclusión: la IA funciona entera sin red (motor, agente y herramientas). Falta repetirlo
con la app Asistente en el escritorio.

## 5. Con la imagen publicada de #58 (`sha256:eecfce07…`, promoción #61)

| Prueba | Resultado | Detalle |
|---|---|---|
| `soia-ia apagar` | ✅ | Paran `soia-ia.target`, el socket, el motor, el temporizador del descargador y el agente de usuario; el socket desaparece y el agente no arranca aunque se reinicie (condición). Marca en `/etc/soia/ia-desactivada`. |
| `soia-ia encender` | ✅ | Vuelven el target, el socket, el temporizador y el agente. |
| Sin administrador | ✅ | Por SSH, `pkexec` no encuentra agente de polkit y no cambia nada. |
| Disco | ✅ | Ahora informa de `/var` (15 GB libres), `/boot` y `/boot/efi`, sin el error de antes. 150 s. |
| Modo oscuro | ✅ | Propuesta (nada cambia) → confirmar → `BreezeDark` → deshacer desde el historial → `BreezeLight`. |

## 6. En el escritorio (sesión de Plasma real)

SOIA-auto con inicio de sesión automático (solo en esta VM de pruebas). La app se probó con
el teclado virtual de VirtualBox, sin ratón.

| Prueba | Resultado | Detalle |
|---|---|---|
| Meta+I | ✅ | Abre el Asistente. |
| Foco al abrir | ❌ → corregido | El campo no tenía el foco y no se llegaba con Tab a «Hacerlo» / «No» ni a «Deshacer»: sin ratón no se podía confirmar. Corregido (foco en el campo al abrir y en «Hacerlo» al llegar una propuesta; la lista pasa el foco a sus botones) y comprobado con el binario del CI. |
| Propuesta en la app | ✅ | Tarjeta «Propone este cambio (no se hace hasta que lo confirmes)», con el cambio, cómo se deshace y los botones ([captura](capturas/2026-12-17-asistente-propuesta.png)). |
| Confirmar y deshacer desde la app | ✅ | Espacio en «Hacerlo» → el escritorio cambia al momento ([captura](capturas/2026-12-17-asistente-hecho.png)); Tab hasta «Deshacer» → vuelve como estaba. |
| Historial | ✅ | Acciones con fecha, estado y herramienta; «Deshacer» donde se puede ([captura](capturas/2026-12-17-asistente-historial.png)). |
| Lo que recuerdo | ✅ | Muestra la preferencia guardada; «Olvidar» la borra (`memoria.json` queda `[]`, 0600). |
| `power_profile` desde la sesión | ✅ | Propuesta → confirmar → `power-saver` → deshacer → `balanced`. polkit lo permite porque hay una sesión local activa. |
| Sin internet, con la app | ✅ | Red apagada (14:36–14:41 UTC, `ghcr.io` sin resolver): la app responde «¿por qué va lento?» con `system_load` ([captura](capturas/2026-12-17-asistente-sin-red.png)). |

## 7. Pendiente

