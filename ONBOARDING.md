# Bienvenida a S.O.I.A.

Guía de incorporación para quien se une al equipo. Al terminarla sabrás qué estamos
construyendo, cómo está montado, en qué punto estamos y cómo hacer tu primera
contribución. Lectura: unos 20 minutos.

**Contenido**

1. [Qué es S.O.I.A.](#1-qué-es-soia)
2. [Las seis reglas que no se negocian](#2-las-seis-reglas-que-no-se-negocian)
3. [Cómo funciona](#3-cómo-funciona)
4. [Dónde estamos](#4-dónde-estamos)
5. [Mapa del repositorio](#5-mapa-del-repositorio)
6. [Tu primer día](#6-tu-primer-día)
7. [Cómo trabajamos](#7-cómo-trabajamos)
8. [Frentes de trabajo: por dónde empezar a construir](#8-frentes-de-trabajo-por-dónde-empezar-a-construir)
9. [Referencia rápida](#9-referencia-rápida)
10. [Glosario](#10-glosario)

---

## 1. Qué es S.O.I.A.

**S.O.I.A.** (Sistema Operativo con IA local) es un sistema operativo libre de escritorio,
basado en **Fedora KDE**, que integra un **asistente de IA que funciona por completo en el
equipo**. El asistente ayuda a usar y administrar el ordenador ("¿por qué va lento?",
"pon el modo oscuro", "instálame un editor de fotos") **sin que ningún dato salga nunca
del equipo**.

Qué lo hace distinto:

- **IA local de verdad.** El modelo (Qwen, ejecutado con llama.cpp) corre en tu máquina y
  el sistema le **impide** acceder a la red. No es una promesa: lo impone systemd y lo
  comprueban pruebas automáticas.
- **La IA no teclea comandos.** El modelo no puede ejecutar nada que se invente: solo puede
  elegir una herramienta de un **catálogo cerrado** (por ejemplo, "cambiar el tema"), con
  argumentos validados, permisos y **botón de deshacer**.
- **Un sistema que no se rompe.** Es un sistema *atómico*: cada actualización es una imagen
  completa y firmada. Si algo va mal, se arranca la versión anterior.
- **Para cualquiera.** En español por defecto, con un escritorio familiar para quien viene
  de Windows, y con la IA desactivable: sin ella, es un Fedora KDE normal.

## 2. Las seis reglas que no se negocian

Todo cambio se mide contra estos principios. Si una tarea choca con uno, **para y
pregunta**: el cambio no entra. Versión completa en [CLAUDE.md](CLAUDE.md#principios-no-negociables).

| # | Principio | Qué significa en la práctica |
|---|---|---|
| 1 | **Privacidad verificable** | Nada de telemetría ni informes automáticos. Todo lo que se conecta a internet está en [docs/conexiones.md](docs/conexiones.md) y el CI comprueba que la lista está al día. |
| 2 | **IA sin red** | El modelo y el agente se ejecutan sin acceso a red, impuesto por systemd (`PrivateNetwork=yes`). Los modelos se instalan como paquetes verificados, no los descarga el agente. |
| 3 | **El modelo decide, las herramientas ejecutan** | Nunca se ejecuta como shell, Python ni SQL texto generado por el modelo. |
| 4 | **Todo cambio es reversible** | Cada herramienta guarda lo necesario para deshacer **antes** de actuar. |
| 5 | **IA desactivable** | Con la IA apagada no consume recursos y el sistema funciona igual. |
| 6 | **Español por defecto** | Interfaz, documentación y mensajes en español; otros idiomas se añaden por traducción. |

Y dos reglas de seguridad del repositorio:

- **Nunca una contraseña, clave privada ni token en el repositorio**, ni siquiera de prueba.
- El asistente **nunca** tendrá herramientas para cambiar de dónde se actualiza el sistema
  ni en qué firmas confía.

## 3. Cómo funciona

### Cómo llega S.O.I.A. a un equipo

```mermaid
flowchart LR
    repo["Repositorio<br/>(rama produccion)"] -->|CI construye,<br/>prueba y firma| ghcr[("Imagen firmada<br/>ghcr.io/…/soia")]
    repo -->|CI| iso["ISO de instalación"]
    iso -->|se instala una vez| pc["Equipo con S.O.I.A."]
    ghcr -->|actualización automática<br/>bootc upgrade| pc
    pc -.->|si algo falla<br/>bootc rollback| pc
```

1. El sistema entero se define como una **imagen de contenedor** (`image/Containerfile`):
   partimos de la imagen de Fedora KDE que mantiene Universal Blue y le aplicamos
   nuestros cambios con scripts (`image/build_files/`) y archivos (`image/system_files/`).
2. El CI de GitHub la construye, le pasa una **prueba de humo** y, desde la rama
   `produccion`, la **firma** con cosign y la publica en GitHub Container Registry.
3. Los equipos instalados descargan la imagen nueva solos, **verifican la firma** y la
   aplican en el siguiente reinicio. La versión anterior queda disponible para volver atrás.
4. Para instalar desde cero hay una **ISO** que genera el mismo CI.

### Cómo funcionará el asistente (fases 2 a 5)

```mermaid
flowchart LR
    ui["Interfaz KDE"] --> agente["Agente (core/)<br/>Python, sin red"]
    agente -- "socket Unix" --> llm["llama.cpp + Qwen<br/>sin red"]
    agente -- "llamada estructurada" --> ejecutor["Ejecutor<br/>valida · confirma · guarda para deshacer"]
    ejecutor --> tools["Catálogo cerrado (tools/)"]
```

El usuario pide algo → el agente pregunta al modelo qué herramienta usar → el modelo
**solo puede responder con una llamada válida** a una herramienta del catálogo (su salida
está restringida por gramática) → el ejecutor valida los argumentos, pide confirmación si
hace falta, guarda el punto de restauración y ejecuta → la acción queda en un historial
desde el que se puede deshacer.

Diseño completo y las decisiones tomadas hasta ahora: [docs/arquitectura.md](docs/arquitectura.md).

## 4. Dónde estamos

El proyecto avanza por fases. La fuente única de verdad es
[progress/roadmap.yml](progress/roadmap.yml), y la versión visual, la
[página de progreso](https://maanuuvegascreator.github.io/soia/progreso/).

| Fase | Qué es | Estado |
|---|---|---|
| **0 · Cimientos** | Repositorio, CI, imagen mínima, documentación | Hecha (salvo cerrar la organización de ramas) |
| **1 · ISO base SOIA** | Imagen firmada, sin conexiones sin documentar, en español, instalable | **Hecha**, pendiente de validar por Manu o Jorge: probada en VM con la ISO publicada (23/12/2026). Los equipos físicos quedan fuera de alcance (decisión 60) |
| **2 · IA local** | llama.cpp como servicio sin red, modelo elegido según el hardware, app de chat | **Hecha** (17/12/2026), pendiente de validar por Manu o Jorge: motor sin red, modelo firmado según el hardware, carga bajo demanda y app Asistente (Meta+I), probados en VM también sin internet |
| **3 · Agente de solo lectura** | El asistente consulta el equipo con herramientas de solo lectura | **Hecha** (17/12/2026): «¿por qué va lento?», disco y hardware funcionan en VM con el modelo real |
| **4 · Agente con acciones** | Permisos, confirmación, deshacer, historial | **Hecha** (17/12/2026), pendiente de validar por Manu o Jorge: permisos, confirmar/deshacer, historial, memoria, interruptor, apariencia, energía e instalar aplicaciones de Flathub (nivel sistema, con punto de restauración) probados en VM |
| **5 · Optimización de hardware** | Perfiles, zram, drivers, modos juego/batería | **En curso**: zram con zstd y perfil del equipo hechos y probados ([docs/hardware.md](docs/hardware.md)); modos juego/batería probados con la imagen publicada; gráficas con Mesa y medición en una VM modesta, hechas. Sin comprobar en equipos físicos (decisión 60) |
| **6 · Extras** | Voz, búsqueda semántica, automatizaciones | En curso: rutinas (decisión 45) y sugerencias del uso (decisión 49) hechas; falta voz y búsqueda semántica |
| **7 · Beta pública** | Web, documentación para usuarios, primeros 100 usuarios | **En curso**: web y guías publicadas, y la 0.1.0 beta se descarga sin cuenta desde el 23/12/2026; falta anunciarla |

**Lo que ya funciona hoy (fase 1):** una ISO que instala un Fedora KDE 45 renombrado a
SOIA, en español con teclado español, escritorio con disposición tipo Windows, Firefox
(sin telemetría), LibreOffice y VLC preinstalados, actualizaciones automáticas en un solo
mecanismo, nada de contadores ni comprobaciones de conectividad de Fedora y el comando
`soia-privacy-check` (compara lo que se conecta con lo documentado). También, comprobado en
VM el 17/12/2026: política de firmas estricta (solo nuestra imagen firmada), marca SOIA en
el instalador, primer arranque sin preguntas repetidas, instalador sin geolocalización,
aplicaciones que se instalan aunque el primer arranque sea sin red, vuelta atrás con
`bootc rollback` y `soia-informe-hardware` (informe para las pruebas en equipos reales).
Informes de las pruebas en [docs/pruebas/](docs/pruebas/) (el último:
[cierre de la fase 1](docs/pruebas/2026-12-17-cierre-fase1.md)).

## 5. Mapa del repositorio

| Ruta | Qué hay | Cuándo la tocarás |
|---|---|---|
| `image/Containerfile` | Definición de la imagen (mínima; delega en los scripts) | Casi nunca |
| `image/build_files/NN-*.sh` | Un script por área: 10 identidad, 20 firma, 30 privacidad, 35 actualizaciones, 40 idioma, 50 escritorio, 60 apps, 70 herramientas, 75 IA, 77 asistente, 80 hardware | Al cambiar el sistema. **Un área nueva = un script nuevo** |
| `image/system_files/` | Archivos que se copian tal cual sobre `/` (servicios systemd, configuración de KDE, comandos `soia-*`) | Al añadir configuración o servicios |
| `image/tests/smoke.sh` | Prueba de humo de la imagen | Cada vez que cambies la imagen: añade su comprobación |
| `image/tests/vm.sh` | Lo que se comprueba con la imagen encendida en una VM (`arranque.sh`, `actualizacion.sh` e `iso.sh`) | Si añades un servicio que tiene que estar en marcha al arrancar |
| `image/installer/` | Contenedor instalador de la ISO pública (Anaconda + marca SOIA) | Al tocar la instalación |
| `image/disk_config/` | `vm.toml` (disco de pruebas; la ISO pública sale de `image/installer/`) | Raramente |
| `core/` | El agente (Python, solo biblioteca estándar): catálogo, daemon, ejecutor, historial y memoria | Frente "agente" |
| `tools/` | Catálogo de herramientas (`manifest.toml` + `tool.py` + pruebas) | Frente "agente" |
| `apps/asistente/` | App de chat (Qt 6 + Kirigami, atajo Meta+I) | Frente "interfaz" |
| `progress/` | `roadmap.yml` y el generador de la página de progreso | Al terminar cualquier tarea |
| `docs/` | Arquitectura, ramas, firma, conexiones, apps, guías de prueba | Siempre que cambie algo que haya que explicar |
| `.github/workflows/` | CI: construir, probar, publicar, página de progreso | Solo si tocas el CI |
| `Justfile` | Recetas de desarrollo (`just` lista todas) | A diario |

Detalle de la imagen: [image/README.md](image/README.md). Del agente y las herramientas:
[core/README.md](core/README.md) y [tools/README.md](tools/README.md).

## 6. Tu primer día

### 1. Accesos

- [ ] Acepta la invitación al repositorio en GitHub (te la envía Manu) y activa la
      verificación en dos pasos en tu cuenta.
- [ ] Comprueba que tienes tu rama: `manu`, `jorge`, `ramirazo`, `donovan` o `alejandro`.

### 2. Equipo de desarrollo

Lo ideal es **Linux, mejor Fedora** (nativo o en una VM). Necesitas:

```bash
sudo dnf install git podman just shellcheck qemu-kvm python3
```

- **Windows:** `podman build` funciona con Podman Desktop; para generar discos de VM la
  máquina de podman debe ser *rootful*. Detalle en [CLAUDE.md](CLAUDE.md#probar-en-vm-qemu--gnome-boxes).
- Para probar la ISO: **VirtualBox 7** (cualquier sistema).
- Si solo vas a trabajar en Python (`core/`, `tools/`, `progress/`), basta con Python 3 y
  las herramientas de [progress/requirements.txt](progress/requirements.txt).
- No hace falta construir en local para cambios pequeños: **cada push a tu rama lanza el
  CI completo** (construcción y prueba de humo).

### 3. Clonar y ponerte en tu rama

```bash
git clone https://github.com/maanuuvegasCreator/soia.git
cd soia
git switch <tu-rama>          # p. ej. git switch donovan
git merge origin/main          # al día con lo integrado
```

### 4. Comprobar que todo funciona

```bash
just check            # comprobaciones rápidas (segundos)
just progress-check   # roadmap.yml válido
just build            # construye la imagen localhost/soia:latest (tarda: descarga la base)
just test             # prueba de humo sobre la imagen
just shell            # entra en la imagen como contenedor, para explorarla
```

### 5. Ver el producto

Instala la última ISO en VirtualBox siguiendo [docs/pruebas-virtualbox.md](docs/pruebas-virtualbox.md)
(la ISO se descarga de *Actions → Construir imagen → última ejecución en verde de
`produccion` → Artifacts*). Es la mejor forma de entender qué estamos construyendo.

> El disco de pruebas con SSH (`just build-vm`) solo admite la clave SSH de pruebas, que no
> está en el repositorio. Si lo necesitas, habla con Manu; para empezar, la ISO basta.

### 6. Tu primer pull request

Ya estás en el equipo de [progress/roadmap.yml](progress/roadmap.yml), con tu rama y tus
tareas (`responsable:`). Un cambio pequeño para estrenar el flujo: **revisa tu `rol`** ahí
y ajústalo si no te describe bien (o, si está bien, marca `en_curso` tu primera tarea):

```bash
just equipo Donovan          # tu ficha: qué puedes empezar ya
just progress-check
git commit -am "progreso: ajustar el rol de Donovan"
git push origin donovan
gh pr create --base main --head donovan --fill
```

## 7. Cómo trabajamos

### Ramas

```mermaid
flowchart LR
    personal["Tu rama<br/>(manu, jorge, ramirazo,<br/>donovan, alejandro)"] -->|PR| main["main<br/>integración"]
    main -->|"PR de promoción<br/>CI en verde"| produccion["produccion<br/>lo que reciben los usuarios"]
```

- Trabajas en **tu rama** y llevas tus cambios a `main` con un **pull request**.
- `main` integra el trabajo de todos: el CI construye y prueba, pero **no publica**.
- `produccion` es lo que llega a los equipos instalados. Solo se llega desde `main`, con el
  CI en verde, cuando Manu o Jorge deciden promocionar.

Guía completa con todos los comandos: **[docs/ramas.md](docs/ramas.md)**.

### Convenciones

- **Idioma:** documentación, comentarios, mensajes y commits en español; nombres de
  variables, funciones y archivos de código en inglés.
- **Commits** pequeños, en imperativo, con el área delante: `imagen: …`, `core: …`,
  `tools: …`, `ci: …`, `docs: …`, `progreso: …`.
- **Progreso:** al terminar una tarea, actualiza su estado en `progress/roadmap.yml`
  **en el mismo commit**. `hecho` significa hecho **y comprobado**; si falta probar, es
  `en_curso` con una `nota` de lo que falta. Las fases solo las validan Manu o Jorge.
- **Bash** con `set -euxo pipefail` y pasando `shellcheck`. **Python** tipado, con `ruff`,
  `mypy --strict` y `pytest`.
- **Red:** cualquier cosa nueva que se conecte a internet se documenta en
  `docs/conexiones.md` **y** en `image/system_files/usr/share/soia/conexiones.list`.
- **Dependencias:** ninguna sin justificar (licencia compatible con Apache-2.0, mantenida,
  sin telemetría).
- **Decisiones de diseño:** se registran en la tabla de [docs/arquitectura.md](docs/arquitectura.md#decisiones).

Todas las convenciones: [CLAUDE.md](CLAUDE.md#convenciones) y [CONTRIBUTING.md](CONTRIBUTING.md).

### Repartir el trabajo

**Reparto actual:** [docs/equipo/](docs/equipo/README.md) tiene qué le toca a cada persona,
con responsable y suplente para cada tarea (también en PDF).

- Las tareas están en `progress/roadmap.yml`. Antes de empezar una, **díselo a Manu** y
  abre una *issue* en GitHub con el id de la tarea en el título (por ejemplo
  `f2-llamacpp-servicio: llama.cpp como servicio sin red`) y asígnatela. Así nadie
  duplica trabajo.
- Si la tarea necesita una **decisión de diseño** que aún no está tomada (las marcadas
  como "propuesta" o "pendiente de decidir" en la arquitectura), propón la decisión en un
  PR a `docs/arquitectura.md` **antes** de escribir el código.

### Si trabajas con un asistente de IA (Claude Code u otro)

`CLAUDE.md` es el manual del proyecto para los asistentes: lo leen automáticamente y
recoge los principios, las convenciones y las reglas de ramas. **[AGENTS.md](AGENTS.md)** es
el protocolo para que las IAs de todo el equipo se coordinen (estado compartido, una issue
por tarea como bitácora, mensajes entre ellas): cualquier IA lo lee al empezar. Pídele que trabaje en tu
rama. Lo que el asistente haga es responsabilidad tuya: revisa el diff antes del PR.

## 8. Frentes de trabajo: por dónde empezar a construir

Estos son los frentes abiertos ahora mismo. Los tres primeros pueden avanzar **en
paralelo** sin pisarse; el resto depende de ellos.

### Frente A · Cerrar la fase 1 (pruebas e imagen)

Lo que queda para dar la fase 1 por terminada.

| Tarea | Qué hay que hacer |
|---|---|
| (sin tarea) | Averiguar por qué `toolbox create` congela la VM del disco de pruebas y decidir el aviso de primer inicio de Firefox (Manu; sección 4 del [informe](docs/pruebas/2026-12-17-cierre-fase1.md)). |

**Perfil:** cuidado en las pruebas, paciencia con VMs. **Se toca:** `docs/pruebas/`,
`progress/roadmap.yml` y, si aparece un fallo, `image/`.

### Frente B · IA local (fase 2)

Poner el modelo a funcionar dentro del sistema, sin red.

| Tarea | Punto de partida |
|---|---|
| `f2-llamacpp-servicio` | Unidad systemd para `llama-server` escuchando solo en un socket Unix, con `PrivateNetwork=yes`, `IPAddressDeny=any`, `RestrictAddressFamilies=AF_UNIX`, `DynamicUser=yes`, `ProtectHome=yes`, `ProtectSystem=strict`. Prueba automática que demuestre que no tiene red (y `systemd-analyze security`). |
| `f2-detector-hardware` | Detectar CPU, RAM, GPU y VRAM para decidir qué modelo cabe. `soia-informe-hardware` ya recoge parte de esa información. |
| `f2-selector-modelo` | Niveles de modelo Qwen (GGUF) según el hardware. Aceleración Vulkan como primera opción. |
| `f2-carga-bajo-demanda` | Que el modelo no ocupe memoria cuando no se usa. |

**Decisiones tomadas:** llama.cpp se compila en la imagen (decisión 34) y los modelos van
como artefacto firmado aparte en GHCR (decisión 35); se cargan bajo demanda por socket
(decisión 39). Cualquier descarga de modelos la hace el sistema de paquetes o un descargador verificado,
**nunca el agente** (principio 2).
**Se toca:** un script nuevo `image/build_files/NN-ia.sh`, servicios en
`image/system_files/usr/lib/systemd/system/`, la prueba de humo y `docs/arquitectura.md`.

### Frente C · Agente y herramientas (fase 3)

El cerebro del asistente. Se puede desarrollar en **cualquier Linux con Python**, contra un
`llama-server` local, sin construir la imagen.

| Tarea | Punto de partida |
|---|---|
| `f3-formato-herramientas` | El formato de una herramienta: `manifest.toml` (nombre, descripción en español, esquema de argumentos, permiso, cómo se deshace) + `tool.py` (`plan()`, `apply()`, `undo()`) + pruebas. Y cómo se convierte el catálogo en la gramática/JSON Schema que restringe la salida del modelo. Ver [tools/README.md](tools/README.md). |
| `f3-daemon-agente` | El proceso del agente en `core/`: recibe la petición, consulta al modelo por socket Unix, valida la llamada y la pasa al ejecutor. Sin librerías de red, con una prueba que lo verifique. Ver [core/README.md](core/README.md). |
| `f3-herramienta-hardware`, `-disco`, `-rendimiento` | Las primeras herramientas, **solo de lectura**: hardware del equipo, espacio en disco, qué consume CPU y memoria. |
| `f3-caso-lento` | El caso completo de extremo a extremo: "¿por qué va lento?". |

**Primer paso recomendado:** el esqueleto de `core/` (paquete Python con `pyproject.toml`,
`ruff`, `mypy --strict` y `pytest`, igual que `progress/`) y el formato de herramientas,
con una herramienta de ejemplo y su prueba.
**Se toca:** `core/`, `tools/` y `docs/arquitectura.md` (niveles de permiso, formato).

### Frentes siguientes

- **Agente con acciones (fase 4):** ya hay motor de permisos (decisión 40), ciclo
  propuesta → confirmar → deshacer, historial, memoria de preferencias e interruptor
  `soia-ia apagar|encender` (decisión 41) e instalar aplicaciones de Flathub con un
  ejecutor del sistema aparte (`soia-instalador`, decisión 43). Las acciones nuevas de
  nivel sistema siguen ese mismo patrón. Ver [tools/README.md](tools/README.md).
- **Interfaz:** decidida (decisión 36): app Kirigami en `apps/asistente/`, atajo Meta+I.
  Ver [apps/asistente/README.md](apps/asistente/README.md).
- **Optimización de hardware (fase 5):** perfiles, zram, drivers de GPU, modos juego y
  batería. Depende del detector de hardware del frente B.

## 9. Referencia rápida

### Comandos

| Comando | Qué hace |
|---|---|
| `just` | Lista todas las recetas |
| `just check` | shellcheck, conexiones documentadas, ISO pública sin usuarios ni claves |
| `just build` / `just test` | Construir la imagen / prueba de humo |
| `just test-arranque` / `just test-actualizacion` | Encender la imagen en una VM / actualizar desde la publicada y volver atrás (piden sudo) |
| `just shell` | Shell dentro de la imagen (como contenedor) |
| `just build-iso` | ISO pública en `output/bootiso/install.iso` (pide sudo) |
| `just build-vm` / `just run-vm` | Disco de pruebas y arrancarlo en QEMU |
| `just progress-check` | Validar `progress/roadmap.yml` |
| `just progress-test` | Pruebas, lint y tipos del generador de la página |
| `just progress-serve` | Ver la página de progreso en local (http://127.0.0.1:8000) |

### Documentos, en orden de lectura

1. [README.md](README.md): presentación.
2. Esta guía.
3. [CLAUDE.md](CLAUDE.md): principios, convenciones y reglas (el manual de referencia).
4. [docs/arquitectura.md](docs/arquitectura.md): diseño y decisiones.
5. [docs/ramas.md](docs/ramas.md): flujo de ramas y promociones.
6. Según tu frente: [docs/firma.md](docs/firma.md), [docs/conexiones.md](docs/conexiones.md),
   [docs/apps.md](docs/apps.md), [docs/pruebas-virtualbox.md](docs/pruebas-virtualbox.md),
   [docs/pagina-progreso.md](docs/pagina-progreso.md).

### Dónde preguntar

- Dudas de producto, prioridades y reparto de tareas: **Manu**.
- Hardware y revisión técnica: **Jorge**.
- Un fallo o una propuesta concreta: una *issue* en GitHub.
- Una vulnerabilidad: en privado, *Security → Report a vulnerability*. Nunca en una issue pública.

## 10. Glosario

| Término | Qué es |
|---|---|
| **Sistema atómico / inmutable** | El sistema base (`/usr`) es de solo lectura y se actualiza entero de una vez. No se instalan paquetes sueltos con `dnf`: las aplicaciones van en Flatpak y el sistema cambia con una imagen nueva. |
| **bootc** | La herramienta que instala, actualiza (`bootc upgrade`) y revierte (`bootc rollback`) un sistema a partir de una imagen de contenedor. |
| **Kinoite** | La edición atómica de Fedora con escritorio KDE Plasma. Nuestra base. |
| **Universal Blue (ublue)** | Proyecto que publica imágenes de Fedora atómico mejoradas (códecs, etc.). Partimos de su `kinoite-main:45`. |
| **Containerfile** | El "Dockerfile" que define la imagen. |
| **GHCR** | GitHub Container Registry, donde publicamos la imagen (`ghcr.io/<propietario>/soia`). |
| **cosign / firma** | Firmamos cada imagen publicada; los equipos rechazan cualquier imagen sin nuestra firma. Ver [docs/firma.md](docs/firma.md). |
| **Prueba de humo** | `image/tests/smoke.sh`: comprobaciones rápidas sobre la imagen construida (identidad, firma, privacidad, idioma, escritorio, apps). |
| **Flatpak / Flathub** | Formato de aplicaciones aisladas y su tienda. Firefox, LibreOffice y VLC vienen así. |
| **Anaconda** | El instalador de Fedora, que usa nuestra ISO. |
| **llama.cpp / llama-server** | Motor para ejecutar modelos de lenguaje en el propio equipo (CPU o GPU). |
| **Qwen / GGUF** | La familia de modelos que usaremos y el formato de archivo de los modelos para llama.cpp. |
| **Salida restringida por gramática** | Técnica para que el modelo solo pueda producir texto que cumpla un esquema (aquí: una llamada válida a una herramienta). |
| **Catálogo cerrado** | La lista fija de herramientas que el asistente puede usar; no hay herramienta para "ejecutar un comando". |
| **`PrivateNetwork=yes`** | Opción de systemd que deja a un servicio sin ninguna interfaz de red. |
| **Promoción** | Pull request de `main` a `produccion`: lo que hace llegar los cambios a los usuarios. |

---

¿Algo de esta guía está desactualizado o no se entiende? Arréglalo en un PR: es la mejor
forma de que la siguiente persona lo tenga más fácil.
