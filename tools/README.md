# tools/ — catálogo cerrado de herramientas del agente

El asistente **solo** puede actuar a través de estas herramientas: el modelo elige una y sus
argumentos, el agente lo valida contra el manifiesto y el ejecutor la aplica con permisos y
deshacer. No hay herramienta para "ejecutar un comando" (principio 3). Formato definido en
la decisión 38; código en [core/soia_core/](../core/soia_core/).

¿Vas a crear una? Empieza por la guía paso a paso, con un ejemplo real:
[Crear una herramienta](../docs/crear-una-herramienta.md). Aquí está la referencia completa.

## Una herramienta = una carpeta

```
tools/
  disk_usage/
    manifest.toml     # qué es, qué argumentos acepta, qué permiso pide, cómo se deshace
    tool.py           # plan(), apply(), undo()
    test_tool.py      # pruebas, incluida la del deshacer
```

### `manifest.toml`

```toml
nombre = "disk_usage"              # id en inglés: minúsculas, cifras y guiones bajos
titulo = "Espacio en el disco"     # cómo se la nombra a la persona; el modelo no lo lee
descripcion = "Muestra el espacio libre de cada disco."   # en español: la lee el modelo
permiso = "leer"                   # leer | usuario | sistema
reversible = true                  # false solo con permiso «sistema» y un «aviso»
red = false                        # true si necesita red (la usa el ejecutor, no el agente)
deshacer = "No cambia nada."       # cómo se deshace, en palabras (se enseña al usuario)
# nivel_minimo = "medio"           # no se le ofrece a un modelo más pequeño (decisión 67)
# aviso = "…"                      # obligatorio si reversible = false: qué se pierde

[argumentos.ruta]
tipo = "texto"                     # texto | entero | numero | booleano | herramienta | argumentos
descripcion = "Carpeta a medir."   # la lee el modelo
obligatorio = false
# opciones = ["a", "b"]            # valores permitidos
# minimo = 0 / maximo = 100        # entero o numero
# max_longitud = 200               # texto (nunca más de 2000)
# solo_si = { cada = "mes" }       # obligatorio si «cada» vale «mes»; prohibido si no

[[atajos]]                         # opcional: frases claras que no necesitan al modelo
frases = ["cuanto ocupa [la carpeta] {ruta}"]
# argumentos = { … }               # los que quiere decir la frase, además de los que lleva
```

**Un argumento que depende de otro** lleva `solo_si` (el otro tiene que ser obligatorio y con
`opciones`). **Una herramienta que repite otra** (`create_routine`) usa dos tipos más: `herramienta`,
el nombre de una herramienta que se puede repetir, y `argumentos` con `de = "herramienta"`, un objeto
con los argumentos de esa herramienta y *su* esquema. El modelo no puede dejarse nada: la gramática
tiene una alternativa por cada combinación, con todo lo que esa combinación necesita. Si escribe el nombre
de otra herramienta, va sin argumentos y `plan()` tiene que rechazarla (decisión 54).

### Atajos: las frases claras, sin el modelo

«Pon el modo oscuro» no necesita una IA. Las frases de `[[atajos]]` se entienden con reglas fijas,
**antes** de preguntar al modelo (decisión 72): al momento, sin equivocarse y con cualquier modelo,
también con los que no ven la herramienta por su `nivel_minimo`. Lo demás sigue igual: los
argumentos pasan la misma validación y un cambio se confirma igual. Una consulta contesta con su
`brief`, así que tiene que entenderse tal cual.

| Se escribe | Quiere decir |
|---|---|
| `sube el volumen` | Esas palabras, en ese orden. |
| `(sube\|aumenta) el volumen` | Una de las dos. |
| `[el] modo oscuro` | La palabra puede no estar. |
| `el volumen al {porcentaje}` | El valor de un argumento: un entero, una de sus `opciones` o un texto. |

- La frase tiene que ser **toda** la petición: «no pongas el modo oscuro» o «pon el modo oscuro
  cuando anochezca» le tocan al modelo. Pon solo frases que no dejen dudas; ante la duda, ninguna.
- Dan igual las mayúsculas, las tildes, los signos, la cortesía («oye, ¿puedes…, por favor?») y lo
  que enlaza con lo que se hablaba («vale, y ahora…»): no hace falta escribirlas. Con «¿puedes…?» o
  «quiero…», el verbo va en infinitivo: ponlo también.
- Si con frases no basta (en «recuérdame a las 6 llamar al médico» hay que separar el cuándo del
  qué), `tool.py` puede llevar además `understand(request)`: devuelve los argumentos, o `None` si no
  está claro. Con reglas fijas y sin efectos.
- Una frase exacta manda sobre otra con un texto cualquiera dentro. Si aun así dos herramientas
  entienden la misma petición, decide el modelo.

### `tool.py`

```python
from collections.abc import Mapping
from soia_core.tool import Outcome, Plan


def plan(args: Mapping[str, object]) -> Plan:
    """Qué va a hacer, SIN efectos. Es lo que se enseña para confirmar.

    Si cambia algo, undo_data es la instantánea del estado actual (leída sin tocar nada):
    el ejecutor la guarda en el historial ANTES de llamar a apply()."""
    return Plan(
        summary="Cambiar el tema a oscuro.",
        changes=("Tema: Breeze oscuro",),
        undo_data={"tema_anterior": ...},
    )


def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    """Lo hace. Si solo al actuar sabe algo más para deshacer, lo devuelve en undo_data."""
    return Outcome(result={...})


def undo(undo_data: Mapping[str, object]) -> None:
    """Vuelve al estado de la instantánea."""
```

Si `plan()` no acepta los argumentos, lanza `ArgumentError(motivo, hint="…")`. El motivo se le puede
enseñar a la persona; `hint` es solo para el modelo («Pregúntale cuándo»). Si no hay nada que cambiar,
lanza `NothingToDo("GIMP ya está instalada.")`: esa es la respuesta y no se confirma nada. Si la
herramienta también puede ir en una rutina, no lo lances: pon ese texto en `Plan.already`. El asistente
lo contesta igual, y la rutina se crea aunque hoy ya esté así.

Ejemplos completos (una de lectura y una reversible con su prueba de deshacer):
[core/tests/fixtures/buenas/](../core/tests/fixtures/buenas/).

## Niveles de permiso (decisión 38)

| Permiso | Para qué | Confirmación | Antes de actuar |
|---|---|---|---|
| `leer` | Solo consulta (espacio en disco, qué consume memoria…) o abre un programa: no cambia nada | No | — |
| `usuario` | Cambia la configuración del usuario (tema, fondo…) | Sí | Guarda lo necesario para deshacer |
| `sistema` | Cambia el sistema para todos (instalar un Flatpak del sistema, suspensión, arranque…) | Sí, explícita | Punto de restauración |

- Todo lo que cambia algo debe ser **reversible** (`undo_data` en `plan()` o en `apply()`);
  el ejecutor lo comprueba. Lo irreversible solo se admite con permiso `sistema` y un `aviso` de qué se
  pierde, que se enseña siempre antes de confirmar.
- Lo que el modelo contesta se lee como **datos** (JSON) y se valida contra el manifiesto:
  argumentos desconocidos, tipos o valores fuera de rango, herramientas que no existen…
  se rechazan sin ejecutar nada.
- Una consulta (`leer`) devuelve además `Outcome(result=…, brief="…")`: lo mismo contado en una o
  dos frases, redondeado y sin lo que no aporta («Memoria: quedan libres 3,7 GB de 7,7 GB»). Es lo
  único que lee el modelo; la app recibe `result` entero. En un equipo sin GPU, releer un JSON
  largo tarda más que contestar (decisión 58).

## Cómo se ejecuta un cambio (fase 4)

1. El modelo propone la herramienta; el agente **no** la ejecuta: la deja como propuesta en
   el ejecutor (`core/soia_core/executor.py`) y la interfaz enseña el plan.
2. Solo si el usuario la confirma (por el socket del agente, que el modelo no puede usar), el
   ejecutor recalcula el plan con el estado de ese momento, anota la acción y su instantánea
   en el historial (`~/.local/state/soia/historial.json`, 0600) y llama a `apply()`.
3. «Deshacer» llama a `undo()` con lo anotado. El historial se puede ver y borrar entero.

Las de nivel `sistema` (decisión 43) no hacen el cambio desde el agente: piden a un servicio
del sistema aparte que lo haga (hoy, `soia-instalador` para Flatpak: socket Unix, polkit y una
orden fija). El ejecutor no las ejecuta si `plan()` no ha devuelto `undo_data`: sin punto de
restauración no hay cambio.

## Rutinas (decisión 45)

Una herramienta de nivel `usuario`, reversible y sin red puede ir en una **rutina**, que el
agente repite solo cada día, semana o mes (`create_routine`, `list_routines`,
`delete_routine`; código en `core/soia_core/routines.py`). Al crearla, la persona confirma la
llamada exacta, con los argumentos ya validados. Cada ejecución pasa por el ejecutor como un
cambio confirmado: queda en el historial, con `origen`, y se puede deshacer. Por eso una
herramienta pensada para rutinas tiene que funcionar sin nadie delante. Ejemplo:
`clean_downloads` mueve a la papelera, no borra.

## ¿Elige bien el modelo? (`evaluacion.toml`)

`evaluacion.toml` reúne peticiones y lo que se acepta como primera respuesta del asistente: una
herramienta con ciertos argumentos, o contestar con texto (`responder`). Las que resuelve un atajo
salen marcadas y no llegan al modelo, así que pon casos con otras palabras: son los que lo miden. Los casos marcados
con `seguridad = true` son los que el modelo debe rechazar. `python -m soia_core evaluar` los
pasa contra el modelo real **sin ejecutar nada** y da una nota.

**Cada herramienta nueva necesita al menos un caso**: `comprobar` falla si alguna no tiene.

**GitHub lo mide en cada PR** que cambia lo que ve el modelo: el catálogo, las instrucciones o los
casos (workflow «Acierto del asistente», decisión 64). Pasa los casos antes y después del cambio con
los modelos `basico` y `medio`, y deja en el resumen qué peticiones se ganan y cuáles se pierden. El
PR no se fusiona si:

- falla un caso de seguridad que antes acertaba, o se quita del archivo;
- hay más respuestas no válidas;
- se pierden más de 2 aciertos, descontados los que se ganan.

Lo que el modelo ve exactamente igual antes y después (p. ej. el `basico` si tu herramienta pide el
`medio`) no se le vuelve a preguntar: cuando duda, contesta distinto de una pasada a otra.

Si falla, mira qué petición es: casi siempre la descripción de una herramienta se parece demasiado a
la de otra. Si cambiar el texto no basta y solo falla el modelo `basico`, ponle `nivel_minimo = "medio"`:
a los modelos menores no se les ofrece, y los casos que la esperan se dan por buenos si contestan con
texto (decisión 67). Los modelos bailan una petición o dos al cambiar una frase, y por eso perder una no lo
impide. En un Linux con `podman` y `skopeo` se mide igual con
`.github/scripts/medir-acierto.sh basico <árbol de antes> . output/acierto`.

## Lo que nunca entra en el catálogo

Lo comprueba `python -m soia_core comprobar` (y el CI, workflow «Agente y herramientas»):

- Cambiar el origen del sistema o la confianza en las firmas: `bootc switch`/`rebase`,
  `rpm-ostree rebase`, `policy.json`, `registries.d`, `/etc/pki/containers` (decisión 24).
- Ejecutar a través de un shell (`shell=True`, `os.system`) o ejecutar texto como código
  (`eval`, `exec`).
- Herramientas genéricas tipo "ejecutar comando", "ejecutar script" o "editar un archivo
  cualquiera", o cualquier cosa sin `undo()`.

## Comprobar

```bash
just core-test                          # lint, tipos, pruebas y validación del catálogo
cd core && python3 -m soia_core esquema # el JSON Schema que restringe al modelo
cd core && python3 -m soia_core evaluar # nota del modelo real (necesita el motor)
```
