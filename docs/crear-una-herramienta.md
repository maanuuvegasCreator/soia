# Crear una herramienta para el asistente

El asistente de S.O.I.A. solo puede hacer lo que está en su **catálogo de herramientas**: mirar el
espacio del disco, bajar el volumen, instalar un programa… Si le falta algo que echas en falta, puedes
añadirlo tú. Son tres archivos cortos y no necesitas S.O.I.A. instalado: basta con Python 3.11 o
posterior, en Linux, Windows o macOS.

Esta guía sigue una herramienta de verdad, **`night_light`** («pon la luz nocturna»). Todo el código
que verás es el que lleva el sistema; está en [`tools/night_light/`](../tools/night_light/).

## 1 · ¿Encaja tu idea?

Encaja si contestas que sí a las tres preguntas:

1. **¿Hace una sola cosa que se puede pedir con una frase?** «Pon la luz nocturna», sí. «Ejecuta este
   comando», no: esa herramienta no existirá nunca.
2. **¿Se puede deshacer, o solo mira?** Si cambia algo, tiene que poder dejarlo como estaba.
3. **¿Funciona sin internet?** El asistente no tiene red. Si tu idea la necesita, abre antes una
   *issue* y lo vemos.

No entra nada que cambie de dónde se actualiza el sistema ni en qué firmas confía. Si dudas, abre una
[idea](https://github.com/maanuuvegasCreator/soia/issues/new/choose) y pregunta: es gratis y te ahorra
trabajo.

## 2 · Prepara tu copia

Haz un *fork* en GitHub y, en tu equipo:

```bash
git clone https://github.com/<tu-usuario>/soia
cd soia
git switch -c luz-nocturna
python3 -m pip install -r core/requirements-dev.txt   # pruebas, estilo y tipos; en Windows, «python»
```

Comprueba que todo va antes de tocar nada (tarda medio minuto):

```bash
cd core
python3 -m pytest
```

Las demás órdenes de esta guía también se lanzan desde `core/`.

## 3 · Averigua cómo se hace a mano

Antes de programar, consigue el cambio con una orden en un equipo con KDE. Para la luz nocturna:

```bash
kwriteconfig6 --file kwinrc --group NightColor --key Active --notify true
```

Apunta también cómo se **lee** el estado (`kreadconfig6`, con los mismos argumentos): lo necesitarás
para deshacer. Y mira si tu orden tiene efectos que nadie espera. Al hacer esta herramienta vimos que
KDE pedía la ubicación por internet para saber cuándo anochece; se cambió antes de añadirla (decisión
79 de [arquitectura.md](arquitectura.md)).

## 4 · `manifest.toml`: qué es y cómo se pide

Crea la carpeta `tools/night_light/`, con el nombre en inglés y en minúsculas, y dentro este archivo:

<!-- tools/night_light/manifest.toml -->
```toml
nombre = "night_light"
titulo = "Luz nocturna"
descripcion = "Pone o quita la luz nocturna: tonos cálidos en la pantalla, con menos luz azul, para no cansar la vista."
permiso = "usuario"
reversible = true
deshacer = "La luz nocturna vuelve a quedar como estaba."
nivel_minimo = "medio"

[argumentos.cuando]
tipo = "texto"
descripcion = "«noche»: cada noche, sola (lo normal); «siempre»: también de día; «nunca»: quitarla."
obligatorio = true
opciones = ["noche", "siempre", "nunca"]
```

- **`descripcion`** es lo que lee la IA para saber cuándo usarla. Corta y con las palabras de la gente.
- **`permiso`**: `leer` si solo mira, `usuario` si cambia algo de tu cuenta, `sistema` si cambia el
  equipo para todos.
- **`deshacer`** se le enseña a la persona antes de aceptar.
- Con `usuario` y `reversible`, tu herramienta ya puede ir en una rutina («cada día a las 21:00…»).
  Tiene que poder trabajar sin nadie delante.
- **`nivel_minimo = "medio"`**: a los modelos pequeños cada herramienta de más les hace fallar en
  otras. Déjalo así; las frases del siguiente paso funcionan igual en todos los equipos.
- **`opciones`** es la mejor forma de un argumento: la IA no puede salirse de ellas.

Después, las frases que no dejan dudas. Se entienden al momento, sin pasar por la IA:

<!-- tools/night_light/manifest.toml -->
```toml
[[atajos]]
frases = [
    "(quita|quitame|quitar|desactiva|desactivar|apaga|apagar) [la|el] (luz nocturna|luz calida|filtro de luz azul|filtro azul)",
]
argumentos = { cuando = "nunca" }
```

`(a|b)` es una u otra, y `[la]` puede no estar. Las tildes, las mayúsculas y el «por favor» dan igual.

## 5 · `tool.py`: mirar, hacer y deshacer

Son tres funciones. **`plan`** mira cómo está todo y dice qué va a hacer, sin tocar nada. Lo que
devuelve en `undo_data` se guarda **antes** de actuar:

<!-- tools/night_light/tool.py -->
```python
def plan(args: Mapping[str, object]) -> Plan:
    wanted, before = str(args["cuando"]), current()
    summary = {
        "noche": f"Poner la luz nocturna cada noche, {hours()}.",
        "siempre": "Poner la luz nocturna todo el día.",
        "nunca": "Quitar la luz nocturna.",
    }[wanted]
    return Plan(
        summary=summary,
        undo_data=dict(before),
        already=ALREADY[wanted] if mode(before) == wanted else "",
    )
```

Si ya está como se pide, `already` es la respuesta y no se pregunta nada. **`apply`** lo hace, y
**`undo`** lo deja como estaba, con lo que guardó `plan`:

<!-- tools/night_light/tool.py -->
```python
def apply(args: Mapping[str, object], plan: Plan) -> Outcome:
    for key, value in WANTED[str(args["cuando"])].items():
        write(key, value)
    return Outcome(result={"luz_nocturna": args["cuando"]})


def undo(undo_data: Mapping[str, object]) -> None:
    for key in ("Mode", "Active"):
        write(key, str(undo_data[key]))
```

Las órdenes se lanzan siempre con una lista de argumentos fija, nunca con un texto que pase por un
*shell* (el CI rechaza `shell=True`, `os.system`, `eval` y `exec`):

<!-- tools/night_light/tool.py -->
```python
def _run(*order: str) -> str:
    try:
        done = subprocess.run(order, check=True, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("no puedo leer o cambiar la configuración de la pantalla") from exc
    return done.stdout.strip()
```

Un `ValueError` con una frase clara basta: es lo que leerá la persona. El resto del archivo son
funciones pequeñas para leer y escribir la configuración; míralo
[entero](../tools/night_light/tool.py).

## 6 · `test_tool.py`: la prueba que no puede faltar

La del deshacer. Con la configuración de KDE cambiada por una de mentira, para que pase en cualquier
equipo:

<!-- tools/night_light/test_tool.py -->
```python
@pytest.mark.parametrize("before", ["noche", "siempre", "nunca"])
@pytest.mark.parametrize("wanted", ["noche", "siempre", "nunca"])
def test_change_and_undo(tool: ModuleType, config: Config, before: str, wanted: str) -> None:
    tool.apply({"cuando": before}, tool.plan({"cuando": before}))
    kept = dict(config)
    plan = tool.plan({"cuando": wanted})
    assert config == kept  # el plan solo mira
    assert bool(plan.already) is (before == wanted)
    tool.apply({"cuando": wanted}, plan)
    assert tool.mode(tool.current()) == wanted
    tool.undo(plan.undo_data)
    assert config == kept
```

Prueba también que tus frases llegan a tu herramienta
([archivo completo](../tools/night_light/test_tool.py)). Pásalas con:

```bash
python3 -m pytest ../tools/night_light
```

## 7 · ¿La elige bien la IA?

Añade al menos dos peticiones a [`tools/evaluacion.toml`](../tools/evaluacion.toml), con palabras
**distintas** de tus frases, como las diría alguien que no sabe cómo se llama la función:

```toml
[[caso]]
peticion = "Por las noches la pantalla me cansa la vista, ponla más cálida"
acepta = [{ herramienta = "night_light" }]
```

No tienes que medirlo tú: al abrir la petición, GitHub hace todas las preguntas a los modelos de
verdad, antes y después de tu cambio, y dice si algo ha empeorado.

## 8 · Comprueba y envía

Lo mismo que mirará GitHub (`MYPYPATH=.` es de Linux, macOS y Git Bash; en PowerShell, antes,
`$env:MYPYPATH = "."`):

```bash
python3 -m ruff format . ../tools
python3 -m ruff check . ../tools
MYPYPATH=. python3 -m mypy --strict --platform linux --python-version 3.11 ../tools/night_light/tool.py
python3 -m pytest
python3 -m soia_core comprobar
```

Añade tu herramienta a la tabla «Qué le puedes pedir» de
[la guía del asistente](usuarios/asistente.md), haz el *commit* en español
(`tools: poner y quitar la luz nocturna`) y abre la petición hacia **`main`**. Cuenta en ella qué
hace, cómo se deshace y dónde la has probado. Si no tienes un equipo con S.O.I.A., dilo: la probamos
nosotros.

## Para saber más

- Todo lo que admite el manifiesto, los permisos y las rutinas: [`tools/README.md`](../tools/README.md).
- Ejemplos parecidos: [`volume`](../tools/volume/) (con un número), [`disk_usage`](../tools/disk_usage/)
  (solo mira) y [`power_profile`](../tools/power_profile/) (habla con un servicio del sistema).
