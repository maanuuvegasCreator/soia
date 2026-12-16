# Firma de imágenes

S.O.I.A. firma cada imagen que publica con [cosign](https://github.com/sigstore/cosign)
y el sistema instalado **solo acepta actualizaciones firmadas con nuestra clave**.

## Cómo funciona

| Pieza | Dónde | Qué hace |
|---|---|---|
| Clave privada | Secreto `SIGNING_SECRET` del repositorio en GitHub (y copia de seguridad fuera de línea) | CI firma con ella cada imagen publicada desde `main`. |
| Clave pública | `cosign.pub` en la raíz del repo → en la imagen: `/etc/pki/containers/soia.pub` | Verifica las firmas. |
| Política | `/etc/containers/policy.json` (entrada añadida por `image/build_files/build.sh`) | Para `ghcr.io/<propietario>/soia` exige `sigstoreSigned` con nuestra clave. La política de ublue ya trae `"default": [{"type": "reject"}]`; no la sustituimos, añadimos nuestra entrada. |
| Adjuntos sigstore | `/etc/containers/registries.d/soia.yaml` | `use-sigstore-attachments: true` para que se descarguen las firmas junto con la imagen. |
| Instalación | `/usr/lib/bootc/install/20-soia.toml` | `enforce-container-sigpolicy = true`: los sistemas instalados con `bootc install` quedan marcados para verificar siempre. |
| ISO | `%post` del kickstart (`image/disk_config/iso.toml`) | `bootc switch --enforce-container-sigpolicy` hacia la imagen de GHCR. |

`bootc` aplica `policy.json` en cada descarga, así que con la política anterior un
`bootc upgrade` hacia una imagen `soia` sin firmar o firmada con otra clave **falla**.
`--enforce-container-sigpolicy` añade una comprobación extra: rechaza actuar si la
política por defecto del sistema fuera `insecureAcceptAnything`.

Comprobarlo en un sistema instalado:

```bash
sudo bootc status --verbose          # debe mostrar "Signature: container-policy"
sudo bootc status --format=json | jq .spec.image.signature   # → "containerPolicy"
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
- **Sin `SIGNING_SECRET` en `main`**: el CI falla antes de construir. Nunca se publica
  una imagen sin firmar. En ramas y PR no se publica nada, así que no hace falta.

## Qué protege y qué no (comprobado en VM el 16/12/2026)

- **Protegido:** todo lo que venga de `ghcr.io/<propietario>/soia` tiene que estar firmado con
  nuestra clave. Las actualizaciones (automáticas o con `bootc upgrade`) solo siguen esa
  imagen, así que **solo pueden instalar imágenes firmadas por nosotros**.
- **No protegido:** la política de ublue, que conservamos, tiene además una regla
  `"docker": {"": [{"type": "insecureAcceptAnything"}]}`. Para cualquier otra imagen de un
  registro, esa regla gana a `default: reject`. Por eso un administrador puede hacer
  `sudo bootc switch` a otra imagen **sin firma** y se acepta (en la prueba,
  `quay.io/fedora/fedora-bootc:45`). Hace falta `sudo`; ningún proceso automático lo hace.
- `enforce-container-sigpolicy` solo comprueba que `default` no sea permisivo; no ve esa regla.
- Un `bootc switch` hecho **sin** `--enforce-container-sigpolicy` deja el indicador de firma
  del despliegue en `null`. Hay que usar siempre esa opción (como en CLAUDE.md).

**Decisión pendiente** (informe `docs/pruebas/2026-12-16-informe.md`): cambiar `""` a `reject`
cerraría el hueco, pero bloquearía `podman pull`, `toolbox` y `distrobox` de cualquier imagen
sin regla propia (por ejemplo, `registry.fedoraproject.org/fedora-toolbox`). Las opciones están
en el informe.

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
