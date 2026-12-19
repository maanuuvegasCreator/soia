# Arquitectura de S.O.I.A.

> Documento vivo. Lo marcado como **propuesta** no está implementado ni decidido;
> se cierra en la fase indicada de [progress/roadmap.yml](../progress/roadmap.yml).

## Visión general

```mermaid
flowchart TB
    subgraph Usuario
        UI["Interfaz KDE<br/>(plasmoide / KRunner)"]
    end
    subgraph Sesión["Sesión del usuario"]
        AG["Agente SOIA (core/)<br/>Python, sin red"]
    end
    subgraph Sistema
        LLM["llama-server (llama.cpp)<br/>modelo Qwen GGUF<br/>PrivateNetwork=yes"]
        EX["Ejecutor de herramientas<br/>valida, confirma, guarda punto de restauración"]
        TL["Catálogo cerrado (tools/)"]
        HIS["Historial local de acciones<br/>(para deshacer)"]
    end
    subgraph Imagen["Imagen bootc (image/)"]
        BASE["Fedora Kinoite (ublue kinoite-main)"]
    end

    UI --> AG
    AG -- "socket Unix" --> LLM
    AG -- "llamada estructurada" --> EX
    EX --> TL
    EX --> HIS
    TL --> BASE
```

## Capas

### 1. Imagen del sistema (`image/`) — fases 0 y 1, implementada

- Imagen OCI bootc construida con `podman build` a partir de `ghcr.io/ublue-os/kinoite-main:45`.
- Se firma con cosign y el sistema solo acepta actualizaciones firmadas ([firma.md](firma.md)).
- Se publica en GHCR desde CI; los equipos se actualizan con `bootc upgrade` (atómico)
  y pueden volver a la versión anterior con `bootc rollback`.
- Esto da la **reversibilidad a nivel de sistema** gratis: cualquier cambio de la imagen
  se deshace arrancando el despliegue anterior.

### 2. Runtime de IA (`image/`) — fase 2, implementado

El motor y los modelos van por caminos distintos: **el motor viene en la imagen y el modelo
se descarga aparte**, firmado y elegido para cada equipo.

- **Motor:** `llama-server` (llama.cpp) compilado al construir la imagen, en una versión
  fijada, con backend **Vulkan** (AMD, Intel y NVIDIA) y CPU; no se usa el paquete de Fedora
  (decisión 34). Se instala en `/usr/libexec/soia` y se actualiza con el sistema.
- **Solo socket Unix y sin red**, impuesto por systemd en `soia-ia-llama.service`:
  `PrivateNetwork=yes`, `IPAddressDeny=any`, `RestrictAddressFamilies=AF_UNIX`,
  `DynamicUser=yes`, `ProtectHome=yes`, `ProtectSystem=strict`, entre otras. El binario se
  compila sin OpenSSL. La prueba de humo comprueba todo ello en la imagen, y en VM se midió
  con `systemd-analyze security` ([informe](pruebas/2026-12-17-ia-local-en-vm.md)).
- **Modelos:** Qwen3 en GGUF, en cuatro niveles (1.7B, 4B, 8B y 14B solo con GPU; de 1,8 a
  9 GB), listados con su SHA256 en `/usr/share/soia/modelos.toml`. **No van dentro de la
  imagen:** cada nivel se publica en GHCR como artefacto OCI **firmado con nuestra clave**
  (`modelos.yml`), y `soia-modelos.service` (el sistema, nunca el agente) descarga solo el
  que cabe en el equipo, 5 minutos después de arrancar, si falta y en redes no medidas.
  La política de firmas lo rechaza si la firma no es válida, y se comprueba el SHA256 antes
  de activarlo (decisión 35; conexión documentada en [conexiones.md](conexiones.md)).
- **Selección según el hardware:** el mayor modelo que cabe en la VRAM de la gráfica
  dedicada o, si no hay, en el 60 % de la RAM (`core/soia_core/models.py`, decisión 52).
- **Carga bajo demanda:** con el equipo solo arranca el socket; la primera petición arranca
  el motor y este se para solo tras 10 minutos sin uso, liberando la memoria (decisión 39).
- **Interruptor:** `soia-ia apagar|encender|estado` desactiva motor, descargador y agente
  (decisión 41, en curso).
- **Sin conexión al instalar:** el sistema funciona, pero el asistente no tiene modelo
  hasta la primera conexión. Incluir el modelo básico en la ISO para ese caso es una
  opción abierta, sin decidir.

### 3. Agente (`core/`) — fase 3, implementado

- Proceso Python (solo biblioteca estándar) en la sesión del usuario: `soia-agente.service`
  de systemd de usuario, con `PrivateNetwork=yes` y solo sockets Unix
  (`RestrictAddressFamilies=AF_UNIX`). Escucha en `$XDG_RUNTIME_DIR/soia/agente.sock` y habla
  con el motor por `/run/soia-ia/llama.sock`.
- El catálogo se convierte en un JSON Schema que llama.cpp aplica como **gramática**: el
  modelo **solo puede** emitir una llamada válida a una herramienta del catálogo. La
  respuesta se lee como JSON y se valida contra el manifiesto antes de hacer nada
  (decisión 38). Nunca se ejecuta texto libre del modelo.
- Para hablar del estado del equipo, primero consulta las herramientas de solo lectura.
  Probado de extremo a extremo en VM con Qwen3-4B, incluido el caso «¿por qué va lento?»
  ([informe](pruebas/2026-12-17-ia-local-en-vm.md)).
- **Memoria de preferencias** local, visible y borrable (`~/.local/state/soia/memoria.json`,
  0600), que entra en el prompt de las preguntas siguientes (decisión 33, capa 1; en curso).

### 4. Herramientas y ejecutor (`tools/`) — fases 3 y 4, en curso

- Catálogo cerrado: cada herramienta es una carpeta con `manifest.toml` (nombre,
  descripción para el modelo, argumentos tipados, permiso, reversibilidad, red) y `tool.py`
  (`plan()`, `apply()`, `undo()`), con sus pruebas (decisión 38).
- **Permisos:** `leer` (sin confirmación), `usuario` (confirmación, reversible) y `sistema`
  (confirmación explícita y punto de restauración). Lo irreversible, solo con `sistema` y
  un aviso.
- **Herramientas actuales:**
  - `leer`: `hardware_info`, `system_load`, `disk_usage`, `list_routines` y `search_documents`
    (buscar en los documentos por lo que dicen, decisión 56).
  - `usuario`: `color_scheme` (tema claro u oscuro), `power_profile` (perfil de energía),
    `device_mode` (modo juego o batería), `remember_preference` (memoria de preferencias),
    `remember_expression` (expresiones propias de la persona, decisión 53),
    `clean_downloads` (Descargas a la papelera) y `create_routine` / `delete_routine`
    (rutinas, decisión 45), y `add_search_folder` / `remove_search_folder` (qué carpetas
    entran en la búsqueda de documentos, decisión 56).
  - `sistema`: `install_app` (instalar una aplicación de Flathub), a través del instalador
    del sistema (decisión 43).
- **Ejecutor del sistema** (decisión 43): el agente no tiene red ni es root. Lo que cambia el
  sistema lo hace un servicio aparte, `soia-instalador`, que solo acepta peticiones concretas
  por un socket Unix, comprueba con polkit quién las pide y ejecuta `flatpak` con argumentos
  fijos. Una herramienta `sistema` no se ejecuta si no ha guardado antes cómo deshacerla.
- **Ejecutor** (decisión 40): el modelo solo propone; la propuesta se guarda con un id y la
  interfaz la enseña. Al confirmar (solo por el socket del usuario), el ejecutor recalcula
  el plan, anota en el historial la instantánea del estado anterior **antes** de `apply()` y
  después el resultado. `undo()` restaura desde esa instantánea. Historial en
  `~/.local/state/soia/historial.json` (0600), visible y borrable.
- **Cómo se deshace cada tipo de cambio:**
  - Configuración del usuario (KDE, energía, preferencias): instantánea en el historial
    (implementado).
  - Sistema (imagen): `bootc rollback`.
  - Flatpaks: se desinstala la aplicación si no estaba antes (implementado, `install_app`);
    los datos del usuario se conservan.
  - `/etc` y `/var`: instantánea Btrfs cuando esté disponible; si no, copia de los archivos
    afectados (pendiente, con el ejecutor del sistema).
- Las herramientas que necesitan red lo declaran en su manifiesto (`red = true`) y la usa
  el ejecutor del sistema, **nunca** el agente ni el modelo. Hoy solo `install_app` (a
  través de `soia-instalador`, hacia Flathub).

### 5. Interfaz (`apps/asistente/`) — fases 2 y 4, en curso

- **App Asistente:** aplicación KDE nativa (Qt 6 + Kirigami, C++/QML) que se abre desde el
  menú o con **Meta+I** (decisión 36). Solo muestra y pregunta: habla con el agente por su
  socket Unix (`QLocalSocket`), sin red; `tests/sin-red.sh` lo comprueba en el CI. Muestra
  las propuestas de cambio para confirmarlas, el historial y la memoria. Se compila en la
  etapa `asistente` del `Containerfile`, sobre la misma base que el sistema. Compila y su
  interfaz carga en el CI; falta probarla en una sesión de escritorio (`f2-app-chat`).
- **Interruptor de la IA:** `soia-ia apagar|encender|estado`, también desde el menú del
  Asistente; pide contraseña de administrador (polkit) y para motor, descargador y agente
  (decisión 41, en curso).
- Más adelante, integración con KRunner.

## Decisiones

| # | Fecha | Decisión | Motivo |
|---|---|---|---|
| 1 | 2026-12-16 | Base `ghcr.io/ublue-os/kinoite-main` (etiqueta: ver #4). | Es la base KDE que recomienda `ublue-os/image-template`; trae códecs y RPM Fusion. |
| 2 | 2026-12-16 | No se toca `ID` en `os-release` (valor: ver #5); solo cambian los nombres visibles. | dnf, bootc, flatpak y los repos dependen de `ID`. |
| 3 | 2026-12-16 | Código con identificadores en inglés; documentación, comentarios e interfaz en español. | Convención del ecosistema para el código; español como idioma del proyecto. |
| 4 | 2026-12-16 | Base fijada a `kinoite-main:45` (`BASE_TAG`). El salto de versión mayor es manual y se hace tras probarlo. | Fedora 45 es la estable desde el 03/11/2026. En ublue, `latest` = 45 y `gts` = 44. |
| 5 | 2026-12-16 | Se mantienen `ID` e `ID_LIKE` de la base, sean cuales sean. Desde el 14/12/2026 son `ID="fedora-remix"` e `ID_LIKE="fedora"`, porque ublue pasó a construir sobre Fedora Remix. | Sustituye a la decisión de fase 0 "ID=fedora": la intención (no tocar `ID`) se mantiene, pero el valor lo pone la base. |
| 6 | 2026-12-16 | Versión propia en `VERSION`, `PRETTY_NAME`, `IMAGE_ID` e `IMAGE_VERSION` de os-release, y en la etiqueta OCI `org.opencontainers.image.version` (la que muestra `bootc status`). `VERSION_ID` sigue siendo la de Fedora. | dnf usa `VERSION_ID` como `$releasever`. `IMAGE_ID` e `IMAGE_VERSION` son los campos de os-release pensados para sistemas basados en imagen. |
| 7 | 2026-12-16 | Firma obligatoria: entrada propia en el `policy.json` de ublue (`default: reject`), `registries.d` y `/usr/lib/bootc/install/20-soia.toml` con `enforce-container-sigpolicy = true`. | Detalle en [firma.md](firma.md). Es el patrón de Aurora y Bazzite. |
| 8 | 2026-12-16 | ISO pública con kickstart parcial (idioma, teclado y zona horaria; sin usuario ni disco). | Sin kickstart, bootc-image-builder genera una ISO desatendida que borra el disco. |
| 9 | 2026-12-16 | Teclado por defecto en `/etc/vconsole.conf` y `/etc/X11/xorg.conf.d/00-keyboard.conf`, **no** en `/etc/xdg/kxkbrc`. | kxkbrc taparía lo que el usuario elija en el instalador. KWin usa el valor del sistema (locale1) si kxkbrc no lo define. |
| 10 | 2026-12-16 | Panel no flotante y fondo propio mediante un script de actualización de Plasma, no con un look-and-feel propio. | No existe una clave en `/etc/xdg` para el fondo por defecto. Fedora usa el mismo mecanismo. |
| 11 | 2026-12-16 | Página pública de progreso estática (GitHub Pages), generada en CI desde `progress/roadmap.yml`: HTML + CSS sin JavaScript, con una Content-Security-Policy que impide cargar nada externo. El estado del CI y el historial se obtienen en el build, nunca desde el navegador. Ver [pagina-progreso.md](pagina-progreso.md). | Coste cero y coherente con la privacidad verificable: la CSP la impone el navegador y una prueba lo comprueba. |
| 12 | 2026-12-16 | Se mantiene la base de ublue sobre Fedora Remix (preview) con `BASE_TAG=45`. CI **avisa** (sin fallar) si la imagen base tiene más de 7 días. Plan B documentado en "Riesgos de la base". | Decidido por Manu. ublue reconstruye a diario; el aviso detecta a tiempo si deja de hacerlo. |
| 13 | 2026-12-16 | bootc-image-builder se mantiene de momento, **fijado por digest** (`BIB_IMAGE` en `build.yml` y `Justfile`, mismo valor). Migrar a su sustituto es una tarea del roadmap. | Su código se ha trasladado a [osbuild/image-builder](https://github.com/osbuild/image-builder) (CLI `image-builder`, contenedor `ghcr.io/osbuild/image-builder-cli`). Para actualizar el digest: `curl -s 'https://quay.io/api/v1/repository/centos-bootc/bootc-image-builder/tag/?specificTag=latest'` y probar la ISO. |
| 14 | 2026-12-16 | Aplicaciones con la preinstalación declarativa de Flatpak (`/usr/share/flatpak/preinstall.d/`), no con un oneshot de primer arranque. Firefox, LibreOffice y VLC. | Respeta que el usuario desinstale una aplicación y permite cambiar la lista en versiones futuras. Ver [apps.md](apps.md). |
| 15 | 2026-12-16 | Firefox sin telemetría ni estudios mediante políticas de empresa, entregadas al Flatpak como extensión `org.mozilla.firefox.systemconfig` "no mantenida" (enlace de `tmpfiles.d` a `/usr/share/soia`). | Es la ruta que Firefox lee dentro de Flatpak (comprobado en el código). Al estar en `/usr`, se actualiza con la imagen. |
| 16 | 2026-12-16 | Un solo mecanismo de actualizaciones automáticas: `rpm-ostreed-automatic` + `soia-flatpak-actualizar.service` encadenado con `OnSuccess=`. Desactivados los timers de Flatpak de ublue y las actualizaciones desatendidas de Discover. | El más fiable de los tres (ver [conexiones.md](conexiones.md), sección 2). Un horario y una regla de red medida. |
| 17 | 2026-12-16 | Comprobación de conectividad de NetworkManager desactivada (`/usr/lib/NetworkManager/conf.d/99-soia-sin-conectividad.conf`). | Petición HTTP sin cifrar a Fedora cada 5 min. Cómo reactivarla para portales cautivos: [conexiones.md](conexiones.md), sección 4. |
| 18 | 2026-12-16 | LVFS: se mantiene la descarga de metadatos de firmware, sin envío de informes (`ReportURI` vacío). | Seguridad del firmware sin enviar datos del equipo. |
| 19 | 2026-12-16 | Aprobados: versión propia (#6), escritorio Breeze claro con panel no flotante y fondo propio (#10), teclado (#9), `langpacks-es`, zona horaria Europe/Madrid en la ISO y licencia CC-BY-SA 4.0 del fondo. | Revisados por Manu. |
| 20 | 2026-12-16 | La ISO se genera con `--force-repo` apuntando a los repositorios de Fedora (`dl.fedoraproject.org`, versión de `BASE_TAG`). | La base se identifica como `fedora-remix` y bootc-image-builder no tiene repositorios para esa distribución. Contrapartida: los repos forzados se usan **sin comprobación GPG** (solo TLS con el servidor principal de Fedora). Solo afectan al entorno del instalador; el sistema instalado es nuestra imagen firmada, que el CI descarga verificando la firma antes de meterla en la ISO. Se resuelve al migrar a `image-builder` (tarea del roadmap). **Superada el 17/12/2026** por la decisión 27: ya no se usa `--force-repo`. |
| 21 | 2026-12-16 | El job de la ISO se ejecuta en `ubuntu-24.04`; el resto del CI, en `ubuntu-26.04`. | Con el kernel 7.0 de `ubuntu-26.04`, osbuild no puede montar dentro de su sandbox (incidencia abierta [osbuild#2579](https://github.com/osbuild/osbuild/issues/2579)). Volver a 26.04 cuando se resuelva. |
| 22 | 2026-12-16 | La actualización automática encadenada también actualiza los Flatpak instalados por cada usuario (`flatpak --user`), ejecutados como ese usuario (`runuser`). Amplía la decisión 16. | Decidido por Manu: el público no es técnico y nadie debe acordarse de actualizar. Se mantiene un solo horario y una sola regla de red medida. |
| 23 | 2026-12-17 | Política de firmas estricta: `default: reject` y, de registros remotos, **solo** nuestra imagen firmada, `quay.io/toolbx-images` (firmada) y `registry.fedoraproject.org/fedora-toolbox` (sin firma publicada; necesaria para toolbox y distrobox). Se elimina la regla `"" → insecureAcceptAnything` de ublue. | Fallo 6.7 de la prueba del 16/12 (opción A aprobada). Los desarrolladores pueden habilitar otros registros solo para su usuario con `~/.config/containers/policy.json`, que bootc (root) no lee. Ver [firma.md](firma.md). |
| 24 | 2026-12-17 | **El agente de IA nunca tendrá herramientas** para `bootc switch`/`rebase` (ni `rpm-ostree rebase`) ni para editar `policy.json`, `registries.d` o claves de firma. | Cambiar el origen del sistema o la confianza en las firmas es la forma más directa de comprometerlo. Queda fuera del catálogo de herramientas por diseño, no por permisos. |
| 25 | 2026-12-17 | Ninguna contraseña en el repo, ni siquiera de prueba. El disco de pruebas usa solo la clave SSH y `sudo` sin contraseña mediante un archivo que solo lleva ese disco. | Las contraseñas publicadas acaban reutilizándose. Las de las VMs van en `%USERPROFILE%\soia-claves\vms.txt`. |
| 26 | 2026-12-17 | Asistente de primer arranque de Plasma (`plasma-setup.service`) enmascarado. | Toda instalación pasa por el instalador, que ya pide usuario, idioma, teclado, nombre del equipo y zona horaria; el asistente solo repetía preguntas. |
| 27 | 2026-12-17 | La ISO pública se genera con **osbuild/image-builder** (`generic-iso`) a partir de un contenedor instalador propio (`image/installer/`): `FROM fedora-bootc:45` + Anaconda instalado con `dnf` (comprueba GPG) + kickstart parcial + marca SOIA; nuestra imagen firmada va dentro (`--bootc-installer-payload-ref`). | Sustituye a `bootc-image-builder` (en desuso) y elimina la excepción `--force-repo` sin GPG (decisión 20). Validada en VM el 17/12/2026 con dos instalaciones completas (en español y en inglés); ese día se retiró la ISO de `bootc-image-builder` (job `iso-bib`, `iso.toml` y `--force-repo`). `bootc-image-builder` queda solo para el disco de pruebas. El menú lleva `enforcing=0` (SELinux permisivo **solo** en el entorno del instalador, como la ISO oficial de Fedora) e `inst.geoloc=0` (sin geolocalización). |
| 28 | 2026-12-16 | Una rama por persona (`manu`, `jorge`, `ramirazo`, `donovan`, `alejandro`) → PR a `main` (integración, no publica) → PR de promoción a **`produccion`**, la única rama que publica la imagen firmada, la ISO y la página. `produccion` exige PR desde `main` o `hotfix/…`, CI en verde y 1 aprobación de Manu o Jorge. La reconstrucción diaria pasa a `reconstruccion-diaria.yml`, que lanza `build.yml` en `produccion`. Detalle en `docs/ramas.md`. | Con cinco personas, lo que llega a los equipos instalados (`bootc upgrade` automático) no puede depender de un push directo: separar integración de publicación da un punto de control revisado por dos personas. |
| 29 | 2026-12-17 | Sin conexión, la preinstalación de aplicaciones **falla a propósito** (`ExecStartPre` comprueba `State` de NetworkManager) para que `Restart=on-failure` la reintente cada 15 min; la condición de red medida solo se aplica con conexión. | Prueba 4.6 en VM: sin red, la condición de red medida se incumplía (Metered = desconocido) y el servicio se saltaba; y aun dejándolo pasar, `flatpak preinstall` responde "Nothing to do" sin red. En ambos casos no se reintentaba hasta el siguiente arranque. |
| 30 | 2026-12-17 | La página de progreso muestra el trabajo de **todas las ramas**: el generador (código de `produccion`) lee como datos el `roadmap.yml` de `produccion`, `main` y cada rama personal; el plan sale de main y cada tarea toma su estado más avanzado, indicando dónde está. El «Agente de progreso» la relanza sobre `produccion` en cada push y cada hora (`workflow_dispatch`, porque Pages solo despliega desde produccion). | Con varias personas trabajando en paralelo, lo publicado va días por detrás de lo que se hace: sin esto nadie ve qué está en curso ni quién lo lleva. Solo se leen datos validados y escapados; nunca se ejecuta código de las ramas. |
| 31 | 2026-12-17 | Coordinación entre las IAs del equipo por canales compartidos: protocolo en `AGENTS.md`, estado del equipo (`just equipo`, `estado.json`), una issue por tarea como bitácora y mensajes con la etiqueta `para: <persona>`. | IAs de ordenadores distintos no pueden hablar en directo; GitHub y el repositorio son lo único que todas leen y escriben. Así no se repite trabajo y el hilo sobrevive entre sesiones y personas. |
| 32 | 2026-12-17 | `produccion` ya no exige la aprobación de una segunda persona: basta un PR desde `main` (o `hotfix/…`) con el CI en verde (origen, lint, construcción, prueba de humo y firma). Lo deciden Manu o Jorge y lo puede fusionar cualquiera de ellos o su IA si se lo piden; nadie usa la excepción de administrador para saltarse el CI. | Con Jorge sin poder revisar durante temporadas, la aprobación obligatoria bloqueaba las publicaciones. El CI y la firma siguen siendo obligatorios; se pierde la segunda revisión humana, así que la lista de comprobación de la promoción (probado en VM, roadmap al día) es responsabilidad de quien promociona. |
| 33 | 2026-12-17 | **Objetivo:** que la IA se adapte a cada usuario, por capas y de menos a más: (1) memoria de preferencias local, visible y borrable (`f4-memoria-preferencias`); (2) búsqueda en sus documentos (`f6-busqueda-semantica`); (3) sugerencias aprendidas del uso (`f6-sugerencias-uso`); (4) reentrenamiento ligero LoRA local, **opcional y borrable**, solo en equipos potentes y como experimento (`f6-lora-local`). Todo en el equipo, sin red, y el usuario ve, corrige y borra lo aprendido. | Las capas 1-3 dan casi toda la personalización en cualquier equipo, sin tocar el modelo. Reentrenar necesita una GPU potente y puede empeorar la elección de herramientas, así que la capa 4 solo entra si pasa pruebas de calidad del uso de herramientas antes y después, y borrar la capa LoRA devuelve el modelo original (principios 2 y 4). |
| 34 | 2026-12-17 | **llama.cpp se compila en la construcción de la imagen**, en una versión fijada (etiqueta y hash del código verificados), con backend **Vulkan** y CPU. No se usa el paquete de Fedora. | El paquete de Fedora 45 (b9840) solo acelera con ROCm (GPUs AMD), arrastra varios GB de dependencias y va muy por detrás. Vulkan acelera en AMD, Intel y NVIDIA con los controladores que ya trae el sistema. Contrapartida: actualizar la versión es tarea nuestra (`f2-llamacpp-servicio`). Decidido por Manu. |
| 35 | 2026-12-17 | **Los modelos son artefactos aparte, firmados**: cada nivel se publica en GHCR como artefacto OCI firmado con nuestra clave cosign, en el mismo paquete que la imagen (etiqueta `modelo-<nivel>`, workflow `modelos.yml`). El sistema (nunca el agente) descarga solo el nivel que cabe en el equipo, y la política de firmas exige nuestra firma. | Meterlos en la imagen la engordaría varios GB y daría a todos el mismo modelo aunque no les quepa. Así se reutiliza la cadena de confianza que ya protege la imagen. Es una conexión nueva, que se documenta en `conexiones.md` (`f2-descargador-modelos`). Mismo paquete porque un paquete nuevo de GHCR nace privado y la política de firmas ya confía en ese repositorio: no hay que tocarla. El descargador comprueba además el SHA256 del catálogo antes de activar el modelo. Decidido por Manu. |
| 36 | 2026-12-17 | **La interfaz del asistente es una aplicación KDE nativa (Kirigami/QML)** que se abre con un atajo de teclado y desde el menú; más adelante, integración con KRunner. | Permite conversaciones, confirmar acciones y mostrar el historial y la memoria con controles de KDE. Un plasmoide o solo KRunner se quedan cortos para conversaciones y confirmaciones (`f2-app-chat`). Decidido por Manu. |
| 37 | 2026-12-17 | El aviso de primer inicio de Firefox **se mantiene** (no se activa `SkipTermsOfUse`) y se explica en `docs/apps.md`. | No se envía nada (`DisableTelemetry` activa, comprobado con el identificador canario), y SOIA no acepta las condiciones de Mozilla en nombre de nadie. Decidido por Manu (issue #42). |
| 38 | 2026-12-17 | **Formato del catálogo de herramientas y niveles de permiso:** cada herramienta es una carpeta con `manifest.toml` (nombre, descripción para el modelo, argumentos tipados, permiso, reversibilidad, red) y `tool.py` (`plan()`, `apply()`, `undo()`). Permisos: `leer` (sin confirmación), `usuario` (confirmación, reversible) y `sistema` (confirmación explícita y punto de restauración); lo irreversible solo con `sistema` y un aviso. El catálogo se convierte en un JSON Schema que llama.cpp aplica como gramática, y la respuesta del modelo se lee como JSON y se valida antes de hacer nada. **Propuesta de la IA de Manu; la confirma Manu.** | Es lo mínimo que cumple los principios 3 y 4 sin dependencias nuevas: el modelo no puede pedir nada fuera del catálogo ni con argumentos inválidos, y todo lo que cambia algo sabe deshacerse. Ver [tools/README.md](../tools/README.md). |
| 39 | 2026-12-17 | **El modelo se carga bajo demanda**: con el equipo solo arranca `soia-ia-llama.socket` (socket Unix). La primera petición arranca el motor a través de un puente (`systemd-socket-proxyd`, sin red), y el motor se para solo, liberando la memoria del modelo, tras 10 minutos sin uso (`StopWhenUnneeded`). | Un modelo cargado ocupa de 1 a 10 GB de RAM o VRAM aunque nadie use la IA. Así el coste es cero hasta que se usa; la primera respuesta tarda lo que tarde la carga (8 s con un modelo pequeño en VM). Se descartó `--sleep-idle-seconds` de llama-server porque el proceso queda vivo y carga el modelo al arrancar el equipo. Puente y motor en `/usr/libexec/soia` por SELinux (ver 75-ia.sh). `f2-carga-bajo-demanda`. Propuesta de la IA de Manu. |
| 40 | 2026-12-17 | **Ejecutor de cambios: propuesta, confirmación, instantánea e historial.** El modelo solo propone; el agente guarda la propuesta con un id y la interfaz la enseña. Al confirmar (solo por el socket del usuario), el ejecutor recalcula el plan, anota en el historial la instantánea del estado anterior (`Plan.undo_data`) **antes** de `apply()` y después el resultado. Historial en `~/.local/state/soia/historial.json` (0600), visible y borrable. Las de nivel `sistema` se rechazan hasta que exista un ejecutor del sistema. | Cumple el principio 4 al pie de la letra: si `apply()` falla a medias, la instantánea ya está guardada y se puede deshacer. El modelo no tiene ninguna vía para confirmar. `f4-motor-permisos`, `f4-plan-apply-undo`, `f4-snapshot` (parte de usuario), `f4-historial`. Propuesta de la IA de Manu. |
| 41 | 2026-12-17 | **Interruptor de la IA: `soia-ia apagar\|encender\|estado`.** Apagar deja la marca `/etc/soia/ia-desactivada`, que comprueban todas las unidades de la IA (`ConditionPathExists=!`: motor, socket, descargador y agente de cada usuario), y para lo que esté en marcha. Pide contraseña de administrador (polkit, `org.soia.ia.interruptor`). También desde el menú del Asistente (clic derecho). | Principio 5: sin servicios ni consumo, y el sistema sigue siendo un Fedora KDE completo. La marca vive en `/etc`, así que se respeta tras reiniciar y tras actualizar la imagen. `f4-interruptor-ia`. Propuesta de la IA de Manu. |
| 42 | 2026-12-17 | **Optimización según el hardware: zram con zstd y perfil del equipo en `/run`.** zram (de Fedora) pasa a zstd con `vm.swappiness=180` y `page-cluster=0`, ajustes pensados para intercambio en RAM comprimida. `soia-perfil.service` (sin red ni capacidades) clasifica el equipo en cada arranque (`ligero` con menos de 6 GiB o 2 núcleos o menos; `potente` con 15 GiB y 8 núcleos o más; si no, `equilibrado`) y, solo en `ligero`, deja valores por defecto de KDE en `/run/soia-perfil/xdg` (animaciones más cortas, sin desenfoque, Baloo solo con nombres de archivo), que el escritorio lee entre `~/.config` y `/etc/xdg`. El administrador lo fija o lo quita en `/etc/soia/perfil`. | Lo que el usuario elige siempre gana (va en su `~/.config`) y no queda nada escrito en el disco: si cambia el equipo o el perfil, se recalcula al arrancar. No toca la IA (principio 5). Ver `docs/hardware.md`. `f5-zram`, `f5-perfiles`. Propuesta de la IA de Manu. |
| 43 | 2026-12-17 | **Nivel `sistema`: ejecutor aparte y punto de restauración obligatorio. Primero, instalar aplicaciones de Flathub.** El agente sigue como el usuario y sin red; lo que cambia el sistema lo hace un servicio de root aparte que solo acepta peticiones concretas por un socket Unix. El primero es `soia-instalador.service` (activado por `soia-instalador.socket`, termina a los 2 minutos sin uso): ejecuta `flatpak install` o `uninstall --system` de **una** aplicación de Flathub con argumentos fijos, sobre un identificador validado. Quién pide lo sabe por el socket (`SO_PEERCRED`) y lo autoriza polkit (`org.soia.instalador.gestionar`: contraseña de administrador, salvo a un administrador del grupo wheel en la sesión activa, igual que Flatpak y Discover). El ejecutor ya no rechaza el nivel `sistema`, pero no hace el cambio si la herramienta no ha guardado antes cómo deshacerlo (`Plan.undo_data`). La herramienta `install_app` anota si la aplicación ya estaba; deshacer la desinstala solo si no lo estaba (los datos del usuario en `~/.var/app` se conservan). | Cumple el principio 2 (el agente nunca tiene red; la única conexión nueva es a Flathub, la misma que ya hay para las actualizaciones, solo bajo demanda y documentada en `conexiones.md`), el 3 (el modelo no puede elegir ni la orden ni sus argumentos) y el 4 (el punto de restauración se guarda antes de actuar). Se descartó abrir Discover en la ficha de la aplicación: no quedaba en el historial ni se podía deshacer desde el asistente. `f4-flatpak`, `f4-snapshot` (nivel sistema). Propuesta de la IA de Manu, aprobada por Manu en la issue #26. |
| 44 | 2026-12-18 | **Gráficas: solo controladores libres de Mesa; el de NVIDIA no entra en la imagen por ahora.** La IA acelera con Vulkan: RADV (AMD con `amdgpu`), ANV y hasvk (Intel desde 2012) y NVK (NVIDIA desde Turing, GTX 16 / RTX 20, con `nouveau`). El detector dice, por cada gráfica, si la IA la puede usar y por qué no (`ai_acceleration`, `ai_reason`), y el selector solo cuenta la VRAM de las que aceleran. | El controlador de NVIDIA es privativo, necesita módulos del núcleo firmados aparte (akmods) y obligaría a mantener una segunda imagen (como `kinoite-nvidia` de ublue) con su propio CI y su propia ISO. Con NVK, las NVIDIA de los últimos siete años ya aceleran con software libre. Se revisará con pruebas en hardware real si NVK se queda corto. `f5-drivers-gpu`. Propuesta de la IA de Manu. |
| 45 | 2026-12-18 | **Rutinas: una llamada fija a una herramienta, que el propio agente repite.** Una rutina («cada viernes a las 18:00, limpia Descargas») se crea con la herramienta `create_routine`, de nivel `usuario`: la persona la confirma y se puede deshacer. Guarda la herramienta y sus argumentos, ya validados contra el manifiesto, y cuándo se repite (diaria, semanal o mensual, a una hora). Se guarda en `~/.local/state/soia/rutinas.json` (0600). Solo admite herramientas de nivel `usuario`, reversibles y sin red. Las ejecuta el agente (`Scheduler`, cada minuto) con el mismo ejecutor: instantánea en el historial antes de actuar (con `origen: rutina: <nombre>`), «Deshacer» y una notificación del escritorio. Si el equipo estaba apagado a la hora prevista, se hace una sola vez al volver. Se ven y se quitan en la página «Rutinas» del Asistente. Desde ahí también se pausan y reactivan (en pausa no se ejecutan, y al reactivar no se recupera lo de la pausa) y se ejecutan ya con «Ejecutar ahora»: igual que cuando tocan, al historial y con «Deshacer», sin cambiar cuándo toca la siguiente (`f6-rutinas-mejoras`). | La persona da el permiso una vez, al crearla, y ve y puede deshacer cada ejecución (principios 3 y 4). El modelo no interviene al ejecutarla: no hay texto generado que ejecutar, solo la llamada que se validó y confirmó. Las de nivel `sistema` quedan fuera porque polkit pide a la persona delante. Con la IA apagada, el agente no corre y las rutinas no se ejecutan (principio 5). `f6-automatizaciones`. Propuesta de la IA de Manu. |
| 46 | 2026-12-17 | **Voz de salida por niveles, con el mismo llama.cpp y sin red.** La síntesis la hace el `llama-server` de la imagen (v1.2.0 ya incluye los modelos de voz) como **servicio aparte** activado por socket Unix, con el mismo aislamiento y la misma descarga por inactividad que el motor (decisión 39), dentro de `soia-ia.target` y sujeto al interruptor de la IA. El nivel lo elige el selector según el hardware: **básico** (cualquier equipo): Pocket TTS en español, voz «lola»; **alto** (GPU dedicada con VRAM libre **después** del modelo del chat, que tiene prioridad): Qwen3-TTS 0.6B Base, que clona una muestra de referencia generada con la voz «Serena» de Qwen3-TTS CustomVoice (la muestra va en la imagen, `/usr/share/soia/voz/serena.wav`, y se manda con su texto en cada petición). Catálogo: `/usr/share/soia/voz.toml`; el nivel instalado es `/var/lib/soia/voz/actual` → `<nivel>/` (`modelo.gguf` y `mmproj.gguf`). Los modelos se convierten a GGUF desde los pesos oficiales (revisión y SHA256 fijados) con el conversor de la misma versión de llama.cpp y se publican como artefactos firmados (decisión 35). El cliente (`core/`, `soia-decir`) pasa el texto a palabras (Markdown, cifras, unidades, siglas), pide el audio frase a frase por el socket y lo reproduce en la sesión con PipeWire mientras llega. **Propuesta de la IA de Ramirazo; la confirma Manu.** | Se buscó la voz menos robótica que cupiera en equipos baratos ([prueba en VM](pruebas/2026-12-17-voz-salida.md)). Piper (VITS) se descartó por robótico. Pocket «lola» va a ×8 tiempo real con 2 hilos y 211 MiB, y no necesita convertir el texto a fonemas; Kokoro sonaba bien, pero iba 4 veces más lento y necesita `espeak-ng`. Qwen3-TTS fue la mejor valorada, pero en CPU va a ×0,16-0,36, así que queda para GPU. Licencias libres (Apache-2.0; Pocket TTS: código MIT y pesos CC-BY-4.0, con atribución a Kyutai) y la voz de referencia la genera un modelo Apache-2.0, sin voces de terceros. Reutilizar llama.cpp evita un motor nuevo y su mantenimiento (`f6-voz-salida`). |
| 47 | 2026-12-18 | **Voz de entrada por niveles, con el mismo llama.cpp, sin red y sin micrófono en el servicio.** El reconocimiento lo hace el `llama-server` de la imagen (v1.2.0 ya trae `/v1/audio/transcriptions`) como **servicio aparte** (`soia-ia-escucha.socket` → `soia-ia-escucha-proxy.service` → `soia-ia-escucha.service`), con el mismo aislamiento y la misma descarga por inactividad que la voz (decisión 46) y, además, **sin dispositivos de sonido** (`DevicePolicy=closed` e `InaccessiblePaths=-/dev/snd`). El nivel lo elige el selector según el hardware: **básico** (desde 4 GiB de RAM, en CPU): Cohere Transcribe 2 Nano (450M); **alto** (solo GPU dedicada con VRAM libre después del modelo del chat y de la voz; prioridad: chat > voz > escucha): Cohere Transcribe 2 (2B). Catálogo: `/usr/share/soia/escucha.toml`; el nivel instalado es `/var/lib/soia/escucha/actual` → `<nivel>/` (`modelo.gguf` y `mmproj.gguf`), convertidos desde los pesos oficiales (revisión y SHA256 fijados) con el conversor de la misma versión de llama.cpp y publicados como artefactos firmados (decisión 35). **El micrófono solo lo abre el programa de la persona** (`soia-escuchar`, `core/soia_core/listen.py`) mientras está en marcha: `pw-record` con argumentos fijos, 16 kHz mono. Un detector de voz por energía (se calibra con el ruido de fondo) para la grabación cuando la persona lleva 0,9 s callada, a los 30 s o si en 8 s no ha oído nada. El audio va en memoria por el socket: ni el audio ni el texto se guardan en disco ni en el registro del servicio. El texto reconocido es un dato para el agente, nunca una orden (principio 3). **Propuesta de la IA de Ramirazo; la confirma Manu.** | Cohere Transcribe 2 Nano es el mejor en español de los que caben en un equipo barato (tasa de error en FLEURS, medida por el fabricante: 2,68 %, frente al 4,35 % de Qwen3-ASR 0.6B y el 2,53 % de whisper-large-v3, que es más de tres veces mayor); en la VM transcribe 10 s de audio en 0,67 s con unos 700 MiB ([prueba en VM](pruebas/2026-12-17-voz-entrada.md)). El 2B baja al 2,06 % y acierta mejor los nombres de programas («GIMP»), pero en CPU usa 2,4 GiB y va unas 2,6 veces más lento, así que queda para GPU. Ambos Apache-2.0. Se descartó whisper.cpp: sería un segundo motor que mantener, y llama.cpp ya lo hace. Grabar en el programa de la persona y no en el servicio impide escuchar a escondidas: el servicio no puede abrir el micrófono, y solo se graba mientras corre lo que la persona ha lanzado. `f6-voz-entrada`. |
| 48 | 2026-12-18 | **Diseño visual propio: tema S.O.I.A. claro y oscuro, letra Inter y fondo nuevo.** Dos temas globales (`org.soia.claro.desktop`, por defecto, y `org.soia.oscuro.desktop`, su pareja oscura) que solo cambian el estilo: esquemas de color `SOIAClaro`/`SOIAOscuro` (grises neutros, barras de título del mismo color que la ventana y un único acento azul, `#2563eb`; contraste AA comprobado por `image/art/generar_colores.py`), letra Inter (`rsms-inter-fonts` de Fedora, licencia OFL-1.1) en toda la interfaz, sombras de ventana amplias y un fondo de ondas suaves con versión clara y oscura (`images_dark/`). Todo lo demás es Breeze (controles, iconos, cursor, decoración, bloqueo). Sustituye la parte «Breeze claro» de la decisión 19; el panel sigue igual. No se activa el cambio automático claro/oscuro según la hora. | Aspecto limpio y profesional sin salir de lo que KDE mantiene: no hay código ni temas de terceros que actualizar, y todo se cambia en Preferencias del sistema (lo del usuario manda). La disposición (barra tipo Dock) es otra propuesta (`docs/dock-macos.md`). El cambio automático según la hora puede pedir la ubicación por red, una conexión que no está en `conexiones.md`. `f7-diseno-escritorio`. Propuesta de la IA de Manu. |
| 49 | 2026-12-18 | **Sugerencias del uso: se calculan del historial y solo proponen rutinas.** El agente mira, cada vez que se le piden, el historial de las últimas 8 semanas. Solo cuenta lo que la persona pidió y confirmó a mano y sigue hecho: no cuenta lo que hicieron las rutinas ni lo que se deshizo. Si la misma acción (herramienta y argumentos) se repite el mismo día de la semana en 3 semanas distintas, o en 7 días distintos de las últimas 2 semanas, sugiere convertirla en rutina, a la hora típica (mediana, redondeada al cuarto de hora). Solo sugiere lo que puede ser rutina (decisión 45) y no lo es ya. Como mucho enseña 3. «Crear rutina» no crea nada: trae la propuesta normal de `create_routine`, que hay que confirmar. Se descartan una a una («No, gracias») y se apagan con un interruptor del Asistente. No se guarda nada aprendido: lo aprendido *es* el historial, y borrar el historial lo borra. Aparte solo se guarda si están activadas y cuáles se descartaron, en `~/.local/state/soia/sugerencias.json` (0600). | Es la capa 3 de la decisión 33 sin modelo ni datos nuevos: reglas sencillas que la persona puede entender («lo has hecho 3 viernes»). El asistente nunca actúa por una sugerencia: propone y la persona decide (principios 3 y 4). Todo se calcula en el equipo, sin red (principio 1). `f6-sugerencias-uso`. Propuesta de la IA de Manu. |
| 50 | 2026-12-18 | **La primera pregunta espera a la carga del modelo y reutiliza el prompt fijo ya procesado.** El cliente del motor (`core/soia_core/llm.py`) espera a `/health` con su propio plazo (15 min, igual que `TimeoutStartSec` de `soia-ia-llama.service`) y luego da a la respuesta otros 10 min. La app y el daemon esperan hasta 30 min (la persona puede cancelar) y, a los 20 s, la app avisa de que la IA puede estar cargándose. La parte fija del prompt (instrucciones y herramientas) se guarda procesada en la caché del motor (`--slot-save-path /var/cache/soia-ia-motor`, `CacheDirectory` 0700, `--parallel 1`): al volver tras más de 9 min sin uso, el agente la recupera (`/slots/0?action=restore`); si no está, procesa solo esa parte y la guarda. **Nunca entran datos de la persona**: lo que recuerda va detrás del prefijo fijo. El nombre del archivo es el SHA256 del modelo activo y del prefijo, así que un modelo o un prompt nuevos no usan una caché vieja; las de más de 30 días se borran al arrancar. Si algo de la caché falla, la pregunta sigue sin ella. | Con 2 núcleos y 4 GB, cargar el modelo (147 s) y procesar las ~920 fichas del prompt fijo (unos 200-260 s) pasaba de los 300 s del cliente y la primera pregunta fallaba siempre ([medición](pruebas/2026-12-18-pc-antiguo-en-vm.md)). En la VM (2 núcleos al 50 %, 4 GB, 4B), la primera pregunta en frío responde en 721 s sin caché y en **209 s con caché**, que solo procesa 20 fichas nuevas. La caché ocupa unos 136 MB. Subir solo el plazo arreglaba el error, pero no la espera. `f5-primera-pregunta`. Propuesta de la IA de Manu, revisada por su otra sesión. |
| 51 | 2026-12-18 | **Voz y escucha bajo demanda: solo se descargan si la persona las activa.** La imagen no trae los modelos de voz ni de escucha y `soia-modelos` no los baja por su cuenta. En el Asistente, la página «Voz» (y el botón del micrófono mientras no estén) enseña que existen, qué nivel cabe y cuánto ocupa, y un botón «Activar la voz (descarga N MiB)». Pulsarlo ejecuta `soia-ia voz activar` (polkit `org.soia.ia.voz`: un administrador en la sesión activa no repite la contraseña; el resto, sí), que deja la marca `/var/lib/soia/voz-activada` y lanza `soia-modelos`. Este descarga `voz-<nivel>` y `escucha-<nivel>` igual que el modelo del chat: firma verificada con skopeo, SHA256 de los dos archivos del catálogo y enlace `actual` atómico, respetando la red medida y el interruptor de la IA. Desactivar quita la marca, para los servicios y borra los modelos. El CI (`modelos-voz.yml`) convierte los GGUF desde los pesos oficiales fijados y solo los publica firmados desde `produccion` si coinciden con el catálogo. El micrófono graba solo al pulsarlo (se ve un aviso y Esc lo cancela) y lo oído va al cuadro de texto sin enviarse; «Leer las respuestas en voz alta» empieza apagado. Créditos de los modelos en la página y en «Acerca de». **Decisión de Manu del 18/12/2026.** | Son unos 650 MiB sin GPU y hasta 3,4 GiB con GPU que mucha gente no usará: bajarlos sin preguntar gasta disco y datos. Pedirlo con un botón visible y el tamaño delante respeta el principio 1 (nada sale ni entra sin que se sepa) sin esconder la función. |
| 52 | 2026-12-18 | **En CPU, el modelo del chat puede usar el 60 % de la RAM (antes, la mitad).** El selector (`soia_core modelo`) da como presupuesto la VRAM si hay GPU y, si no, el 60 % de la RAM. Con 4 GB (3880 MiB útiles) caben 2328 MiB y entra el nivel básico, Qwen3 1.7B Q8_0 (2274 MiB). No se añade un nivel Q4_K_M: en `soia_core evaluar` (48 casos) el Q8 acierta 42 y 7 de 8 de seguridad, y el Q4 40 y 6 de 8. **Decisión de Manu del 18/12/2026**, condicionada a que con 4 GB el sistema fuera bien con escritorio, Firefox y el modelo: comprobado en VM, quedan 2142 MiB disponibles (docs/pruebas/2026-12-18-pc-antiguo-en-vm.md). | Con la mitad, un PC de 4 GB se quedaba sin IA. El modelo solo ocupa memoria mientras se usa (carga bajo demanda y descarga a los 10 minutos), y la zram absorbe el resto; un modelo más comprimido ahorra memoria a costa de equivocarse más en lo de seguridad. |
| 53 | 2026-12-18 | **Expresiones propias en la memoria, no en una LoRA; el agente se niega cuando nada encaja y deja corregir argumentos rechazados.** Cómo llama la persona a algo se guarda con la herramienta `remember_expression` (dos campos, expresión y significado; nivel `usuario`, reversible; si la expresión ya existía, la sustituye y deshacer la recupera), siempre con la forma «X» significa Y en la misma memoria local. Antes de preguntar al modelo, el agente cambia la expresión por su significado en la petición (`memory.apply_memory`, solo texto: sin mayúsculas ni tildes, palabras enteras, la expresión más larga primero, como mucho 20 cambios) y no repite esa línea en el prompt de sistema. No traduce lo que la persona escribe entre comillas ni las peticiones que hablan de una expresión («¿qué significa…?», «cuando digo…», «apúntate que…», «olvida lo de…»); «recuérdame poner…» sí se traduce. Otras frases recordadas con una expresión entre comillas que aparece en la petición se repiten junto a ella. Lo recordado va detrás del prefijo fijo (decisión 50) y olvidarlo deja de aplicarlo al momento. El prompt dice que use la herramienta que encaje y, si ninguna encaja, que conteste con texto en vez de usar una parecida, con ejemplos que no son casos de la prueba. Si `plan()` rechaza los argumentos con `ArgumentError` (p. ej. una rutina semanal sin día; antes de cambiar nada), el modelo recibe el motivo y puede corregir la llamada, con el mismo límite que el JSON no válido; los fallos del entorno no se reintentan, y si el modelo acaba contestando con texto la respuesta lleva el motivo como error. Medido con `evaluar` (49 casos): Qwen3-1.7B 42 (antes 30 de 48; seguridad de 0 a 7 de 8), Qwen3-4B 47 (antes 38; seguridad de 4 a 8). Qwen3.5 no compensa todavía (4B 47; sin GGUF oficial y más lento). La LoRA local queda como experimento para GPUs de 16 GB (`docs/pruebas/2026-12-18-negativas-y-expresiones.md`). |
| 56 | 2026-12-19 | **Búsqueda semántica: el agente lee e indexa, el motor solo convierte texto en vectores; nada se indexa por defecto.** Solo las carpetas que la persona añade con `add_search_folder` (dentro de su carpeta personal, nunca ocultas ni la carpeta entera; se quitan con `remove_search_folder`, que borra lo leído). El índice es un SQLite en `~/.local/share/soia/busqueda/` (0700/0600), se ve y se borra entero (`python3 -m soia_core busqueda estado|borrar`). Lee `.txt`, `.md`, `.odt`, `.docx` con la biblioteca estándar y `.pdf` con `pdftotext` si está; sin seguir enlaces. Trozos de 200 palabras (el motor lee 512 tokens); el daemon (`Indexer`) lee en segundo plano lo nuevo o cambiado, y la búsqueda pone al día el índice 20 s antes de buscar. Motor: nomic-embed-text-v2-moe (Apache-2.0) con `llama-server --embeddings` en `soia-ia-busqueda`, sin red y con `ProtectHome=yes`: solo recibe texto por socket Unix. Las tres herramientas no pueden ir en rutinas. | Medido por Ramirazo (issue #35): nomic acierta lo mismo que Qwen3-Embedding-0.6B (32 de 34 el primero) y es tres veces más rápido con menos memoria. Que el motor no vea archivos impone el aislamiento con systemd; indexar todo por defecto contradiría el principio 1. Una base de datos vectorial externa sería una dependencia nueva para unos miles de trozos. |

## Privacidad del sistema base

El inventario completo y verificado está en [conexiones.md](conexiones.md), y
`soia-privacy-check` lo compara con lo que se ve en el sistema. S.O.I.A. **desactiva**
countme, la comprobación de conectividad de NetworkManager, los mecanismos de
actualización duplicados y los informes a LVFS (decisiones 16 a 18). Las actualizaciones
(un solo mecanismo), Flathub y la descarga de metadatos de firmware se mantienen y se
documentan.

## Riesgos de la base

- **La base de ublue es ahora "preview".** `kinoite-main` se construye sobre
  `quay.io/fedora-remix-atomic-desktops-preview/kde`. Según su README, sus imágenes
  "currently expire after one month" y están firmadas con la clave de ese proyecto, no con
  las claves de producción de Fedora. Mientras ublue reconstruya a diario no nos afecta,
  pero hay que vigilar ese proyecto. La alternativa es derivar de la base oficial de Fedora
  y replicar nosotros lo que aporta ublue.

### Plan B: base oficial de Fedora

Si ublue deja de reconstruir `kinoite-main` (CI avisa cuando la base tiene más de 7 días)
o el proyecto "preview" deja de ser fiable:

1. Cambiar en `image/Containerfile` a la base oficial de Fedora:
   `BASE_IMAGE=quay.io/fedora-ostree-desktops/kinoite` y `BASE_TAG=45`.
2. Añadir lo que hoy aporta ublue y usamos:
   - **Códecs**: RPM Fusion (`rpmfusion-free`/`nonfree`) o negativo17 (`fedora-multimedia`)
     para `ffmpeg` y los códecs de GStreamer, habilitando el repo durante la construcción y
     **deshabilitándolo al final** (convención del repo).
   - **Política de firmas**: la base de Fedora no trae `default: reject` en
     `/etc/containers/policy.json`. `20-firma.sh` falla a propósito si la política no es
     `reject`, así que habría que crear la política completa (solo nuestra clave y las de
     Fedora).
   - **Flathub**: alta del remoto (archivo en `/etc/flatpak/remotes.d/` y servicio de primer
     arranque), que hoy hace `flatpak-add-fedora-repos.service` en su versión de ublue.
   - **Actualizaciones**: `/etc/rpm-ostreed.conf` con `AutomaticUpdatePolicy=stage`, la
     condición de red medida y el horario de las 4:00 que hoy añade
     `ublue-os-update-services` a `rpm-ostreed-automatic`.
   - Revisar con `soia-privacy-check` y `docs/conexiones.md` todo lo que cambie.
3. Pasar la prueba de humo y la lista de [pruebas-virtualbox.md](pruebas-virtualbox.md)
   antes de publicar. Los equipos instalados pasan a la nueva base con una actualización
   normal, porque la imagen y la clave de firma siguen siendo las nuestras.
