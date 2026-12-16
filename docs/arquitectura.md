# Arquitectura de S.O.I.A.

> Documento vivo. Lo marcado como **propuesta** no está implementado ni decidido;
> se cierra en la fase indicada del [roadmap](roadmap.md).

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

### 1. Imagen del sistema (`image/`) — fase 0, implementada

- Imagen OCI bootc construida con `podman build` a partir de `ghcr.io/ublue-os/kinoite-main:45`.
- Se firma con cosign y el sistema solo acepta actualizaciones firmadas ([firma.md](firma.md)).
- Se publica en GHCR desde CI; los equipos se actualizan con `bootc upgrade` (atómico)
  y pueden volver a la versión anterior con `bootc rollback`.
- Esto da la **reversibilidad a nivel de sistema** gratis: cualquier cambio de la imagen
  se deshace arrancando el despliegue anterior.

### 2. Runtime de IA — propuesta (fase 2)

- `llama-server` (llama.cpp) como servicio systemd, escuchando **solo en un socket Unix**.
- Aislamiento impuesto por systemd: `PrivateNetwork=yes`, `IPAddressDeny=any`,
  `RestrictAddressFamilies=AF_UNIX`, `DynamicUser=yes`, `ProtectHome=yes`, `ProtectSystem=strict`.
  La privacidad se verifica con `systemd-analyze security` y una prueba automática.
- Modelos Qwen en formato GGUF. **Pendiente de decidir**: ¿van dentro de la imagen
  (más grande, pero verificados y actualizados con el sistema) o como artefacto aparte
  (p. ej. Flatpak extension / OCI artifact firmado) que el usuario elige?
- Selección del modelo según hardware (RAM/VRAM disponibles); aceleración Vulkan como
  primera opción por ser independiente del fabricante.

### 3. Agente (`core/`) — propuesta (fase 3)

- Proceso Python en la sesión del usuario, sin red.
- Usa *function calling* del modelo con salida restringida por gramática/JSON Schema
  (llama.cpp lo soporta), de modo que el modelo **solo puede** emitir llamadas válidas
  a herramientas del catálogo.
- No interpreta ni ejecuta texto libre del modelo.

### 4. Herramientas y ejecutor (`tools/`) — propuesta (fases 3–4)

- Catálogo cerrado; cada herramienta declara argumentos, permiso y cómo se deshace.
- Flujo: `plan()` → confirmación si el permiso lo pide → guardar punto de restauración →
  `apply()` → registrar en el historial. `undo()` restaura.
- Mecanismos de reversión según el tipo de cambio:
  - Sistema (imagen): `bootc rollback`.
  - Configuración de usuario (KDE): copia de los archivos de configuración afectados antes de cambiarlos.
  - Flatpaks: desinstalar / volver a la versión anterior (`flatpak update --commit=`).
  - `/etc` y `/var`: snapshot Btrfs cuando esté disponible; si no, copia de los archivos afectados.
- Las herramientas que necesitan red (p. ej. buscar actualizaciones) se ejecutan en el
  ejecutor, **no** en el agente ni en el modelo, y lo declaran en su manifiesto.

### 5. Interfaz — propuesta (fase 5)

- Plasmoide y/o plugin de KRunner. Un interruptor global apaga la IA (para los servicios).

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

## Privacidad del sistema base

El inventario completo y verificado está en [conexiones.md](conexiones.md), y
`soia-privacy-check` lo compara con lo que se ve en el sistema. En la fase 1 solo se
**desactiva** countme. Las actualizaciones (sistema, Flatpak y Discover) y Flathub se
mantienen y se documentan.

Decisiones abiertas, que hay que tomar con datos de las pruebas en VM:

- Comprobación de conectividad de NetworkManager: HTTP sin cifrar a `fedoraproject.org`
  cada 5 minutos. ¿Desactivarla o apuntarla a un servidor propio?
- Tres mecanismos de actualización a la vez: `rpm-ostreed-automatic`, los timers de Flatpak
  de ublue y las actualizaciones desatendidas de Discover. ¿Unificarlos?
- Consultas a LVFS desde Discover.

## Riesgos de la base

- **La base de ublue es ahora "preview".** `kinoite-main` se construye sobre
  `quay.io/fedora-remix-atomic-desktops-preview/kde`. Según su README, sus imágenes
  "currently expire after one month" y están firmadas con la clave de ese proyecto, no con
  las claves de producción de Fedora. Mientras ublue reconstruya a diario no nos afecta,
  pero hay que vigilar ese proyecto. La alternativa es derivar de la base oficial de Fedora
  y replicar nosotros lo que aporta ublue.
