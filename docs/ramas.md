# Ramas y flujo de trabajo

Cómo se organiza el repositorio de S.O.I.A. en GitHub: qué rama tiene cada persona, cómo
llega un cambio a `main` y cómo llega después a `produccion`, que es la única rama que
publica lo que reciben los equipos instalados.

> **Resumen en una línea:** cada persona trabaja en su rama → PR a `main` (integración) →
> cuando `main` está probada, PR de `main` a `produccion` cuando lo decidan Manu o
> Jorge → se publica la imagen firmada, la ISO y la página de progreso.

## Ramas

| Rama | Para qué sirve | Quién escribe | Qué hace el CI |
|---|---|---|---|
| `produccion` | Lo que reciben los usuarios. Solo cambios importantes, ya integrados y probados. | Nadie directamente: solo por PR desde `main` (o `hotfix/…`), con el CI en verde. | Construye, prueba, **publica en GHCR y firma** (`:latest`), genera la ISO y los discos, y publica la página de progreso. Se reconstruye cada día. |
| `main` | Integración: donde se juntan los cambios de todos. Rama por defecto del repositorio. | PR desde las ramas personales. El push directo no está bloqueado, pero se reserva a Manu y Jorge para casos puntuales. | Construye y prueba. **No publica nada.** |
| `manu` | Trabajo de Manu. | Manu | Construye y prueba en cada push. |
| `jorge` | Trabajo de Jorge. | Jorge | Construye y prueba en cada push. |
| `ramirazo` | Trabajo de Ramirazo. | Ramirazo | Construye y prueba en cada push. |
| `donovan` | Trabajo de Donovan. | Donovan | Construye y prueba en cada push. |
| `alejandro` | Trabajo de Alejandro. | Alejandro | Construye y prueba en cada push. |
| `hotfix/<tema>` | Arreglo urgente de algo ya publicado (ver [Arreglos urgentes](#arreglos-urgentes-hotfix)). | Manu o Jorge | Construye y prueba. Temporal: se borra al terminar. |

```mermaid
flowchart LR
    manu[manu] --> main
    jorge[jorge] --> main
    ramirazo[ramirazo] --> main
    donovan[donovan] --> main
    alejandro[alejandro] --> main
    main -->|"PR de promoción<br/>CI en verde"| produccion
    hotfix["hotfix/…"] -.->|urgencias| produccion
    produccion -->|"imagen firmada :latest<br/>ISO · página de progreso"| usuarios[(Equipos instalados)]
```

Las ramas personales son **de larga duración**: no se borran al fusionar un PR. Si alguien
necesita trabajar en dos cosas a la vez, puede crear ramas temporales con la forma
`<nombre>-<tema>` (por ejemplo `jorge-wifi`). No uses `<nombre>/<tema>`: git no permite
tener a la vez una rama `jorge` y otra `jorge/wifi`. `just equipo` y la página de
progreso leen también estas ramas mientras tengan commits que `main` no tiene, así que el
resto del equipo ve lo que llevan.

## Día a día

### 1. Empezar: tu rama, al día con `main`

```bash
git fetch origin
git switch jorge            # tu rama (la primera vez: git switch -c jorge origin/jorge)
git merge origin/main       # trae lo último que se ha integrado
```

Hazlo **antes de empezar cada tarea**. Cuanto más tiempo pasa tu rama sin traer `main`,
más conflictos tendrás al abrir el PR.

### 2. Trabajar y hacer commits

Las convenciones son las de [CLAUDE.md](../CLAUDE.md#convenciones):

- Commits pequeños, en español, en imperativo y con el área delante:
  `imagen: añadir el corrector de catalán`, `docs: explicar la promoción a produccion`.
  Áreas: `imagen`, `core`, `tools`, `ci`, `docs`, `progreso`.
- Al terminar una tarea, actualiza `progress/roadmap.yml` **en el mismo commit**.
- Antes de subir: `just check` (y `just build && just test` si tocas la imagen).
- Nunca una contraseña en el repo, ni de prueba (ver [CLAUDE.md](../CLAUDE.md#seguridad-reglas-que-no-se-negocian)).

```bash
git push origin jorge
```

Cada push a tu rama lanza el CI completo (lint, construcción y prueba de humo). No publica
nada: puedes subir tantas veces como quieras.

### 3. Pull request a `main`

Cuando la tarea está terminada y el CI de tu rama está en verde:

1. En GitHub: **Pull requests → New pull request**, base `main`, compare `jorge`.
   O desde la terminal: `gh pr create --base main --head jorge`.
2. Rellena la plantilla (qué cambia, por qué, cómo se ha probado, impacto en privacidad).
3. Ponle la etiqueta del área (`area: imagen`, `area: docs`…).
4. GitHub pide revisión a Manu y Jorge automáticamente (`.github/CODEOWNERS`). En `main` la
   revisión es recomendable, no obligatoria: si el cambio toca privacidad, red, firma o
   reversibilidad, **espera a que alguien lo revise**.
5. Fusiona con **"Create a merge commit"** (no *squash* ni *rebase*: con ramas de larga
   duración, el *squash* hace que tu rama y `main` diverjan y el siguiente PR arrastre
   conflictos falsos).

### 4. Después de fusionar

Vuelve al paso 1: `git fetch origin && git merge origin/main` en tu rama. Así tu rama queda
igual que `main` más lo que vayas haciendo.

## Promoción a `produccion`

Es el paso que hace llegar los cambios a los usuarios: al fusionarse, el CI publica la
imagen firmada como `ghcr.io/<propietario>/soia:latest` y los equipos instalados la
descargan en su siguiente actualización automática. Por eso tiene reglas más estrictas.

**Quién:** la **deciden Manu o Jorge**, y la abre y fusiona cualquiera de ellos (o su IA, si
se lo piden). Desde el 17/12/2026 no hace falta aprobación de otra persona (decisión 32):
la garantía es el CI en verde y la lista de comprobación de abajo.

**Cuándo:** cuando `main` tiene cambios que merecen llegar a los usuarios y están probados.
Antes de abrirla:

- [ ] El último CI de `main` está en verde.
- [ ] Si cambia la imagen o el instalador: probado en VM con
      [docs/pruebas-virtualbox.md](pruebas-virtualbox.md) (o, como mínimo, los puntos
      afectados).
- [ ] `progress/roadmap.yml` refleja lo que entra.
- [ ] Si sube la versión, `VERSION` está actualizado.

**Cómo:**

```bash
gh pr create --base produccion --head main \
  --title "Promoción a producción: $(date +%Y-%m-%d)" --label "promoción" \
  --body "Cambios desde la última promoción: …"
```

GitHub lista en el PR todos los commits que entran. Cuando el CI está en verde, se fusiona con **"Create a merge commit"** (es el único método permitido en
`produccion`).

El CI del PR **enciende la imagen** en una máquina virtual y comprueba que llega a la pantalla de
inicio sin servicios fallidos (`image/tests/arranque.sh`). También actualiza desde la versión
publicada y vuelve atrás (`image/tests/actualizacion.sh`, decisión 63). Si algo falla, el artefacto
`soia-vm-…` trae la captura de pantalla, la consola y los avisos del sistema. Las mismas pruebas se
repiten en `produccion` antes de publicar, también en la reconstrucción diaria. La ISO se instala sola
en una máquina virtual con 4 GB antes de guardarse (`image/tests/iso.sh`, decisión 65); si falla, no hay
ISO y el artefacto `soia-prueba-iso-…` enseña dónde se paró.

**Después:** comprueba en *Actions → Construir imagen* (rama `produccion`) que se publicó y
firmó, y que la página de progreso se actualizó. En un equipo de pruebas,
`sudo bootc upgrade` debe ofrecer la versión nueva.

> **Volver atrás.** Si una versión publicada falla, cada equipo puede volver a la anterior
> con `sudo bootc rollback`. Para retirarla para todos, se revierte el cambio en
> `produccion` con un hotfix (abajo), nunca reescribiendo la historia de la rama.

## Arreglos urgentes (hotfix)

Para un fallo grave en lo ya publicado que no puede esperar a la siguiente promoción
(por ejemplo, la actualización deja equipos sin arrancar):

```bash
git fetch origin
git switch -c hotfix/arranque origin/produccion
# … el arreglo mínimo, con su commit …
git push origin hotfix/arranque
gh pr create --base produccion --head hotfix/arranque --label hotfix
```

Mismas reglas que una promoción (CI en verde). Al fusionarlo, **lleva el
arreglo también a `main`** para que la siguiente promoción no lo deshaga:

```bash
git switch main && git pull && git merge origin/produccion && git push origin main
git push origin --delete hotfix/arranque
```

## Reglas de protección

Configuradas en GitHub (*Settings → Rules → Rulesets*):

| Regla | Ramas | Qué impide |
|---|---|---|
| **Proteger produccion** | `produccion` | Push directo, reescribir la historia (*force push*) y borrarla. Exige PR (sin aprobación obligatoria desde el 17/12/2026), conversaciones resueltas, fusión con *merge commit* y tres comprobaciones en verde: `Origen del PR a produccion`, `Lint` y `Construir, probar, publicar y firmar`. |
| **Proteger main** | `main` | Reescribir la historia y borrarla. |
| **Ramas personales** | `manu`, `jorge`, `ramirazo`, `donovan`, `alejandro` | Borrarlas. Sí se puede reescribir su historia (`git push --force-with-lease`), pero solo lo hace su dueño. |

La comprobación `Origen del PR a produccion` (workflow [`ramas.yml`](../.github/workflows/ramas.yml))
rechaza cualquier PR a `produccion` que no venga de `main` o de `hotfix/…`: una rama
personal no puede saltarse la integración.

**Excepción de emergencia:** los administradores del repositorio pueden fusionar un PR a
`produccion` sin cumplir las reglas (GitHub muestra la casilla *"bypass rules"*). Solo si
el otro responsable no está disponible y es urgente, y dejando escrito en el PR por qué.
Nadie, tampoco un administrador, puede hacer push directo a `produccion`.

## Qué publica cada rama (CI)

| Workflow | Rama personal / `main` | PR a `main` o `produccion` | `produccion` |
|---|---|---|---|
| Construir imagen (`build.yml`) | Lint + construir + prueba de humo | Además: pruebas de arranque y de actualización en VM | Además: pruebas en VM; publica en GHCR, firma, instala la ISO en una VM y la guarda, y disco de pruebas |
| Instalador (`instalador.yml`) | — | Si cambia el instalador: construye la ISO y la instala sola en una VM | — |
| Acierto del asistente (`acierto.yml`) | — | Si cambia lo que ve el modelo, lo mide antes y después | — |
| Publicar versión (`publicar-version.yml`) | — | — | A mano: prepara en borrador la descarga pública de una ISO ya probada |
| Página de progreso (`pages.yml`) | — | Valida y prueba si toca `progress/` | Genera y publica la página |
| Ramas (`ramas.yml`) | — | Solo en PR a `produccion`: comprueba el origen | — |
| Reconstrucción diaria (`reconstruccion-diaria.yml`) | — | — | Cada día a las 10:05 UTC reconstruye y publica la imagen (sin ISO) para recoger los parches de seguridad de la base. Si ya se está construyendo `produccion`, no lanza nada |

`build.yml` firma la imagen **antes** de mover `latest`, la etiqueta que siguen los equipos. Si
una ejecución de `produccion` falla o se cancela a medias, `latest` se queda en la última imagen
firmada. Solo hay una construcción por rama a la vez: una promoción nueva cancela la anterior, y
entonces la ISO es la de la nueva.

### Publicar una versión

La ISO de cada promoción es un artefacto de Actions: sirve para probarla, pero pide cuenta de GitHub
y caduca a los 14 días. La **descarga pública** son las
[versiones de GitHub](https://github.com/maanuuvegasCreator/soia/releases), y solo se publica una ISO
que alguien haya instalado antes:

1. Instala la ISO de la promoción siguiendo [pruebas-virtualbox.md](pruebas-virtualbox.md).
2. Lanza el workflow [`publicar-version.yml`](../.github/workflows/publicar-version.yml) con el número
   de la ejecución de «Construir imagen» de la que salió esa ISO:

   ```bash
   gh workflow run publicar-version.yml --ref produccion -f ejecucion=<número>
   ```

   Parte la ISO, firma las sumas y comprueba que lo subido es idéntico a lo probado.
3. Queda **en borrador**, sin que nadie de fuera la vea. Manu o Jorge la revisan en *Releases* y
   pulsan **Publish release**.

No hace falta una versión nueva por cada promoción: los equipos se actualizan solos. Conviene cuando
cambia el instalador o cuando la ISO publicada se queda muy atrás.

La página de progreso muestra el estado de `produccion`: lo que sale en ella es lo que
reciben los usuarios. Lo que está solo en `main` todavía no aparece.

## Personas y accesos

| Persona | Rama | Cuenta de GitHub | Acceso |
|---|---|---|---|
| Manu | `manu` | `maanuuvegasCreator` | Administrador. Decide y fusiona promociones. |
| Jorge | `jorge` | `JorgeAlonso39` | Escritura. Decide y fusiona promociones. |
| Donovan | `donovan` | `Donovan04` | Invitación enviada (pendiente de aceptar). |
| Ramirazo | `ramirazo` | pendiente | Hay que invitarle como colaborador. |
| Alejandro | `alejandro` | pendiente | Hay que invitarle como colaborador. |

### Dar de alta a una persona nueva

1. Invitarla: *Settings → Collaborators → Add people* (rol **Write**).
2. Crear su rama desde `main`: `git push origin origin/main:refs/heads/<nombre>`.
3. Añadir la rama a la regla **Ramas personales** (*Settings → Rules → Rulesets*).
4. Añadirla a las tablas de este documento.

## Problemas frecuentes

| Síntoma | Qué pasa y qué hacer |
|---|---|
| Mi PR a `produccion` falla en *Origen del PR a produccion* | Viene de tu rama personal. Ciérralo y ábrelo contra `main`. |
| El botón de fusionar de `produccion` está gris | Alguna comprobación no está en verde o hay conversaciones sin resolver. GitHub dice cuál. |
| `git push` a `produccion` rechazado | Es lo esperado: a `produccion` solo se llega por PR. |
| Conflictos al abrir el PR a `main` | Trae `main` a tu rama (`git merge origin/main`), resuelve los conflictos en tu equipo, haz commit y push. El PR se actualiza solo. |
| Mi rama tiene commits de otros que ya están en `main` | Es normal tras `git merge origin/main`; el PR solo muestra lo que `main` aún no tiene. |
| Quiero empezar mi rama de cero | `git switch <tu-rama> && git reset --hard origin/main && git push --force-with-lease`. Pierdes lo que no estuviera en `main`. |
