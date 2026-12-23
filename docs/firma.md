# Firma de imágenes

S.O.I.A. firma cada imagen que publica con [cosign](https://github.com/sigstore/cosign)
y el sistema instalado **solo acepta actualizaciones firmadas con nuestra clave**.

## Cómo funciona

| Pieza | Dónde | Qué hace |
|---|---|---|
| Clave privada | Secreto `SIGNING_SECRET` del repositorio en GitHub (y copia de seguridad fuera de línea) | CI firma con ella cada imagen publicada desde `produccion` (ver `docs/ramas.md`). |
| Clave pública | `cosign.pub` en la raíz del repo → en la imagen: `/etc/pki/containers/soia.pub` | Verifica las firmas. |
| Política | `/etc/containers/policy.json` (registros remotos reescritos por `image/build_files/20-firma.sh`) | `default: reject`; para `ghcr.io/<propietario>/soia` exige `sigstoreSigned` con nuestra clave. Detalle en "Qué se acepta y qué no" (decisión 23). |
| Adjuntos sigstore | `/etc/containers/registries.d/soia.yaml` | `use-sigstore-attachments: true` para que se descarguen las firmas junto con la imagen. |
| Instalación | `/usr/lib/bootc/install/20-soia.toml` | `enforce-container-sigpolicy = true`: los sistemas instalados con `bootc install` quedan marcados para verificar siempre. Va en la imagen **y en el contenedor instalador de la ISO** (`image/installer/Containerfile`): Anaconda ejecuta `bootc install` desde él y no lee el de la imagen que instala. |
| Modelos de IA | Workflow `modelos.yml` → `ghcr.io/<propietario>/soia:modelo-<nivel>` | Cada modelo es un artefacto OCI firmado con la misma clave, en el mismo paquete que la imagen. `soia-modelos.service` lo baja con `skopeo copy`, que aplica esta misma política (sin nuestra firma no baja nada), y comprueba el SHA256 de `modelos.toml` antes de activarlo (decisión 35). |
| Descarga de la ISO | Workflow `publicar-version.yml` → `SHA256SUMS.sig` en cada versión de GitHub | Firma con la misma clave las sumas de la ISO y de sus trozos. Se comprueba con `openssl dgst -sha256 -verify cosign.pub -signature SHA256SUMS.sig SHA256SUMS`. |
| ISO | Kickstart parcial (`image/installer/interactive-defaults.ks`) | Instala la imagen que va dentro de la ISO y deja el sistema apuntando a `ghcr.io/<propietario>/soia` (`bootc --target-imgref`); desde ahí, cada actualización pasa por la política anterior. |

`bootc` aplica `policy.json` en cada descarga, así que con la política anterior un
`bootc upgrade` hacia una imagen `soia` sin firmar o firmada con otra clave **falla**.
`--enforce-container-sigpolicy` añade una comprobación extra: rechaza actuar si la
política por defecto del sistema fuera `insecureAcceptAnything`.

Comprobarlo en un sistema instalado:

```bash
sudo bootc status --verbose          # debe mostrar "Signature: container-policy"
sudo bootc status --format=json | jq .spec.image.signature   # → "containerPolicy"
```

### Equipos instalados con las ISO del 17 al 22/12/2026

Esas ISO no llevaban el ajuste en el instalador, así que ahí `signature` sale vacío. **Las
actualizaciones se verifican igual**, porque `policy.json` rechaza lo que no lleve nuestra firma
(comprobado en una instalación así: `bootc switch` a una imagen ajena da «rejected by policy»). Falta
solo la comprobación extra. Se añade una vez, a mano, apuntando a la misma imagen que ya se usa:

```bash
sudo bootc switch --enforce-container-sigpolicy ghcr.io/<propietario>/soia:latest
```

Formato de firma: CI firma con `--new-bundle-format=false`, porque containers/image
(que usan bootc y podman) todavía no verifica el formato de bundle nuevo de cosign v3
([containers/container-libs#388](https://github.com/containers/container-libs/issues/388),
[coreos/rpm-ostree#5509](https://github.com/coreos/rpm-ostree/issues/5509)).
No cambiar sin comprobar antes que esas incidencias están resueltas.

## Generar el par de claves (una sola vez)

Hazlo en un equipo de confianza, no en una máquina compartida.

```bash
# Instalar cosign: en Fedora `sudo dnf install cosign`; en otros, ver
# https://docs.sigstore.dev/cosign/system_config/installation/
cd soia/                       # raíz del repositorio
COSIGN_PASSWORD="" cosign generate-key-pair
# Crea cosign.key (PRIVADA) y cosign.pub (pública)
```

La clave **no puede tener contraseña**: CI la usa sin intervención humana
(así lo indica también ublue-os/image-template).

## Dónde guardar cada clave

**`cosign.pub` (pública)** → se versiona en la raíz del repo:

```bash
git add cosign.pub
git commit -m "imagen: añadir clave pública de firma"
```

**`cosign.key` (privada)** → en tres sitios y en ninguno más:

1. **Secreto de GitHub** `SIGNING_SECRET` (Settings → Secrets and variables → Actions → New repository secret),
   pegando el contenido de `cosign.key` (no el de `.pub`). Con la CLI de GitHub:
   ```bash
   gh secret set SIGNING_SECRET < cosign.key
   ```
2. **Copia de seguridad fuera de línea**, cifrada: por ejemplo en un gestor de contraseñas
   del proyecto (KeePassXC/Bitwarden) o en un USB cifrado guardado por dos personas
   (Manu y Jorge). Sin esta copia, si se pierde el secreto habrá que rotar la clave
   y todos los sistemas instalados necesitarán una actualización manual.
3. Después de los dos pasos anteriores, **borra `cosign.key` del disco**:
   `shred -u cosign.key` (o elimínala de forma segura).

Nunca la subas al repositorio: `.gitignore` ignora `cosign.key` y `*.key`, pero revisa
`git status` antes de cada commit igualmente.

## Qué pasa si falta la clave

- **Sin `cosign.pub` en el repo**: la construcción de la imagen falla (local y CI),
  porque la imagen tiene que llevar la clave para verificar sus propias actualizaciones.
  Para pruebas locales puedes generar un par desechable con el comando de arriba
  en un directorio aparte y copiar solo su `cosign.pub` (no lo publiques).
- **Sin `SIGNING_SECRET` en `produccion`**: el CI falla antes de construir. Nunca se publica
  una imagen sin firmar. En `main`, en las ramas personales y en los PR no se publica nada,
  así que no hace falta.

## Qué se acepta y qué no (política estricta desde el 17/12/2026)

`20-firma.sh` reescribe los registros remotos (`transports.docker`) de `policy.json`:

| Registro | Regla | Por qué |
|---|---|---|
| `ghcr.io/<propietario>/soia` | `sigstoreSigned` con nuestra clave | Nuestro sistema |
| `quay.io/toolbx-images` | `sigstoreSigned` (la clave que ya trae la base) | Imágenes de toolbox de otras distribuciones |
| `registry.fedoraproject.org/fedora-toolbox` | `insecureAcceptAnything` | Imagen por defecto de `toolbox` y `distrobox` en Fedora. Fedora **no publica firmas sigstore** de esta imagen (comprobado con `cosign tree` el 17/12/2026), así que no se puede exigir. La excepción es solo para ese repositorio. |
| `""` (cualquier otro) | **`reject`** | Sustituye a la regla `insecureAcceptAnything` que traía ublue y que anulaba `default: reject` (fallo 6.7 de la prueba del 16/12/2026). |
| `default` | **`reject`** | |

Consecuencias:

- `sudo bootc switch` a una imagen que no sea la nuestra **se rechaza** (por ejemplo
  `quay.io/fedora/fedora-bootc` o las de ublue).
- Las actualizaciones (automáticas o `bootc upgrade`) solo pueden traer imágenes firmadas por
  nosotros.
- `podman pull` de otros registros (Docker Hub, etc.) se rechaza para **todo el sistema**,
  salvo que el usuario lo habilite para sí mismo (siguiente apartado).
- Los transportes locales (`containers-storage:`, `oci:`, `dir:`…) no cambian: son archivos
  que ya están en el equipo y usarlos con bootc requiere `sudo`.
- Usad siempre `bootc switch --enforce-container-sigpolicy`: sin esa opción, el indicador de
  firma del despliegue queda en `null` (visto en la prueba del 16/12/2026).
- El agente de IA **nunca** tendrá herramientas para cambiar esto (`CLAUDE.md`, decisión 24).

### Habilitar otros registros solo para tu usuario (desarrolladores)

Los programas que se ejecutan **como tu usuario** (podman sin root, toolbox, distrobox) leen
primero `~/.config/containers/policy.json` si existe (`containers-policy.json(5)`: «the
policy is read from `$XDG_CONFIG_HOME/containers/policy.json` … if it exists; otherwise from
`/etc/containers/policy.json`»). bootc, rpm-ostree y las actualizaciones se ejecutan como
root y nunca leen tu archivo, así que esto **no afecta a la seguridad del sistema**.

```bash
mkdir -p ~/.config/containers
# Copia la política del sistema y añade solo lo que necesitas (aquí, Docker Hub):
jq '.transports.docker["docker.io"] = [{"type": "insecureAcceptAnything"}]' \
    /etc/containers/policy.json > ~/.config/containers/policy.json
podman pull docker.io/library/alpine     # ahora funciona para tu usuario
```

Para deshacerlo: `rm ~/.config/containers/policy.json`. Mejor aún, si el registro publica
firmas, usa `sigstoreSigned` con su clave en vez de `insecureAcceptAnything`.

## Pendiente

- **TODO**: verificar en CI la firma de la imagen base (`ghcr.io/ublue-os/kinoite-main`,
  firmada con la clave de ublue) antes de construir. No está implementado: falta confirmar
  qué método de verificación funciona con el formato de firma que usa ublue.

## Rotación de la clave (si se compromete o se pierde)

1. Generar un par nuevo.
2. Publicar una imagen que confíe en **ambas** claves (en `policy.json` usar `keyPaths`
   con la antigua y la nueva), firmada con la antigua.
3. Cuando los sistemas se hayan actualizado, firmar con la nueva y, más adelante,
   retirar la antigua de `keyPaths`.
4. Si la clave privada se ha **filtrado**, saltar a firmar con la nueva y avisar a los
   usuarios de que deben actualizar a mano (`bootc switch`) desde una imagen verificada.
