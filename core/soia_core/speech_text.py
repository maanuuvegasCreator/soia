"""Texto para hablar (`f6-voz-salida`): la respuesta del asistente en palabras que la voz lee.

La voz (Pocket TTS, decisión 43) no sabe leer cifras, siglas ni Markdown: «3,5 GB» o «87 %» no
se entienden. Aquí se convierte todo a palabras, en español de España, antes de sintetizar:

- Markdown fuera (código, enlaces, énfasis, listas, tablas), direcciones web y emojis.
- Números: enteros, decimales con coma, millares con punto, negativos, horas, fechas, rangos y
  versiones; con concordancia («un giga», «una hora», «doscientas pestañas», «un millón de»).
- Unidades (GB, MB, GHz, °C, %, €…) y siglas habituales (CPU, RAM, USB…).

Solo transforma texto: no ejecuta nada ni abre ficheros (principio 3).
"""

from __future__ import annotations

import re
import unicodedata

_ONES = [
    "cero",
    "uno",
    "dos",
    "tres",
    "cuatro",
    "cinco",
    "seis",
    "siete",
    "ocho",
    "nueve",
    "diez",
    "once",
    "doce",
    "trece",
    "catorce",
    "quince",
    "dieciséis",
    "diecisiete",
    "dieciocho",
    "diecinueve",
    "veinte",
    "veintiuno",
    "veintidós",
    "veintitrés",
    "veinticuatro",
    "veinticinco",
    "veintiséis",
    "veintisiete",
    "veintiocho",
    "veintinueve",
]
_TENS = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta", 8: "ochenta"}
_TENS[9] = "noventa"
_HUNDREDS = {
    1: "ciento",
    2: "doscientos",
    3: "trescientos",
    4: "cuatrocientos",
    5: "quinientos",
    6: "seiscientos",
    7: "setecientos",
    8: "ochocientos",
    9: "novecientos",
}
_MONTHS = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]
_MAX_NUMBER = 10**15  # por encima, cifra a cifra (identificadores, no cantidades)


def _below_thousand(n: int) -> str:
    if n == 100:
        return "cien"
    hundreds, rest = divmod(n, 100)
    parts = [_HUNDREDS[hundreds]] if hundreds else []
    if rest >= 30:
        tens, ones = divmod(rest, 10)
        parts.append(_TENS[tens] + (f" y {_ONES[ones]}" if ones else ""))
    elif rest or not parts:
        parts.append(_ONES[rest])
    return " ".join(parts)


def _apocope(words: str) -> str:
    """«uno» delante de un nombre masculino o de «mil»: «un», «veintiún», «treinta y un»."""
    if words.endswith("veintiuno"):
        return words[: -len("veintiuno")] + "veintiún"
    if words == "uno" or words.endswith(" uno"):
        return words[:-1]
    return words


def _feminine(words: str) -> str:
    """Concordancia con un nombre femenino: «una», «veintiuna», «doscientas»."""
    words = re.sub(r"ientos\b", "ientas", words)
    if words.endswith("veintiuno"):
        return words[:-1] + "a"
    if words == "uno" or words.endswith(" uno"):
        return words[:-1] + "a"
    return words


def _below_million(n: int, feminine: bool, apocope: bool) -> str:
    thousands, rest = divmod(n, 1000)
    parts = []
    if thousands:
        head = "mil" if thousands == 1 else _apocope(_below_thousand(thousands)) + " mil"
        parts.append(re.sub(r"ientos\b", "ientas", head) if feminine else head)
    if rest or not thousands:
        tail = _below_thousand(rest)
        parts.append(_feminine(tail) if feminine else _apocope(tail) if apocope else tail)
    return " ".join(parts)


def number_words(n: int, *, feminine: bool = False, apocope: bool = False) -> str:
    """Un entero en palabras. `apocope`: va delante de un nombre masculino («un giga»)."""
    if n < 0:
        return "menos " + number_words(-n, feminine=feminine, apocope=apocope)
    if n >= _MAX_NUMBER:
        return digits_words(str(n))
    parts = []
    for size, one, many in ((10**12, "un billón", "billones"), (10**6, "un millón", "millones")):
        big, n = divmod(n, size)
        if big:
            parts.append(one if big == 1 else f"{number_words(big, apocope=True)} {many}")
    if n or not parts:
        parts.append(_below_million(n, feminine, apocope))
    return " ".join(parts)


def digits_words(digits: str) -> str:
    return " ".join(_ONES[int(d)] for d in digits if d.isdigit())


# --- Unidades: (singular, plural, femenina) -------------------------------------------------
_UNITS: dict[str, tuple[str, str, bool]] = {
    "%": ("por ciento", "por ciento", False),
    "\u00b0C": ("grado", "grados", False),
    "\u00baC": ("grado", "grados", False),
    "\u00b0": ("grado", "grados", False),
    "kb": ("kilobyte", "kilobytes", False),
    "kib": ("kilobyte", "kilobytes", False),
    "mb": ("mega", "megas", False),
    "mib": ("mega", "megas", False),
    "gb": ("giga", "gigas", False),
    "gib": ("giga", "gigas", False),
    "tb": ("tera", "teras", False),
    "tib": ("tera", "teras", False),
    "mb/s": ("mega por segundo", "megas por segundo", False),
    "gb/s": ("giga por segundo", "gigas por segundo", False),
    "mbps": ("megabit por segundo", "megabits por segundo", False),
    "gbps": ("gigabit por segundo", "gigabits por segundo", False),
    "hz": ("hercio", "hercios", False),
    "khz": ("kilohercio", "kilohercios", False),
    "mhz": ("megahercio", "megahercios", False),
    "ghz": ("gigahercio", "gigahercios", False),
    "w": ("vatio", "vatios", False),
    "mah": ("miliamperio hora", "miliamperios hora", False),
    "ms": ("milisegundo", "milisegundos", False),
    "s": ("segundo", "segundos", False),
    "seg": ("segundo", "segundos", False),
    "min": ("minuto", "minutos", False),
    "h": ("hora", "horas", True),
    "fps": ("fotograma por segundo", "fotogramas por segundo", False),
    "rpm": ("revolución por minuto", "revoluciones por minuto", True),
    "px": ("píxel", "píxeles", False),
    "km": ("kilómetro", "kilómetros", False),
    "cm": ("centímetro", "centímetros", False),
    "mm": ("milímetro", "milímetros", False),
    "kg": ("kilo", "kilos", False),
    "€": ("euro", "euros", False),
    "$": ("dólar", "dólares", False),
    "eur": ("euro", "euros", False),
}
_UNIT_RE = "|".join(
    re.escape(u) for u in sorted(_UNITS, key=len, reverse=True) if not u[0].isalpha()
)
_UNIT_PATTERN = re.compile(
    rf"\s?(?:(?P<sym>{_UNIT_RE})|(?P<word>[A-Za-z]+(?:/s)?)(?![\w/]))", re.UNICODE
)

# Palabras tras las que «1» no es «un» (no son nombres): «paso 1 de 3».
_FUNCTION_WORDS = frozenset(
    [
        "de",
        "del",
        "y",
        "e",
        "o",
        "u",
        "a",
        "al",
        "en",
        "con",
        "por",
        "para",
        "que",
        "se",
        "es",
        "son",
        "la",
        "el",
        "los",
        "las",
        "lo",
        "le",
        "les",
        "su",
        "sus",
        "un",
        "una",
        "mi",
        "tu",
        "como",
        "pero",
        "si",
        "no",
        "ni",
        "más",
        "menos",
        "entre",
        "sobre",
        "hasta",
        "desde",
    ]
)
# Nombres masculinos acabados en -a (el resto de -a se toma como femenino).
_MASCULINE_A = frozenset(
    [
        "día",
        "días",
        "problema",
        "problemas",
        "sistema",
        "sistemas",
        "programa",
        "programas",
        "tema",
        "temas",
        "mapa",
        "mapas",
        "idioma",
        "idiomas",
        "esquema",
        "esquemas",
        "clima",
        "planeta",
        "planetas",
        "gigas",
        "megas",
        "teras",
    ]
)
_FEMININE_ENDINGS = ("a", "as", "ción", "ciones", "sión", "siones", "dad", "dades", "tud", "tudes")

_NUMBER = re.compile(r"(?<![\w.,])(?P<neg>[-\u2212](?=\d))?(?P<num>\d(?:[\d.,:/]*\d)?)")


def _is_feminine(word: str) -> bool:
    word = word.lower()
    return word not in _MASCULINE_A and word.endswith(_FEMININE_ENDINGS)


def _decimal_words(integer: str, decimals: str, negative: bool) -> str:
    whole = number_words(int(integer))
    stripped = decimals.lstrip("0")
    zeros = " ".join(["cero"] * (len(decimals) - len(stripped)))
    if not stripped:
        tail = zeros
    elif len(stripped) <= 3:
        tail = f"{zeros} {number_words(int(stripped))}".strip()
    else:
        tail = f"{zeros} {digits_words(stripped)}".strip()
    return ("menos " if negative else "") + f"{whole} coma {tail}"


def _number(match: re.Match[str], after: str) -> tuple[str, int]:
    """Una cifra en palabras y cuántos caracteres de detrás se ha comido (su unidad)."""
    raw, negative = match.group("num"), match.group("neg") is not None

    if m := re.fullmatch(r"(\d{1,2}):(\d{2})", raw):  # hora
        h, mi = int(m[1]), int(m[2])
        if h < 24 and mi < 60:
            hour = _feminine(number_words(h))
            return (f"{hour} en punto" if mi == 0 else f"{hour} y {number_words(mi)}"), 0
    if m := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})", raw):  # fecha d/m/a
        d, mo, y = int(m[1]), int(m[2]), int(m[3])
        if 1 <= d <= 31 and 1 <= mo <= 12:
            year = y + 2000 if y < 100 else y
            day = "uno" if d == 1 else number_words(d)
            return f"{day} de {_MONTHS[mo - 1]} de {number_words(year)}", 0

    value: float
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", raw):  # 1.200 o 1.200,5
        integer, _, decimals = raw.replace(".", "").partition(",")
        value = float(f"{integer}.{decimals or 0}")
        words = (
            _decimal_words(integer, decimals, negative)
            if decimals
            else number_words(-int(integer) if negative else int(integer))
        )
        exact_int = not decimals
    elif m := re.fullmatch(r"(\d+)[,.](\d+)", raw):  # 3,5 (o 3.5 a la inglesa)
        value = float(f"{m[1]}.{m[2]}")
        words, exact_int = _decimal_words(m[1], m[2], negative), False
    elif raw.isdigit():
        if len(raw) >= 10 and raw[0] == "0":
            return digits_words(raw), 0
        value = float(raw)
        words, exact_int = number_words(-int(raw) if negative else int(raw)), True
    elif re.fullmatch(r"\d+(?:\.\d+)+", raw):  # versión 1.2.0
        return " punto ".join(number_words(int(p)) for p in raw.split(".")), 0
    else:  # otra mezcla de cifras y signos: cada número por separado
        return " ".join(number_words(int(p)) for p in re.findall(r"\d+", raw)), 0

    unit = _UNIT_PATTERN.match(after)
    key = None
    if unit:
        key = unit["sym"] or unit["word"].lower()
        if key not in _UNITS:
            key = None
    if key is not None and unit is not None:
        singular, plural, fem = _UNITS[key]
        one = exact_int and abs(value) == 1
        if key == "%":
            return f"{words} por ciento", unit.end()
        if exact_int:
            words = _feminine(words) if fem else _apocope(words)
        return f"{words} {singular if one else plural}", unit.end()

    next_word = re.match(r"\s+([^\W\d_]+)", after)
    if exact_int and next_word and next_word[1].lower() not in _FUNCTION_WORDS:
        words = _feminine(words) if _is_feminine(next_word[1]) else _apocope(words)
        if re.search(r"(millón|millones|billón|billones)$", words):
            words += " de"
    return words, 0


def _numbers(text: str) -> str:
    out: list[str] = []
    pos = 0
    for match in _NUMBER.finditer(text):
        if match.start() < pos:
            continue
        out.append(text[pos : match.start()])
        words, consumed = _number(match, text[match.end() :])
        out.append(words)
        pos = match.end() + consumed
    out.append(text[pos:])
    return "".join(out)


# --- Siglas ------------------------------------------------------------------------------
_ACRONYMS = {
    "CPU": "ce pe u",
    "GPU": "ge pe u",
    "NPU": "ene pe u",
    "RAM": "ram",
    "ROM": "rom",
    "SSD": "ese ese de",
    "HDD": "hache de de",
    "NVMe": "ene uve eme e",
    "USB": "u ese be",
    "PDF": "pe de efe",
    "IA": "i a",
    "AI": "a i",
    "KDE": "ka de e",
    "PC": "pe ce",
    "TV": "te uve",
    "HDMI": "hache de eme i",
    "URL": "u erre ele",
    "DNS": "de ene ese",
    "VPN": "uve pe ene",
    "WiFi": "uifi",
    "Wi-Fi": "uifi",
    "OK": "vale",
    "SOIA": "soia",
    "S.O.I.A.": "soia",
    "BIOS": "bios",
    "UEFI": "u efi",
    "NVIDIA": "envidia",
    "AMD": "a eme de",
    "PNG": "pe ene ge",
    "JPG": "jota pe ge",
    "JPEG": "jota pe ge",
    "ZIP": "zip",
    "ID": "i de",
    "API": "a pe i",
    "VLC": "uve ele ce",
    "GB": "gigas",
    "MB": "megas",
    "KB": "kilobytes",
    "TB": "teras",
    "GHz": "gigahercios",
    "MHz": "megahercios",
    "SO": "sistema operativo",
}
_LETTERS = {
    "A": "a", "B": "be", "C": "ce", "D": "de", "E": "e", "F": "efe", "G": "ge", "H": "hache",
    "I": "i", "J": "jota", "K": "ka", "L": "ele", "M": "eme", "N": "ene", "Ñ": "eñe", "O": "o",
    "P": "pe", "Q": "cu", "R": "erre", "S": "ese", "T": "te", "U": "u", "V": "uve",
    "W": "uve doble", "X": "equis", "Y": "i griega", "Z": "zeta",
}  # fmt: skip
# Palabras cortas que se escriben en mayúsculas para resaltar: no son siglas.
_CAPS_WORDS = frozenset(
    [
        "NO",
        "SI",
        "YA",
        "YO",
        "TU",
        "MI",
        "LA",
        "EL",
        "LO",
        "LE",
        "DE",
        "EN",
        "UN",
        "ES",
        "AL",
        "SE",
        "OJO",
        "LOS",
        "LAS",
        "DEL",
        "CON",
        "POR",
        "QUE",
        "UNA",
        "MUY",
        "HAY",
        "SUS",
        "FIN",
        "SIN",
        "DOS",
        "OIR",
        "VER",
    ]
)
_ACRONYM_RE = re.compile(
    r"(?<![\w.-])("
    + "|".join(re.escape(a) for a in sorted(_ACRONYMS, key=len, reverse=True))
    + r")(?![\w-])"
)


def _acronyms(text: str) -> str:
    text = _ACRONYM_RE.sub(lambda m: _ACRONYMS[m[1]], text)

    def spell(m: re.Match[str]) -> str:
        word = m[0]
        if word in _CAPS_WORDS:
            return word
        has_vowel = any(c in "AEIOU" for c in word)
        return " ".join(_LETTERS[c] for c in word) if len(word) <= 3 or not has_vowel else word

    # Otras siglas en mayúsculas: las cortas o sin vocales, letra a letra («XYZ»), salvo
    # palabras corrientes escritas en mayúsculas para resaltar («NO apagues»).
    return re.sub(r"(?<![\w])[A-ZÑ]{2,5}(?![\w])", spell, text)


# --- Markdown, enlaces y símbolos ---------------------------------------------------------
_ABBREVIATIONS = (
    (r"\betc\.(?=\s*$|(?-i:\s+[A-ZÁÉÍÓÚÑ¿¡]))", "etcétera."),  # fin de frase: el punto se queda
    (r"\betc\.", "etcétera"),
    (r"\bp\.\s?ej\.", "por ejemplo"),
    (r"\baprox\.", "aproximadamente"),
    (r"\bvs\.?(?=\s)", "contra"),
    (r"\bok\b", "vale"),
    (r"\bn\.?\s?[\u00bao]\s?(?=\d)", "número "),
)


def _markdown(text: str) -> str:
    text = re.sub(r"```.*?(```|$)", " ", text, flags=re.DOTALL)  # bloques de código: no se leen
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)  # imágenes
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # enlaces: solo el texto
    text = re.sub(r"(?:https?://|www\.)\S+", "un enlace", text)
    lines = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if re.fullmatch(r"[-*_=|: ]{3,}", line):  # reglas y separadores de tablas
            continue
        line = re.sub(r"^#{1,6}\s*", "", line)  # títulos
        line = re.sub(r"^>\s*", "", line)  # citas
        line = re.sub(r"^(?:[-*+\u2022]|\d+[.)])\s+", "", line)  # viñetas
        line = line.strip("|").replace("|", ",") if "|" in line else line  # tablas
        line = re.sub(r"(\*\*|__|\*|_|~~)(?=\S)(.+?)(?<=\S)\1", r"\2", line)  # énfasis
        line = line.strip()
        if line:
            lines.append(line if line[-1] in ".,;:!?\u2026" else line + ".")
    return " ".join(lines)


def _paths(text: str) -> str:
    """Rutas de archivos: solo el último nombre («/home/ana/Fotos» → «Fotos»)."""
    return re.sub(
        r"(?<![\w])~?(?:/[\w.\-]+)+/?", lambda m: m[0].rstrip("/").rsplit("/", 1)[-1], text
    )


_EXTENSIONS = frozenset(
    [
        "pdf",
        "txt",
        "odt",
        "ods",
        "odp",
        "doc",
        "docx",
        "xls",
        "xlsx",
        "ppt",
        "pptx",
        "csv",
        "png",
        "jpg",
        "jpeg",
        "gif",
        "svg",
        "webp",
        "mp3",
        "mp4",
        "mkv",
        "avi",
        "wav",
        "ogg",
        "flac",
        "zip",
        "tar",
        "gz",
        "iso",
        "deb",
        "rpm",
        "sh",
        "py",
        "html",
        "json",
        "xml",
        "md",
    ]
)


def _files(text: str) -> str:
    """«informe.pdf» → «informe punto pe de efe» (la extensión, letra a letra)."""

    def spoken(m: re.Match[str]) -> str:
        ext = m[2].lower()
        if ext not in _EXTENSIONS:
            return m[0]
        letters = " ".join(_ONES[int(c)] if c.isdigit() else _LETTERS[c.upper()] for c in ext)
        return f"{m[1]} punto {letters}"

    return re.sub(r"\b([\w-]+)\.([A-Za-z0-9]{2,4})\b", spoken, text)


def _symbols(text: str) -> str:
    text = text.replace("&", " y ").replace("+", " más ").replace("=", " igual a ")
    text = re.sub(r"(?<=\w)/(?=\w)", " ", text)  # «y/o»
    text = re.sub(r"\s[-\u2013\u2014]\s", ", ", text)  # incisos con guion
    out = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat in ("So", "Sk", "Cs", "Co") or ch in "*#_~|<>{}[]\\^`\u200d\ufe0f":
            out.append(" ")
        else:
            out.append(ch)
    text = "".join(out)
    text = re.sub(r"\s+([.,;:!?\u2026])", r"\1", text)
    text = re.sub(r"([.,;:!?\u2026])\1+", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def to_speech(text: str) -> str:
    """La respuesta del asistente convertida en texto que la voz lee bien."""
    text = unicodedata.normalize("NFC", text)
    text = _markdown(text)
    for pattern, replacement in _ABBREVIATIONS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    text = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", r"\3/\2/\1", text)  # fecha ISO
    text = re.sub(r"([€$])\s?(\d[\d.,]*\d|\d)", r"\2 \1", text)  # «€5» → «5 €»
    text = re.sub(r"(?i)(\bentre\s+\d[\d.,]*)\s?[-\u2013]\s?(?=\d)", r"\1 y ", text)  # entre 2 y 3
    text = re.sub(r"(?<=\d)\s?[-\u2013]\s?(?=\d)", " a ", text)  # rangos «2-3»
    text = _files(text)
    text = _paths(text)
    text = _numbers(text)
    text = _acronyms(text)
    return _symbols(text)


def split_sentences(text: str, max_chars: int = 220) -> list[str]:
    """Trozos que la voz sintetiza de uno en uno (frases; las largas, por comas o espacios)."""
    pieces: list[str] = []
    for sentence in re.split(r"(?<=[.!?\u2026])\s+", text.strip()):
        while len(sentence) > max_chars:
            cut = max(sentence.rfind(", ", 0, max_chars), sentence.rfind("; ", 0, max_chars))
            if cut <= 0:
                cut = sentence.rfind(" ", 0, max_chars)
            if cut <= 0:
                cut = max_chars
            pieces.append(sentence[: cut + 1].strip())
            sentence = sentence[cut + 1 :].strip()
        if sentence:
            pieces.append(sentence)
    return pieces
