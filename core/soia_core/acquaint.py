"""Lo que alguien cuenta de sí al pedir otra cosa (f11-conocer, decisión 78).

«Soy profesora de primaria y necesito un programa para hacer fichas»: se contesta a lo que pide
y, después, se le ofrece recordar «Es profesora de primaria.». Lo reconocen reglas fijas, no el
modelo: así se puede probar qué se ofrece guardar y qué no. **Solo se ofrece**: guardarlo es
`remember_preference`, que pide un sí y se puede deshacer.

Se queda corto a propósito. Solo vale lo que la persona dice de sí misma, al principio de una
frase, en una petición corta y sin nada que redactar o traducir (ahí «me llamo Luis» es de una
carta). Lo delicado (salud, ideología, creencias, vida íntima, datos para identificarla o entrar
en sus cuentas) no se ofrece nunca: quien quiera que se recuerde, lo pide.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterable

from soia_core.phrases import Words, split

OFFERED = "recordar:"
MARK = re.compile(r"[.,;:!?]")
MAX_WORDS = 10  # palabras de lo que se recuerda; con más, no era un dato corto
CLAUSE = r"(?:^|(?<=[.,;:!?])|(?<=\bes que )|(?<=\baunque )|(?<=\bporque )|(?<=\bcomo )|(?<=\by ))"

# Con esto delante, lo que sigue es un texto de otro o una pregunta sobre un texto.
WRITING = re.compile(
    r"\b(traduc\w*|corri\w+|resum\w+|redact\w+|escrib\w+|reescrib\w+|dict\w+|invent\w+|carta|correo|"
    r"email|mensaje|whatsapp|poema|cuento|una historia|cancion|texto|frase|curriculum|cv|"
    r"explicame)\b"
)

# Palabras (o principios de palabra) de lo que no se ofrece guardar.
PRIVATE = re.compile(
    r"\b(enferm(?!er)\w*|diabet\w*|cancer|asma\w*|alerg\w*|depres\w*|ansiedad|autis\w*|tdah|vih|"
    r"sida|epilep\w*|celiac\w*|embaraz\w*|discapac\w*|minusval\w*|daltonic\w*|cieg[oa]|sord[oa]|"
    r"medicacion|medicament\w*|pastillas|tratamiento|terapia|psicolog\w*|psiquiatr\w*|alcohol\w*|"
    r"drog\w*|adict\w*|gay|gais|lesbiana|bisexual|homosexual|heterosexual|trans|transexual|"
    r"travesti|sexo|sexual\w*|porno\w*|cristian[oa]|catolic[oa]|musulman\w*|judi[oa]|evangelic[oa]|"
    r"protestante|budista|hindu|ate[oa]|agnostic[oa]|testigo|iglesia|mezquita|sinagoga|"
    r"comunista|socialista|fascista|nazi|facha|franquista|anarquista|independentista|"
    r"nacionalista|feminista|machista|republican[oa]|monarquic[oa]|liberal|conservador\w*|"
    r"derechas|izquierdas|partido|votar|voto|sindica\w*|afiliad[oa]|gitan[oa]|negr[oa]|"
    r"inmigrante|refugiad[oa]|sin papeles|preso|presa|carcel|condenad[oa]|contrasena\w*|clave\w*|"
    r"pin|dni|nif|nie|pasaporte|tarjeta|cuenta|iban|telefono|movil|direccion|calle|divorc\w*|"
    r"maltrat\w*|deud\w*)\b"
)

# Donde se acaba el dato: «soy autónomo | y quiero…», «soy profesora | que…».
END = re.compile(
    r"\s(?:e|o|pero|porque|pues|que|cuando|si|aunque|asi|por eso|por lo que|y|necesito|quiero|"
    r"quisiera|querria|busco|como|sabes|puedes|podrias|hay|tengo|me|te|se|nos|yo|tu)\s"
)
GOES_ON = re.compile(r"\s(?:y|e)\s[a-z]+(?:ar|er|ir)\b")  # «para estudiar y jugar»

JOB = (
    r"(?:un |una )?(?:profesor|maestr|estudiante|alumn|universitari|opositor|becari|autonom|"
    r"empresari|emprendedor|freelance|funcionari|jubilad|pensionist|programador|desarrollador|"
    r"informatic|ingenier|arquitect|disenador|ilustrador|artista|pintor|musico|music|cantante|"
    r"compositor|productor|fotograf|videograf|editor|escritor|periodista|guionista|traductor|"
    r"interprete|abogad|procurador|notari|economista|contable|administrativ|secretari|gestor|"
    r"consultor|comercial|vendedor|dependient|camarer|cociner|chef|panader|pasteler|peluquer|"
    r"electricista|fontaner|carpinter|albanil|mecanic|conductor|taxista|repartidor|agricultor|"
    r"ganader|jardiner|medic|enfermer|farmaceutic|fisioterapeuta|veterinari|dentista|bibliotecari|"
    r"investigador|cientific|biolog|quimic|fisic|matematic|historiador|geograf|entrenador|monitor|"
    r"deportista|streamer|youtuber|ama de casa|amo de casa|bombero|bombera|policia|militar|piloto|"
    r"azafat|cuidador|educador|trabajador social|trabajadora social)[a-z]*"
)
PLACE = (
    r"(?:casa|(?:un |una |el |la )(?:colegio|escuela|instituto|universidad|academia|guarderia|"
    r"biblioteca|hospital|clinica|farmacia|consulta|oficina|despacho|gestoria|asesoria|empresa|"
    r"fabrica|taller|tienda|supermercado|restaurante|bar|hotel|banco|ayuntamiento|obra|almacen|"
    r"laboratorio|estudio|periodico|radio|editorial|imprenta)\b)"
)
NEWCOMER = (
    r"(?:nuev[oa]|novat[oa]|principiante) (?:en|con) (?:esto|linux|la informatica|"
    r"los ordenadores|el ordenador)"
)
COMPUTER = (
    r"(?:(?:el|este|mi) (?:ordenador|equipo|pc|portatil)|(?:la|esta|mi) computadora) "
    r"(?:sobre todo |\w+ )?para"
)
# No es una preferencia, sino a cuál de lo que se hablaba se refiere.
POINTING = re.compile(
    r"^(?:que|no|lo|la|el|los|las)? ?(?:que|no|eso|esa|ese|esto|esta|este|otr[oa]s?|primer[oa]?|"
    r"segund[oa]|tercer[oa]?|ultim[oa]|anterior|siguiente|mism[oa]|asi|ningun[oa]?|nada)\b"
)


def _kept(value: str) -> str:
    return value


def _name(value: str) -> str:
    return " ".join(word[:1].upper() + word[1:] for word in value.split())


# (cómo empieza, con qué tiene que seguir, cómo se recuerda, qué se hace con lo que dijo)
RULES: tuple[tuple[str, str, str, Callable[[str], str]], ...] = (
    (
        r"(?:yo )?(?:me llamo|mi nombre es) ",
        r"(?!la |el |una? |mucho |poco )[a-z]",
        "Se llama",
        _name,
    ),
    (r"(?:yo )?soy ", JOB + r"\b", "Es", _kept),
    (r"(?:yo )?soy ", NEWCOMER, "Es", _kept),
    (r"(?:yo )?trabajo (?=de |como )", r"(?:de|como) ", "Trabaja", _kept),
    (r"(?:yo )?trabajo (?=en |desde )", r"(?:en|desde) " + PLACE, "Trabaja", _kept),
    (r"(?:yo )?me dedico (?=a )", r"a (?!ello|eso|esto)", "Se dedica", _kept),
    (r"(?:yo )?estoy estudiando ", r"(?!el |la |un |una |este |esta |como |si )", "Estudia", _kept),
    (r"(?:yo )?(?:uso|utilizo) (?=(?:el|la|este|esta|mi) )", COMPUTER, "Usa", _kept),
    (r"(?:yo )?prefiero ", r"", "Prefiere", _kept),
)
STARTS = tuple(
    (re.compile(CLAUSE + r"\s*" + start), re.compile(follows), told, change)
    for start, follows, told, change in RULES
)
SPEAKING = re.compile(CLAUSE + r"\s*(?:hablame|tratame) (?:siempre )?de (tu|usted)\b")
OWN = {"mi": "su", "mis": "sus", "nuestro": "su", "nuestra": "su", "nuestros": "sus"}
OWN |= {"nuestras": "sus", "conmigo": "consigo"}


def _marked(words: Words) -> str:
    """La petición simplificada con sus signos: donde se separan las frases se empieza a contar."""
    text = list(words.text)
    nexts = [*(span[0] for span in words.spans[1:]), len(words.original)]
    after = [*(start - 1 for start in words.starts[1:]), len(text) - 1]
    for span, following, place in zip(words.spans, nexts, after, strict=True):
        if found := MARK.search(words.original, span[1], following):
            text[place] = found.group(0)
    return "".join(text)


def _sentence(told: str, value: str) -> str:
    words = [OWN.get(word.casefold(), word) for word in value.split()]
    return f"{told} {' '.join(words)}."


def learnt(request: str) -> list[str]:
    """Lo que esta persona ha dicho de sí misma y se le puede ofrecer recordar: frases cortas, en
    tercera persona."""
    words = split(request)
    if words is None or re.search(r"[«»“”\"\n]", request) or WRITING.search(words.text):
        return []
    plain = _marked(words)
    if PRIVATE.search(plain):
        return []
    told_so_far = []
    if speaking := SPEAKING.search(plain):
        how = "tú" if speaking[1] == "tu" else "usted"
        told_so_far.append(f"Prefiere que le hablen de {how}.")
    for start, follows, told, change in STARTS:
        for found in start.finditer(plain):
            at = found.end()
            if not follows.match(plain, at):
                continue
            end = _end(plain, at)
            value = words.slice(at, end) if end > at else ""
            count = len(value.split())
            if not value or count > MAX_WORDS or re.search(r"\d{4,}|@", value):
                continue
            if told == "Prefiere" and POINTING.match(plain[at:end]):
                continue
            if told == "Se llama" and count > 3:
                continue
            if plain[end : end + 1] == "?":  # «¿soy profesora?»: lo pregunta, no lo cuenta
                continue
            told_so_far.append(_sentence(told, change(value)))
    return told_so_far


def _end(plain: str, at: int) -> int:
    """Donde acaba el dato que empieza en `at`: en un signo o en la palabra que abre otra cosa."""
    stop = MARK.search(plain, at)
    end = stop.start() if stop else len(plain)
    place = at
    while found := END.search(plain, place, end):
        if GOES_ON.match(plain, found.start()):
            place = found.start() + 2
            continue
        return found.start()
    return end


def key(text: str) -> str:
    """Una huella de lo ofrecido, para no volver a ofrecerlo sin guardar lo que era."""
    return OFFERED + hashlib.sha256(text.casefold().encode()).hexdigest()[:16]


def is_known(text: str, remembered: Iterable[str]) -> bool:
    """Ya se recuerda esto, u otro nombre."""
    new = text.casefold().rstrip(".")
    for old in remembered:
        line = old.casefold().rstrip(".")
        if new in line or line in new:
            return True
        if new.startswith("se llama ") and line.startswith("se llama "):
            return True
    return False
