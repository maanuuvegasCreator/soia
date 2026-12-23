# Página pública de progreso

Una página web que muestra, en porcentajes, cuánto llevamos hecho de S.O.I.A. Se genera
sola en cada push a `produccion` (la rama que publica; ver [ramas.md](ramas.md)) y se
publica en GitHub Pages. Muestra, por tanto, lo que ya ha llegado a los usuarios: lo que
solo está en `main` aparece después de la siguiente promoción.

- **Dirección:** `https://<propietario>.github.io/<repositorio>/progreso/` (GitHub pone el
  propietario en minúsculas). En la raíz está la **web pública** del proyecto
  (`web/`, ver «La web pública» más abajo); `estado.json` y `estado.md` siguen en la raíz.
- **Fuente única de verdad:** [`progress/roadmap.yml`](../progress/roadmap.yml).
- **Generador:** `progress/soia_progress/` (Python; solo usa PyYAML).
- **Workflow:** [`.github/workflows/pages.yml`](../.github/workflows/pages.yml).

## Cómo funciona

```
progress/roadmap.yml ──► validar ──► pruebas ──► generar site/ ──► GitHub Pages
                         (check)     (pytest,                     (deploy-pages)
                                     ruff, mypy)
        + git log (últimos 20 commits y commit de cada tarea)
        + API de GitHub (resultado del último build de la ISO)
        + roadmap.yml de main y de cada rama personal (solo datos, con `git show`)
```

1. **Validar.** `python -m soia_progress check` revisa la estructura, los estados
   permitidos, que los pesos de cada etapa sumen 100, que no haya ids repetidos, que las tareas hechas
   tengan fecha y que solo Manu o Jorge figuren como validadores.
2. **Probar.** Pruebas del cálculo, de la validación y de la página, incluida una que
   comprueba que el HTML no carga nada externo.
3. **Generar.** `python -m soia_progress build --web ../web` escribe la web pública en
   `site/` (`index.html`, `estilo.css`, `favicon.svg`, `img/`), la página de progreso en
   `site/progreso/` (`index.html`, `style.css`, `favicon.svg`) y el estado del equipo para
   las IAs: `site/estado.json` y `site/estado.md` (ver [AGENTS.md](../AGENTS.md)). Sin
   `--web`, la página de progreso va en la raíz, como antes (útil en local).
4. **Publicar.** `actions/upload-pages-artifact` + `actions/deploy-pages`.

Si el paso 1 o el 2 fallan, el workflow se para y **no se publica nada**: sigue en línea
la última versión buena. Nunca se publica una página rota.

### Cuándo se actualiza

| Evento | Qué hace |
|---|---|
| Push a `produccion` (promoción o hotfix) | Valida, prueba, genera y publica. |
| Termina el workflow "Construir imagen" en `produccion` (bien o mal) | El «Agente de progreso» la relanza sobre `produccion`, para mostrar el resultado final de la ISO. |
| PR hacia `main` o `produccion` que toque `progress/` | Solo valida y prueba (no publica). Así un PR no puede romper la página. |
| A mano (Actions → "Página de progreso" → Run workflow) | Igual que un push (siempre genera desde `produccion`). |
| Push a **cualquier otra rama** (main o personales) y **cada hora** | El workflow «Agente de progreso» (`agente-progreso.yml`) relanza esta página sobre `produccion`, para que muestre el trabajo de todas las ramas en pocos minutos. |

### El trabajo de todas las ramas

La página se genera con el código de `produccion`, pero **lee el `roadmap.yml` de
`produccion`, `main` y la rama de cada persona** (`rama:` en `proyecto.equipo`), solo como
datos (`git show`, nunca ejecuta nada de esas ramas), y los combina
(`progress/soia_progress/branches.py`):

- **El plan** (fases, tareas, responsables, dependencias) sale de `main`.
- **El estado de cada tarea** es el más avanzado que tenga en cualquier rama, y la página
  dice dónde está: *publicado* (produccion), *integrado en main* o *en la rama de X*.
- Una rama cuyo `roadmap.yml` no es válido se ignora y se avisa (no rompe la página).
- **Tres niveles de progreso:** publicado (lo que reciben los usuarios), integrado (main)
  y con ramas (incluye el trabajo aún sin integrar). Cada uno incluye al anterior.

Lo mismo, en local y para las IAs: `just equipo [Persona]` (Markdown) o
`python -m soia_progress equipo --json` (el mismo formato que `estado.json`).

Es independiente del workflow de la imagen: si la ISO falla, la página se publica igual y
muestra el fallo.

### Estado del último build de la ISO

La ISO la construye el job **"ISO pública"** del workflow `build.yml` ("Construir imagen").
El generador consulta la API de GitHub **durante el build** (con el `GITHUB_TOKEN` del
workflow, permiso `actions: read`) y escribe el resultado en el HTML:

- Se usa la ejecución más reciente de `produccion` (variable `BUILD_BRANCH`) en la que se
  intentó construir la ISO.
  Las ejecuciones que no la construyen a propósito (la reconstrucción diaria programada)
  se saltan.
- Si la imagen falló y por eso la ISO no llegó a construirse, se muestra como **Fallido**:
  nunca se esconde un fallo detrás de una ISO antigua que salió bien.
- Si GitHub no responde, la página se publica igual con "Sin datos" y el motivo.

Si se renombra el workflow o el job, hay que actualizar `agente-progreso.yml`
(`workflow_run`) y `pages.yml` (variables `BUILD_WORKFLOW` /
`BUILD_JOB`). Si no, la página mostrará "Sin datos".

## Qué muestra la página

Está pensada para leerse cada día:

| Sección | Contenido | De dónde sale |
|---|---|---|
| **Hoy** | Progreso del producto en tres niveles (publicado, integrado, con ramas), cuántas tareas se pueden empezar, están en curso, bloqueadas o hechas, el último build de la ISO y **el siguiente paso de cada persona**. | `roadmap.yml` de todas las ramas. |
| **Equipo** | Una ficha por persona: su porcentaje, su rama (último cambio, commits sin integrar, si le falta traer main), sus tareas en curso, las que puede empezar, las bloqueadas (y a qué esperan), las hechas y de cuáles es suplente. | `roadmap.yml` de todas las ramas + `git`. |
| **Tablero** | Todas las tareas en columnas: bloqueadas, para empezar, en curso, hechas, con su responsable y dónde están. | Igual. |
| **Novedades** | Un diario agrupado por día ("Hoy", "Ayer"…): tareas terminadas ese día y cada cambio con su **explicación completa** (el cuerpo del commit), su área (Imagen, CI, Documentación…) y su enlace. Gráfico de actividad de 30 días. | `git log` (hasta 300 commits) y las fechas de `roadmap.yml`. |
| **Hoja de ruta** | Tabla de fases (estado, progreso, tareas, peso, validación) y el detalle desplegable de cada fase con sus tareas, fecha y commit. | `roadmap.yml` + historial. |
| **Calidad y CI** | Resultado del último build de la ISO y de cada job del último build en `produccion`, con su duración. | API de GitHub, en el build. |
| **Para las IAs** | El protocolo de coordinación (resumen de AGENTS.md) y los enlaces a `estado.json` / `estado.md`. | Texto fijo. |
| **Metodología** | Cómo se calcula, privacidad y equipo. | Texto fijo + `roadmap.yml`. |

La evolución del progreso publicado y el gráfico de actividad están en **Novedades**. Sin
datos de ramas (`build --no-branches`) se muestra el resumen clásico en lugar de Hoy,
Equipo y Tablero.

Por eso conviene escribir **commits con cuerpo**: la primera línea es el título del cambio y
el resto aparece en "Novedades" como explicación (los párrafos y las listas con `- ` se
respetan).

Los gráficos son SVG generados en el build (una sola serie, color validado para modo claro
y oscuro), con tooltip nativo en cada punto o barra y una tabla con los mismos datos.

## Seguridad: qué se publica y qué no

La página es pública, así que el generador aplica tres protecciones (`soia_progress/safety.py`):

1. **Sin correos.** Quita de los commits los trailers (`Co-Authored-By:`, `Signed-off-by:`…)
   y sustituye cualquier dirección de correo que quede por `[correo]`.
2. **Sin secretos.** Antes de escribir la página busca cosas con forma de token de GitHub,
   clave privada (incluida la de cosign), claves de AWS o de API, y el propio `GITHUB_TOKEN`
   del build. Si encuentra algo, **no escribe la página y el CI falla**: nunca se publica.
3. **Sin datos del visitante.** Sin JavaScript, sin recursos externos, sin cookies (ver
   "Privacidad de la página").

Lo que sí es público, a propósito: el progreso, los títulos y explicaciones de los commits
(el repositorio ya es público), los nombres de pila y roles del equipo y los enlaces a GitHub.

En el repositorio, además, están activos el escaneo de secretos con bloqueo en el push, las
alertas de Dependabot, el canal privado para reportar vulnerabilidades, la aprobación
obligatoria de workflows de colaboradores externos y las reglas de ramas de
[ramas.md](ramas.md) (nadie escribe directamente en `produccion`). Los commits usan el correo *noreply* de GitHub.

## Cálculo

- **Tarea:** `hecho` = 100 %, `en_curso` = 50 %, `pendiente` = 0 %.
- **Fase:** media de sus tareas.
- **Etapa:** media de sus fases ponderada por su `peso` (los pesos de cada etapa suman 100).
- **Total:** el de la última etapa. Las anteriores se enseñan aparte, con su propio porcentaje, y
  la evolución empieza de cero con cada una.
- Los porcentajes se muestran **redondeados hacia abajo**: la página nunca enseña 100 %
  si no se ha llegado.

### Estado de cada fase

| Estado | Cuándo |
|---|---|
| Pendiente | 0 % (ninguna tarea empezada). |
| En curso | Entre 0 % y 100 %. |
| Pendiente de prueba | 100 % pero ninguna persona la ha validado todavía. |
| Completada | 100 % **y** validada por Manu o Jorge. |

La **fase actual** (la destacada) es la primera con tareas sin terminar de la última etapa que tenga
alguna. Una fase al 100 %
que espera su prueba ("Pendiente de prueba") no tapa a la siguiente: sigue apareciendo así en
la hoja de ruta hasta que Manu o Jorge la validen. Si todas están al 100 %, la actual es la
primera que espera su prueba.

## Formato de `roadmap.yml`

```yaml
fases:
  - id: f1                       # único, minúsculas, cifras y guiones
    nombre: "ISO base SOIA"
    descripcion: "Frase corta."
    etapa: 1                     # opcional (1 si no está): en orden y sin saltos
    peso: 10                     # entero; las fases de una misma etapa suman 100
    validacion: {validada: false, validada_por: null, fecha: null}
    tareas:
      - {id: f1-cosign, titulo: "Firma con cosign", estado: hecho, fecha: 2026-12-20}
      - {id: f1-countme, titulo: "countme desactivado", estado: en_curso, nota: "Falta probarlo en VM."}
      - {id: f1-prueba-vbox, titulo: "Prueba en VirtualBox", estado: pendiente}
```

Campos de una tarea:

| Campo | Obligatorio | Notas |
|---|---|---|
| `id` | Sí | Único en todo el archivo (también frente a los ids de fase). Convención: `fN-algo`. |
| `titulo` | Sí | Lo que se ve en la página. |
| `estado` | Sí | `pendiente`, `en_curso` o `hecho`. |
| `fecha` | Si está `hecho` | `AAAA-MM-DD`, el día en que se terminó. |
| `commit` / `pr` | No | Solo en tareas `hecho`. Normalmente no hace falta (ver abajo). |
| `nota` | No | Texto corto; útil en `en_curso` para decir qué falta. |
| `responsable` | No | Persona de `proyecto.equipo` que lleva la tarea (cuenta en su porcentaje). |
| `suplente` | No | Persona que puede cubrirla. Distinta del responsable. |
| `depende` | No | Lista de ids de tareas que tienen que estar hechas antes: `[f2-llamacpp-servicio]`. Sin ciclos. |

Cada persona de `proyecto.equipo` puede llevar `rama:` (su rama personal): la página la lee
para mostrar su trabajo aunque no esté integrado.

**Cada tarea va en una sola línea** empezando por `- {id: ...,`. El validador lo exige
porque así el generador puede encontrar en el historial de git **el commit que pasó la
tarea a `hecho`** y enlazarlo. Por eso no hay que escribir el hash a mano (además, un
commit no puede contener su propio hash). Si se edita después el título de una tarea ya
hecha, el enlace sigue apuntando al commit que la terminó. `commit:` o `pr:` escritos a
mano tienen prioridad.

`hecho` quiere decir hecho **y comprobado** (construye, pasa sus pruebas). Lo escrito pero
sin probar es `en_curso`, con una `nota`.

## Cómo añadir una tarea

1. Añade una línea a la fase que corresponda:
   `- {id: f2-nueva-cosa, titulo: "Nueva cosa", estado: pendiente}`
2. `just progress-check`
3. Commit en el mismo cambio que la origina.

Añadir tareas baja el porcentaje de su fase: es lo esperado, el trabajo real ha crecido.

## Cómo validar una fase (solo Manu o Jorge)

Una fase se valida **a mano**, después de probarla, por una de las personas con
`puede_validar: true` en `proyecto.equipo`. Ninguna IA ni script lo hace.

1. Comprueba que la fase está al 100 % (la página dice "Pendiente de prueba").
2. Pruébala según su criterio de salida (para la fase 1: `docs/pruebas-virtualbox.md`).
3. Edita su línea `validacion`:
   ```yaml
   validacion: {validada: true, validada_por: Manu, fecha: 2027-01-15}
   ```
4. `just progress-check`, commit (`progreso: validar la fase 1`), PR a `main` y promoción a
   `produccion` (la página se actualiza con la promoción).

El validador rechaza cualquier nombre que no sea de una persona con `puede_validar: true`
y exige la fecha. Si después se añaden tareas a una fase validada, deja de estar al 100 % y
vuelve a "En curso" (el validador avisa).

## Ver la página en local antes de publicar

Requisitos: Python 3.11 o posterior y las dependencias.

```bash
python3 -m pip install -r progress/requirements.txt   # o en un venv
just progress-check     # valida roadmap.yml
just progress-test      # pruebas, ruff y mypy
just progress-serve     # genera site/ y lo sirve en http://127.0.0.1:8000
```

Sin `just` (por ejemplo en Windows, donde el intérprete suele llamarse `python`):

```bash
cd progress
python -m soia_progress check
python -m pytest
python -m soia_progress build --offline --out ../site
python -m http.server --bind 127.0.0.1 --directory ../site 8000
```

`--offline` no consulta la API de GitHub (el bloque de la ISO dirá "No consultado").
Las ramas se leen de tu copia local (`git fetch origin` antes para verlas al día). Para
previsualizar cambios del plan que aún no están en main, añade `--plan-local`.
Para verlo con datos reales, quita `--offline` y añade
`--workflow build.yml --job "ISO pública"`; con un repositorio público no hace falta token.

## Privacidad de la página

S.O.I.A. promete privacidad verificable, y la página también:

- **No carga nada externo:** ni fuentes, ni CDNs, ni scripts, ni analítica, ni cookies.
  Usa la tipografía del sistema del visitante.
- **No tiene JavaScript.** Las listas desplegables son `<details>` de HTML.
- **Lo impone el navegador:** la página lleva una Content-Security-Policy
  (`default-src 'none'; style-src 'self'; img-src 'self'`) que bloquea cualquier recurso
  externo aunque alguien lo añadiera por error. Una prueba automática
  (`progress/tests/test_render.py`) comprueba la CSP y que el HTML y el CSS no referencian
  nada de fuera.
- **Los datos de GitHub se piden en el build,** no desde el navegador del visitante.
- `referrer` desactivado: al pulsar un enlace a GitHub no se envía desde qué página vienes.

Lo que no controlamos: GitHub Pages, como alojamiento, registra las visitas (dirección IP,
navegador) según la política de privacidad de GitHub. Si algún día esto no es aceptable,
el sitio es estático y se puede alojar en cualquier otro sitio sin cambios.

## Primera puesta en marcha (una sola vez)

1. Repositorio en GitHub → **Settings → Pages → Build and deployment → Source:
   "GitHub Actions"**.
2. Push a `produccion` (o Actions → "Página de progreso" → Run workflow).
3. La dirección aparece en el resumen del workflow y en Settings → Pages.

El repositorio debe ser público (GitHub Pages en repos privados requiere un plan de pago).

## Problemas frecuentes

| Síntoma | Causa probable |
|---|---|
| El workflow falla en "Validar roadmap.yml" | El mensaje dice qué línea y por qué. Corrígelo y vuelve a hacer push. |
| Falla en "Desplegar" con un error de Pages | Pages no está configurado con Source "GitHub Actions" (ver arriba). |
| El bloque de la ISO dice "Sin datos" | Aún no se ha ejecutado la ISO en `produccion`, o se renombró el workflow/job (ver arriba). |
| Una tarea hecha no tiene enlace al commit | No está en una sola línea, o aún no se ha hecho commit del cambio a `hecho`. |

## La web pública (`web/`)

La web del proyecto (`f7-web-publica`) es HTML estático escrito a mano en
[`web/index.html`](../web/index.html) y [`web/estilo.css`](../web/estilo.css). El generador
(`progress/soia_progress/web.py`) solo:

- rellena cuatro huecos: `{{csp}}` (la misma Content-Security-Policy que el progreso),
  `{{progreso}}` (el porcentaje publicado), `{{fases}}` (una barra por fase) y `{{fecha}}`;
- copia las imágenes del README (`docs/readme/asistente.svg` y `docs/readme/capturas/`), para
  no tener dos copias de cada captura.

Las mismas reglas que la página de progreso: **nada externo, sin JavaScript, sin cookies ni
analíticas**. Lo comprueban las pruebas (`progress/tests/test_web.py`), que además revisan
que todo lo que la web carga o enlaza dentro del sitio existe. En los PR que tocan `web/` o
`docs/readme/`, el workflow genera la web (sin publicarla) para comprobar que no falta nada.

Para verla en local:

```bash
cd progress && python -m soia_progress build --offline --no-branches --out ../site --web ../web
# y abrir site/index.html en el navegador
```
