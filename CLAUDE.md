# CLAUDE.md — guía para trabajar en S.O.I.A.

Responde y documenta **en español** salvo que se pida otra cosa.

## Visión

S.O.I.A. es un sistema operativo libre para escritorio basado en **Fedora Atomic KDE** (Kinoite),
distribuido como **imagen bootc** al estilo Universal Blue. Integra una **IA local**
(llama.cpp + modelos Qwen) que ayuda a usar y administrar el equipo **sin enviar nunca datos fuera**.
La IA no ejecuta comandos libres: actúa a través de un **catálogo cerrado de herramientas**,
cada una con permisos declarados y un mecanismo de deshacer.

Estado actual y siguientes pasos: [progress/roadmap.yml](progress/roadmap.yml) (fuente única de verdad;
página pública: <https://maanuuvegascreator.github.io/soia/progreso/>).
Diseño: [docs/arquitectura.md](docs/arquitectura.md).

## Principios no negociables

Si un cambio choca con uno de estos principios, el cambio no entra. Si una tarea lo exige,
para y pregunta.

1. **Privacidad verificable.** No basta con prometer: cada afirmación de privacidad debe poder
   comprobarse (aislamiento impuesto por el sistema, no por el código de la app; pruebas
   automáticas que lo verifican; documentación de qué sale del equipo y por qué).
   Nada de telemetría, analíticas ni "informes de errores" automáticos.
2. **IA sin red.** Los procesos del modelo (llama.cpp) y del agente se ejecutan **sin acceso a red**,
   impuesto por systemd (`PrivateNetwork=yes`, `IPAddressDeny=any`) o equivalente. Los modelos se
   instalan como cualquier otro paquete/artefacto verificado, nunca los descarga el agente.
3. **El LLM decide, las herramientas ejecutan.** El modelo solo produce una llamada estructurada
   a una herramienta del catálogo. Nunca se ejecuta texto generado por el modelo como shell,
   Python ni SQL. Los argumentos se validan contra un esquema antes de ejecutar.
4. **Todo cambio es reversible.** Toda herramienta que modifique el sistema declara cómo se
   deshace y guarda lo necesario para hacerlo *antes* de actuar. Si algo no se puede deshacer,
   no es una herramienta del catálogo (o requiere confirmación explícita y lo dice).
5. **IA desactivable.** El usuario puede apagar la IA por completo (servicios parados, sin
   consumo de recursos) y el sistema sigue siendo un Fedora KDE plenamente funcional.
6. **Español por defecto.** Interfaz, mensajes, documentación y prompts del sistema en español;
   el resto de idiomas se añade por traducción (gettext), no al revés.

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `image/` | `Containerfile`, scripts de construcción (`build_files/NN-*.sh`), archivos del sistema (`system_files/`), pruebas (`tests/`), configuración del disco de pruebas (`disk_config/vm.toml`) y arte (`art/`). |
| `image/installer/` | Contenedor instalador de la ISO pública (única ISO desde el 17/12/2026) (Anaconda + kickstart parcial + marca SOIA), que `image-builder` convierte en ISO (`generic-iso`). |
| `core/` | Agente SOIA (Python, solo biblioteca estándar): catálogo, cliente del motor, daemon, detector de hardware y selector de modelo. |
| `tools/` | Herramientas del agente (catálogo cerrado): `manifest.toml` + `tool.py` + pruebas por herramienta. |
| `apps/asistente/` | App de chat (Qt 6 + Kirigami, C++/QML): habla solo con el agente por su socket Unix. Se compila en la etapa `asistente` del `Containerfile`. |
| `progress/` | Progreso del proyecto: `roadmap.yml` (fuente única de verdad) y el generador de la página pública (`soia_progress/`, Python, con pruebas). |
| `web/` | Web pública del proyecto (HTML y CSS estáticos, sin JavaScript ni nada externo). Se publica en la raíz de GitHub Pages junto a la página de progreso (`progreso/`); ver `docs/pagina-progreso.md`. |
| `experimentos/` | Pruebas de concepto que **no** van en la imagen (p. ej. `dock-macos/`: barra estilo macOS para probar en una VM). |
| `docs/` | Arquitectura y decisiones, ramas y flujo de trabajo (`ramas.md`), firma, conexiones de red, apps, pruebas en VirtualBox, página de progreso (`roadmap.md` solo enlaza a `progress/roadmap.yml`). |
| `CONTRIBUTING.md` | Cómo contribuir (resumen para personas nuevas). |
| `AGENTS.md` | Protocolo común para las IAs del equipo (lo leen Claude Code, Cursor, Copilot, Codex…). |
| `ONBOARDING.md` | Guía de incorporación: visión, estado, primer día y frentes de trabajo. Si cambia el estado de una fase o se abre un frente, actualízala. |
| `cosign.pub` | Clave pública de firma (obligatoria para construir; ver `docs/firma.md`). |
| `VERSION` | Versión de S.O.I.A. (va a os-release y a la etiqueta OCI). |
| `.github/workflows/` | CI: construye y prueba en cada push; solo desde `produccion` publica en GHCR, firma (obligatorio), genera la ISO como artefacto y publica la página. `ramas.yml` controla el origen de los PR a `produccion`; `reconstruccion-diaria.yml` reconstruye `produccion` cada día. |
| `Justfile` | Recetas de desarrollo (`just check`, `just build`, `just test`, `just build-vm`, `just build-iso`, `just run-vm`). |

## Progreso

La página pública de progreso (GitHub Pages) se genera desde `progress/roadmap.yml`.
Cómo funciona: [docs/pagina-progreso.md](docs/pagina-progreso.md).

- **Al terminar CUALQUIER tarea, actualiza `progress/roadmap.yml` en el mismo commit**:
  `estado` (`pendiente` | `en_curso` | `hecho`) y, si queda `hecho`, `fecha` (AAAA-MM-DD).
  El commit lo detecta el generador (el que pasó la tarea a `hecho`); si quieres fijarlo,
  añade `commit: <sha>` o `pr: <número>`.
- `hecho` es hecho **y comprobado** (construye y pasa sus pruebas). Escrito pero sin probar
  es `en_curso`, con una `nota` que diga qué falta.
- **Nunca marques una fase como validada** (`validacion`). Eso solo lo hacen Manu o Jorge,
  a mano, después de probarla. Ninguna IA ni script lo cambia.
- Si aparece una tarea nueva, añádela a la fase que corresponda: una línea por tarea,
  `{id: fN-algo, titulo: "...", estado: pendiente}`, con id único.
- Comprueba con `just progress-check` antes de hacer commit (el CI lo exige; si falla, la
  página no se publica).

## Ramas

Flujo completo, con comandos: [docs/ramas.md](docs/ramas.md).

- Cada persona tiene su rama: `manu`, `jorge`, `ramirazo`, `donovan`, `alejandro`.
  **Trabaja en la rama de quien te pide la tarea** y llega a `main` por pull request
  (fusión con *merge commit*, no *squash*).
- `main` es **integración**: el CI construye y prueba, pero **no publica**.
- `produccion` es **lo que reciben los usuarios**: es la única rama que publica la imagen
  firmada en GHCR, la ISO y la página de progreso. Solo se llega por PR desde `main` (o desde
  `hotfix/<tema>`) y con el CI en verde. Desde el 17/12/2026 no exige aprobación (decisión 32).
- Una IA abre y fusiona un PR a `produccion` **solo si Manu o Jorge se lo piden**, con el CI
  en verde y la lista de comprobación de [docs/ramas.md](docs/ramas.md#promoción-a-produccion)
  cumplida. **Nunca** usa la excepción de administrador para saltarse el CI.

## Coordinación entre las IAs del equipo

Cada persona trabaja con su propia IA. Todas siguen el mismo protocolo, en
[AGENTS.md](AGENTS.md): al empezar, `just equipo <Persona>` (estado de todas las ramas) y
`just buzon <persona>` (mensajes); antes de tocar una tarea, leer su issue (bitácora) y
comprobar que nadie la lleva; al terminar, dejar el relevo en la issue. Reparto del trabajo
y suplentes: [docs/equipo/](docs/equipo/README.md).

@AGENTS.md

## Seguridad: reglas que no se negocian

- **Contraseñas:** nunca se escribe una contraseña, **ni siquiera de prueba**, en archivos del
  repo, informes, capturas ni mensajes de commit. Las de las VMs de pruebas se guardan solo en
  `%USERPROFILE%\soia-claves\vms.txt` (fuera del repo). El CI falla si un `.toml` de
  `image/disk_config/` lleva contraseña.
- **El agente de IA nunca tendrá herramientas para cambiar el origen del sistema ni la
  confianza en las firmas:** nada de `bootc switch`/`rebase` (ni `rpm-ostree rebase`), ni de
  editar `/etc/containers/policy.json`, `registries.d` o las claves de `/etc/pki/containers`.
  Las actualizaciones son las automáticas del sistema y el `bootc rollback` que pida el
  usuario (ver `docs/arquitectura.md`, decisión 24).
- **Política de firmas:** `default: reject`; de registros remotos solo se acepta nuestra imagen
  firmada y lo imprescindible para toolbox/distrobox (`docs/firma.md`). La prueba de humo lo
  comprueba.

## Convenciones

### Generales
- Identificadores de código (variables, funciones, clases, nombres de archivo de código) en **inglés**.
  Comentarios, docstrings, documentación, mensajes al usuario y mensajes de commit en **español**.
- Codificación UTF-8 y finales de línea LF (lo imponen `.gitattributes` y `.editorconfig`).
- Commits pequeños, en imperativo y en español: `imagen: renombrar el sistema a SOIA`.
  Prefijo con el área: `imagen`, `core`, `tools`, `ci`, `docs`.
- Ninguna dependencia nueva sin justificar en el PR (licencia libre compatible con Apache-2.0,
  mantenida, sin telemetría).

### Imagen (`image/`)
- Base: `ghcr.io/ublue-os/kinoite-main:45` (`BASE_TAG` **fijado** a la versión mayor de Fedora;
  el salto se hace a mano tras pasar `docs/pruebas-virtualbox.md`). Desde el 14/12/2026 ublue
  la construye sobre Fedora Remix (preview).
- Contexto de construcción: la **raíz** del repo (`podman build -f image/Containerfile .`).
  Es obligatorio `--build-arg SOIA_IMAGE_REPO=ghcr.io/<propietario>/soia` (`just build` lo deduce).
- Toda personalización pasa por `image/build_files/build.sh`, que ejecuta en orden
  `NN-*.sh` (10 identidad, 20 firma, 30 privacidad, 35 actualizaciones, 40 idioma, 50 escritorio,
  60 apps, 70 herramientas, 75 IA, 77 asistente, 80 hardware).
  Un área nueva = un script nuevo. El `Containerfile` se mantiene mínimo.
- Bash con `set -euxo pipefail`; todo script pasa `shellcheck` (lo comprueba CI).
- Los archivos que deben actualizarse con la imagen van bajo `/usr`. `/etc` es solo valor por
  defecto y `/var` no se toca tras la instalación.
- **No tocar `ID`, `ID_LIKE` ni `VERSION_ID`** en `os-release` (ahora `fedora-remix` / `fedora` / 45):
  dnf, bootc, flatpak y los repos dependen de ellos. La versión propia va en `VERSION`,
  `PRETTY_NAME`, `IMAGE_ID` e `IMAGE_VERSION`.
- **Firma**: de `/etc/containers/policy.json` solo se reescriben los registros remotos
  (`transports.docker`) con la política estricta de la decisión 23; el resto se conserva
  (ver `docs/firma.md`).
- **Conexiones**: cualquier cambio que añada algo que se conecte a la red debe añadirlo a
  `docs/conexiones.md` **y** a `image/system_files/usr/share/soia/conexiones.list`
  (CI comprueba que coinciden).
- Valores por defecto del usuario (KDE, etc.) en `/etc/xdg`; nunca algo que pise lo que el
  usuario elija en el instalador (por eso el teclado no va en `kxkbrc`).
- Si se habilita un repo COPR/externo durante la construcción, se deshabilita al final del script.
- La imagen debe pasar `bootc container lint` (última línea del `Containerfile`).

### Python (`core/`, `tools/`)
- Python de la imagen base (no instalar intérpretes adicionales). Tipado estricto (type hints en todo).
- Formato y lint con `ruff`; tipos con `mypy --strict`; pruebas con `pytest`.
- `core/` no importa librerías de red (`requests`, `httpx`, `urllib.request`, `socket` para salir
  fuera…). La comunicación con llama.cpp es por socket Unix local. Habrá una prueba que lo verifique.
- Cada herramienta: manifiesto declarativo (nombre, descripción, esquema de argumentos, permisos,
  si es reversible y cómo) + implementación + pruebas, incluida la prueba de su rollback.

## Construir y probar

Requisitos en el equipo de desarrollo (recomendado: un Linux, idealmente Fedora):
`podman`, `just`, `qemu-system-x86_64` (o GNOME Boxes), `shellcheck`.

```bash
just check      # shellcheck + coherencia de conexiones.md (sin construir)
just build      # construye localhost/soia:latest (necesita cosign.pub)
just test       # prueba de humo: identidad, firma, privacidad, idioma, escritorio, apps
just test-arranque  # enciende la imagen en una VM y comprueba que arranca sin fallos (pide sudo)
just shell      # shell dentro de la imagen (como contenedor)
just build-iso  # ISO pública (image-builder) en output/
```

### Probar en VM (QEMU / GNOME Boxes)

**Opción A — qcow2 generado desde la imagen local** (prueba exactamente lo que has construido):

```bash
just build
just build-vm   # bootc-image-builder → output/qcow2/disk.qcow2 (pide sudo)
just run-vm     # QEMU con KVM; -snapshot descarta los cambios al apagar
```

Usuario de pruebas: `soia`, **sin contraseña**: se entra con la clave SSH de pruebas
(`%USERPROFILE%\soia-claves\ssh-pruebas`) y tiene `sudo` sin contraseña solo en ese disco
(definido en `image/disk_config/vm.toml`, **solo para VMs de pruebas**).

Con **GNOME Boxes**: `+` → "Crear una máquina virtual desde un archivo" → elegir
`output/qcow2/disk.qcow2` → sistema operativo "Fedora" → 4 CPU / 6 GB RAM como mínimo.
Boxes modifica el qcow2: copia el archivo antes si quieres conservar uno limpio.

**Opción C — ISO pública en VirtualBox**: lista de comprobación completa en
[docs/pruebas-virtualbox.md](docs/pruebas-virtualbox.md).

**Opción B — rebase desde un Fedora Kinoite instalado** (prueba el flujo de actualización real):

1. Instala Fedora Kinoite oficial en una VM (Boxes o virt-manager).
2. Dentro de la VM:
   ```bash
   sudo bootc switch --enforce-container-sigpolicy ghcr.io/<propietario>/soia:latest
   systemctl reboot
   ```
3. Comprueba: `cat /etc/os-release`, `bootc status`.
4. Prueba la reversibilidad: `sudo bootc rollback && systemctl reboot`.

La imagen de GHCR debe ser pública (o hacer `podman login ghcr.io` dentro de la VM).

**Desde Windows**: `podman build` funciona con Podman Desktop / `podman machine`; para
`just build-vm` la máquina tiene que ser rootful (`podman machine set --rootful`). Para
arrancar la VM, convierte el disco (`qemu-img convert -O vhdx disk.qcow2 disk.vhdx`) y usa
Hyper-V Gen 2 con arranque seguro desactivado, o mejor prueba desde un Linux.

### Antes de dar una tarea por terminada
- `just check` y `just build && just test` pasan.
- `progress/roadmap.yml` refleja la tarea (sección Progreso) y `just progress-check` pasa.
- Si tocas algo con impacto en privacidad o reversibilidad, explica en el PR cómo se verifica.
- Si añades una decisión de diseño, regístrala en `docs/arquitectura.md` (sección Decisiones).
