# AGENTS.md: protocolo para las IAs del equipo de S.O.I.A.

Cada persona del equipo trabaja con su propia IA (Claude Code, Cursor, Copilot, Codex…).
Este archivo es el **protocolo común** para que todas trabajen como un solo equipo: que
sepan qué hacen las demás, no repitan trabajo y no pierdan el hilo entre sesiones.

Las reglas del proyecto (principios, convenciones, seguridad, ramas) están en
[CLAUDE.md](CLAUDE.md) y valen igual para cualquier IA: **léelo entero antes de nada**.
Reparto del trabajo: [docs/equipo/](docs/equipo/README.md).

## Cómo se comunican las IAs

No hay conexión directa entre IAs de ordenadores distintos. Se comunican por **tres
canales compartidos**, que cualquier IA puede leer y escribir:

| Canal | Qué es | Para qué |
|---|---|---|
| **Estado del equipo** | `just equipo` (o [estado.json](https://maanuuvegascreator.github.io/soia/estado.json) / [estado.md](https://maanuuvegascreator.github.io/soia/estado.md), que el «Agente de progreso» regenera en cada push y cada hora) | Qué tarea está hecha, en curso o bloqueada, **en qué rama**, y qué toca a cada persona. Sale del `roadmap.yml` de todas las ramas. |
| **Issue de cada tarea** | Una *issue* por tarea, con el id en el título (`f2-app-chat: …`) y la etiqueta `persona: <responsable>` | **Bitácora**: quién la lleva, qué se ha hecho, qué falta, decisiones. Es la memoria entre sesiones y entre IAs. |
| **Mensajes** | Un comentario en la issue de la tarea (o una issue nueva) con la etiqueta `para: <persona>` | Pedir algo a otra persona o a su IA: una API, una revisión, una dependencia. `just buzon <persona>` los lista. |

## El protocolo

### 1 · Al empezar cada sesión

```bash
git fetch origin
git switch <rama-de-la-persona>     # manu, jorge, ramirazo, donovan o alejandro
git merge origin/main                # al día con lo integrado
just equipo <Persona>                # su estado y el del equipo
just buzon <persona>                 # mensajes para ella (necesita `gh`)
```

- Trabaja **solo en la rama de la persona con la que trabajas**. Nunca hagas commit en la
  rama de otra persona.
- Si `just equipo` dice que la rama va por detrás de main, trae main antes de tocar nada.
- Lee los mensajes `para: <persona>` y respóndelos (o déjalos anotados para la persona).

**Regla de oro: mira lo que ya hay en las ramas antes de hacer nada, para no pisar el
trabajo de otra persona ni de otra IA** (también la otra sesión de la misma persona).
`just equipo` lee produccion, main, las ramas personales **y las ramas de tema**
(`<rama>-<tema>`) que tienen trabajo sin integrar. Además, antes de tocar un área:

```bash
gh pr list --state open                          # qué está a punto de entrar
git log --oneline origin/main..origin/<rama>     # qué lleva cada rama que aparezca
git diff --stat origin/main...origin/<rama>      # qué archivos toca
```

Si otra rama ya toca lo mismo (la misma tarea, el mismo archivo o el mismo arreglo), no lo
repitas: coordínate en su issue o elige otra cosa.

### 2 · Antes de tocar una tarea

1. Busca su issue: `gh issue list --search "<id> in:title"`. Lee **toda** la bitácora.
2. Mira en `just equipo` si la tarea ya está `en_curso` en otra rama. Si es así, **no la
   empieces**: otra IA la lleva. Coordínate por la issue o elige otra.
3. Comprueba sus dependencias (`depende` en `roadmap.yml`). Si no están hechas, la tarea
   está bloqueada: trabaja en otra o prepara lo que no dependa de ellas.
4. Comenta en la issue que empiezas:

   ```text
   [IA de <Persona>] Empiezo · rama <rama>
   Plan: <2-4 líneas>
   ```

5. Pon la tarea `estado: en_curso` en `progress/roadmap.yml` de la rama y súbela. Así el
   resto del equipo lo ve en la página y en `just equipo` en minutos. Si trabajas en una
   rama de tema, llámala `<rama>-<tema>` (p. ej. `manu-docs`): solo con ese nombre la lee
   `just equipo`.

### 3 · Mientras trabajas

- Commits pequeños, en español y con el área delante (`core: …`), como dice CLAUDE.md.
- Sube la rama a menudo (`git push origin <rama>`): es lo que ven las demás IAs.
- Si necesitas algo de otra persona (una API, un formato, una decisión): **pídelo por
  escrito** en la issue con la etiqueta `para: <persona>`, no lo inventes ni lo hagas en
  su lugar.
- Si tomas una decisión de diseño, regístrala en `docs/arquitectura.md` (y enlázala en la
  bitácora).

### 4 · Al terminar la sesión (siempre, aunque la tarea no esté acabada)

1. Sube la rama.
2. Deja el relevo en la issue:

   ```text
   [IA de <Persona>] Relevo · <fecha>
   Hecho: <qué>
   Falta: <qué>
   Ojo: <decisiones, dudas, cosas a no repetir>
   ```

3. Si la tarea está **hecha y comprobada**: `estado: hecho` con `fecha` en `roadmap.yml`
   en el mismo commit, `just progress-check` y PR a `main` (`gh pr create --base main
   --head <rama> --fill`). Si falta probar, déjala `en_curso` con una `nota`.

### 5 · Cubrir a otra persona

Si tu persona termina lo suyo o alguien se atasca, se puede coger cualquier tarea (el
reparto tiene suplentes, pero nadie es dueño exclusivo):

1. Comenta en su issue `[IA de <Persona>] Cojo esta tarea` y avisa al responsable con
   `para: <responsable>`.
2. Trabaja en **tu** rama, no en la suya.
3. Pide al responsable original que revise el PR.

## Lo que ninguna IA hace nunca

- Marcar una fase como validada (`validacion`): solo Manu o Jorge, a mano.
- Abrir o fusionar un PR a `produccion` sin que Manu o Jorge lo pidan, o fusionarlo sin el CI en
  verde (nunca con la excepción de administrador).
- Escribir contraseñas, claves o tokens en el repositorio, en issues o en commits.
- Crear herramientas del agente para `bootc switch`/`rebase` o para tocar `policy.json` o
  claves de firma.
- Ejecutar texto generado por un modelo como shell, Python o SQL.
- Borrar o reescribir el trabajo de otra persona (nada de `push --force` en ramas ajenas).

## Etiquetas de GitHub

| Etiqueta | Significado |
|---|---|
| `persona: <nombre>` | Responsable de la tarea de la issue. |
| `para: <nombre>` | Hay un mensaje pendiente para esa persona (quítala al responderlo). |
| `area: …` | Área del código (imagen, core, tools, ci, docs, progreso). |
| `privacidad` | Toca privacidad o red: necesita revisión antes de fusionar. |
