# S.O.I.A.

**Sistema operativo libre con IA local y privada.**

prueba

S.O.I.A. es un escritorio basado en **Fedora Atomic KDE** (Kinoite) que se distribuye como
imagen [bootc](https://bootc-dev.github.io/bootc/), siguiendo el modelo de
[Universal Blue](https://universal-blue.org/). Su objetivo es integrar un asistente de IA que
se ejecuta **por completo en tu equipo** (llama.cpp + modelos Qwen) y que puede ayudarte a
usar y administrar el sistema sin que tus datos salgan nunca de él.

> **Estado: fase 1 (imagen base endurecida).** Fedora 45 KDE con firma obligatoria, sin
> contador de Fedora, en español, con valores de escritorio pensados para quien viene de
> Windows e ISO de instalación. Todavía no hay IA.
>
> **Progreso:** <https://maanuuvegascreator.github.io/soia/> (se genera desde
> [progress/roadmap.yml](progress/roadmap.yml)).
>
> Documentación: [conexiones de red](docs/conexiones.md) · [firma](docs/firma.md) ·
> [aplicaciones](docs/apps.md) · [pruebas en VirtualBox](docs/pruebas-virtualbox.md)

## Principios

- **Privacidad verificable**: sin telemetría; el aislamiento lo impone el sistema y se puede comprobar.
- **IA sin red**: el modelo y el agente se ejecutan sin acceso a internet.
- **El LLM decide, las herramientas ejecutan**: la IA solo puede usar un catálogo cerrado de
  herramientas con permisos; nunca ejecuta comandos que ella misma escriba.
- **Todo cambio es reversible**: cada acción tiene su forma de deshacerse, y el propio sistema
  puede volver a la versión anterior con `bootc rollback`.
- **IA desactivable**: sin IA, sigue siendo un Fedora KDE completo.
- **En español por defecto.**

Más detalle en [docs/arquitectura.md](docs/arquitectura.md).

## Probar en local

Necesitas Linux con `podman` y [`just`](https://github.com/casey/just) (en Fedora:
`sudo dnf install podman just qemu-kvm shellcheck`).

La ISO de cada versión publicada (rama `produccion`) se descarga desde GitHub Actions
(artefacto `soia-iso-…`).

```bash
git clone <url-del-repo> soia && cd soia

just check        # comprobaciones rápidas, sin construir
just build        # construye la imagen localhost/soia:latest (necesita cosign.pub, ver docs/firma.md)
just test         # prueba de humo de la imagen
just shell        # explora la imagen como contenedor

just build-vm     # genera output/qcow2/disk.qcow2 (pide sudo)
just run-vm       # la arranca en QEMU (usuario de pruebas soia, con la clave SSH de pruebas)
just build-iso    # ISO pública (pide crear usuario al instalar)
```

Sin `just`:

```bash
podman build -f image/Containerfile \
  --build-arg SOIA_IMAGE_REPO=ghcr.io/<propietario>/soia -t localhost/soia:latest .
bash image/tests/smoke.sh localhost/soia:latest
```

También puedes cambiar un Fedora Kinoite ya instalado (por ejemplo en una VM) a S.O.I.A.:

```bash
sudo bootc switch --enforce-container-sigpolicy ghcr.io/<propietario>/soia:latest
systemctl reboot
# y para volver atrás:
sudo bootc rollback && systemctl reboot
```

Más opciones de prueba (GNOME Boxes, Windows) en [CLAUDE.md](CLAUDE.md#probar-en-vm-qemu--gnome-boxes).

## Estructura

```
image/     Containerfile, scripts de construcción, archivos del sistema, pruebas
core/      agente SOIA (Python) — pendiente
tools/     herramientas del agente — pendiente
docs/      arquitectura y roadmap
```

## Contribuir

Cada persona del equipo trabaja en su rama y los cambios llegan a `main` por pull request;
solo la rama `produccion` publica lo que reciben los usuarios. Cómo trabajamos:
[CONTRIBUTING.md](CONTRIBUTING.md) y [docs/ramas.md](docs/ramas.md). Si te acabas de unir
al equipo, empieza por la guía de incorporación: [ONBOARDING.md](ONBOARDING.md).

## Licencia

[Apache-2.0](LICENSE). Basado en la plantilla
[ublue-os/image-template](https://github.com/ublue-os/image-template) (Apache-2.0).
