"""Spanish (es-ES) text normalisation rules for speech synthesis."""

from __future__ import annotations

import re

from voxforge.text_norm.dictionary import PronunciationDictionary

MONTHS = (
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
)

UNITS = {
    0: "cero",
    1: "uno",
    2: "dos",
    3: "tres",
    4: "cuatro",
    5: "cinco",
    6: "seis",
    7: "siete",
    8: "ocho",
    9: "nueve",
    10: "diez",
    11: "once",
    12: "doce",
    13: "trece",
    14: "catorce",
    15: "quince",
    16: "dieciséis",
    17: "diecisiete",
    18: "dieciocho",
    19: "diecinueve",
    20: "veinte",
    21: "veintiuno",
    22: "veintidós",
    23: "veintitrés",
    24: "veinticuatro",
    25: "veinticinco",
    26: "veintiséis",
    27: "veintisiete",
    28: "veintiocho",
    29: "veintinueve",
}

TENS = {
    30: "treinta",
    40: "cuarenta",
    50: "cincuenta",
    60: "sesenta",
    70: "setenta",
    80: "ochenta",
    90: "noventa",
}

HUNDREDS_M = {
    2: "doscientos",
    3: "trescientos",
    4: "cuatrocientos",
    5: "quinientos",
    6: "seiscientos",
    7: "setecientos",
    8: "ochocientos",
    9: "novecientos",
}
HUNDREDS_F = {
    2: "doscientas",
    3: "trescientas",
    4: "cuatrocientas",
    5: "quinientas",
    6: "seiscientas",
    7: "setecientas",
    8: "ochocientas",
    9: "novecientas",
}

ORDINALS_M = {
    1: "primero",
    2: "segundo",
    3: "tercero",
    4: "cuarto",
    5: "quinto",
    6: "sexto",
    7: "séptimo",
    8: "octavo",
    9: "noveno",
    10: "décimo",
    11: "undécimo",
    12: "duodécimo",
    13: "decimotercero",
    14: "decimocuarto",
    15: "decimoquinto",
    16: "decimosexto",
    17: "decimoséptimo",
    18: "decimoctavo",
    19: "decimonoveno",
    20: "vigésimo",
}

LETTER_NAMES = {
    "a": "a",
    "b": "be",
    "c": "ce",
    "d": "de",
    "e": "e",
    "f": "efe",
    "g": "ge",
    "h": "hache",
    "i": "i",
    "j": "jota",
    "k": "ka",
    "l": "ele",
    "m": "eme",
    "n": "ene",
    "o": "o",
    "p": "pe",
    "q": "cu",
    "r": "erre",
    "s": "ese",
    "t": "te",
    "u": "u",
    "v": "uve",
    "w": "uve doble",
    "x": "equis",
    "y": "i griega",
    "z": "zeta",
}

FEMININE_WORDS = {
    "página",
    "páginas",
    "persona",
    "personas",
    "hora",
    "horas",
    "casa",
    "casas",
    "silla",
    "sillas",
    "mesa",
    "mesas",
    "palabra",
    "palabras",
    "letra",
    "letras",
    "frase",
    "frases",
    "línea",
    "líneas",
    "cosa",
    "cosas",
    "vez",
    "veces",
    "ciudad",
    "ciudades",
    "unidad",
    "unidades",
    "imagen",
    "imágenes",
    "prueba",
    "pruebas",
    "llamada",
    "llamadas",
    "tarea",
    "tareas",
    "columna",
    "columnas",
    "fila",
    "filas",
    "nota",
    "notas",
    "consulta",
    "consultas",
    "petición",
    "peticiones",
    "respuesta",
    "respuestas",
    "muestra",
    "muestras",
    "voz",
    "voces",
    "mujer",
    "mujeres",
    "ventana",
    "ventanas",
    "aplicación",
    "aplicaciones",
    "versión",
    "versiones",
    "sesión",
    "sesiones",
    "memoria",
    "memorias",
    "tarjeta",
    "tarjetas",
    "fuente",
    "fuentes",
    "parte",
    "partes",
    "semana",
    "semanas",
    "década",
    "décadas",
}

MASCULINE_WORDS = {
    "euro",
    "euros",
    "céntimo",
    "céntimos",
    "dólar",
    "dólares",
    "peso",
    "pesos",
    "segundo",
    "segundos",
    "minuto",
    "minutos",
    "día",
    "días",
    "año",
    "años",
    "mes",
    "meses",
    "libro",
    "libros",
    "archivo",
    "archivos",
    "fichero",
    "ficheros",
    "byte",
    "bytes",
    "bit",
    "bits",
    "gibibyte",
    "gibibytes",
    "gigabyte",
    "gigabytes",
    "megabyte",
    "megabytes",
    "kilobyte",
    "kilobytes",
    "hercio",
    "hercios",
    "kilohercio",
    "kilohercios",
    "megahercio",
    "megahercios",
    "gigahercio",
    "gigahercios",
    "decibelio",
    "decibelios",
    "grado",
    "grados",
    "kilómetro",
    "kilómetros",
    "metro",
    "metros",
    "gramo",
    "gramos",
    "punto",
    "puntos",
    "caso",
    "casos",
    "modelo",
    "modelos",
    "número",
    "números",
    "ciclo",
    "ciclos",
    "token",
    "tokens",
    "chunk",
    "chunks",
    "estado",
    "estados",
    "hilo",
    "hilos",
    "proceso",
    "procesos",
    "servidor",
    "servidores",
    "puerto",
    "puertos",
    "usuario",
    "usuarios",
    "ejemplo",
    "ejemplos",
    "problema",
    "problemas",
    "sistema",
    "sistemas",
    "idioma",
    "idiomas",
    "tema",
    "temas",
    "mapa",
    "mapas",
    "planeta",
    "planetas",
    "programa",
    "programas",
    "test",
    "tests",
    "worker",
    "workers",
    "milisegundo",
    "milisegundos",
}

STOPWORDS = {
    "de",
    "del",
    "a",
    "al",
    "en",
    "con",
    "por",
    "para",
    "y",
    "e",
    "o",
    "u",
    "que",
    "el",
    "la",
    "los",
    "las",
    "un",
    "una",
    "unos",
    "unas",
    "es",
    "son",
    "se",
    "su",
    "sus",
    "como",
    "más",
    "menos",
    "muy",
}

# (symbol, singular, plural, gender)
UNIT_TABLE: list[tuple[str, str, str, str]] = [
    ("km/h", "kilómetro por hora", "kilómetros por hora", "m"),
    ("GiB", "gibibyte", "gibibytes", "m"),
    ("MiB", "mebibyte", "mebibytes", "m"),
    ("KiB", "kibibyte", "kibibytes", "m"),
    ("MB/s", "megabyte por segundo", "megabytes por segundo", "m"),
    ("kB/s", "kilobyte por segundo", "kilobytes por segundo", "m"),
    ("GHz", "gigahercio", "gigahercios", "m"),
    ("MHz", "megahercio", "megahercios", "m"),
    ("kHz", "kilohercio", "kilohercios", "m"),
    ("GB", "gigabyte", "gigabytes", "m"),
    ("MB", "megabyte", "megabytes", "m"),
    ("KB", "kilobyte", "kilobytes", "m"),
    ("TB", "terabyte", "terabytes", "m"),
    ("ms", "milisegundo", "milisegundos", "m"),
    ("Hz", "hercio", "hercios", "m"),
    ("dB", "decibelio", "decibelios", "m"),
    ("°C", "grado Celsius", "grados Celsius", "m"),
    ("ºC", "grado Celsius", "grados Celsius", "m"),
    ("km", "kilómetro", "kilómetros", "m"),
    ("cm", "centímetro", "centímetros", "m"),
    ("mm", "milímetro", "milímetros", "m"),
    ("kg", "kilogramo", "kilogramos", "m"),
    ("mg", "miligramo", "miligramos", "m"),
    ("min", "minuto", "minutos", "m"),
    ("s", "segundo", "segundos", "m"),
    ("B", "byte", "bytes", "m"),
    ("g", "gramo", "gramos", "m"),
    ("m", "metro", "metros", "m"),
    ("h", "hora", "horas", "f"),
    ("W", "vatio", "vatios", "m"),
    ("V", "voltio", "voltios", "m"),
]
_UNIT_LOOKUP = {
    symbol: (singular, plural, gender) for symbol, singular, plural, gender in UNIT_TABLE
}
_UNIT_PATTERN = "|".join(
    re.escape(symbol)
    for symbol, _singular, _plural, _gender in sorted(UNIT_TABLE, key=lambda item: -len(item[0]))
)

NUMBER_TOKEN_RE = re.compile(
    r"(?<![\w.,])([+-]?)(?:(\d{1,3}(?:\.\d{3})+)|(\d+))(?:,(\d+))?(?![\w])"
)

# Absolute POSIX paths with at least one segment, e.g. /datos/Voxforge.
# Anchored at start or after whitespace so it never matches dates (18/12/2026),
# units (km/h, MB/s) or URLs (https://host/path).
POSIX_PATH_RE = re.compile(
    r"(?:(?<=\s)|^)/(?:[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)"
    r"(?:/[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)*"
)

# HTTP(S) URLs are preserved verbatim: scheme, host, port, punctuation and path
# must not be split by host:port, dotted-version, dictionary or spacing rules.
URL_RE = re.compile(r"https?://[^\s]+", re.IGNORECASE)


def _apply_hundreds(n: int, gender: str) -> str:
    hundreds = n // 100
    if hundreds == 1:
        if n == 100:
            return "cien"
        return "ciento"
    table = HUNDREDS_F if gender == "f" else HUNDREDS_M
    return table[hundreds]


def _apply_uno_agreement(words: str, gender: str | None, apocopate: bool) -> str:
    if gender == "f":
        if words.endswith("veintiuno"):
            return words[: -len("veintiuno")] + "veintiuna"
        if words.endswith("uno"):
            return words[:-1] + "a"
        return words
    if apocopate:
        if words.endswith("veintiuno"):
            return words[: -len("veintiuno")] + "veintiún"
        if words.endswith("uno"):
            return words[:-1]
    return words


def number_to_words(
    number: int,
    *,
    gender: str | None = None,
    apocopate: bool = False,
) -> str:
    """Convert a non-negative integer to Spanish cardinal words.

    Ranges ``0..999_999_999`` use full Spanish cardinals. Larger integers (for
    example long identifiers or codes) are read digit by digit rather than
    raising, keeping API input total.
    """

    if number < 0:
        return "menos " + number_to_words(-number, gender=gender, apocopate=apocopate)
    if number >= 1_000_000_000:
        return " ".join(UNITS[int(digit)] for digit in str(number))
    if number == 0:
        return "cero"
    if number >= 1_000_000:
        millions, remainder = divmod(number, 1_000_000)
        if millions == 1:
            prefix = "un millón"
        else:
            prefix = number_to_words(millions, gender="m", apocopate=True) + " millones"
        if remainder:
            tail_gender = gender if remainder < 1000 else "m"
            tail = number_to_words(
                remainder,
                gender=tail_gender,
                apocopate=apocopate if remainder < 1000 else False,
            )
            return f"{prefix} {tail}"
        return prefix
    if number >= 1000:
        thousands, remainder = divmod(number, 1000)
        if thousands == 1:
            prefix = "mil"
        else:
            prefix = number_to_words(thousands, gender="m", apocopate=True) + " mil"
        if remainder:
            tail = number_to_words(remainder, gender=gender, apocopate=apocopate)
            return f"{prefix} {tail}"
        return prefix
    if number == 100:
        return "cien"
    if number > 100:
        hundreds_words = _apply_hundreds(number, gender or "m")
        remainder = number % 100
        if remainder == 0:
            return hundreds_words
        tail = number_to_words(remainder, gender=gender, apocopate=apocopate)
        return f"{hundreds_words} {tail}"
    if number in UNITS:
        return _apply_uno_agreement(UNITS[number], gender, apocopate)
    if number in TENS:
        return TENS[number]
    tens = (number // 10) * 10
    unit = number % 10
    unit_words = number_to_words(unit, gender=gender, apocopate=apocopate)
    return f"{TENS[tens]} y {unit_words}"


def _next_word_gender(rest: str) -> str | None:
    match = re.match(r"\s*([A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)", rest)
    if not match:
        return None
    word = match.group(1).lower()
    if word in STOPWORDS:
        return None
    if word in FEMININE_WORDS:
        return "f"
    if word in MASCULINE_WORDS:
        return "m"
    if word.endswith(("ción", "sión", "dad", "tad", "tud", "umbre", "triz", "itis")):
        return "f"
    if word.endswith(("a", "as")):
        return "f"
    return "m"


def _apply_uno_to_number_words(words: str, *, gender: str | None, apocopate: bool) -> str:
    return _apply_uno_agreement(words, gender, apocopate)


def _fraction_words(fraction: str) -> str:
    if not fraction:
        return ""
    if fraction.startswith("0"):
        return " ".join(UNITS[int(digit)] for digit in fraction)
    return number_to_words(int(fraction))


def _decimal_to_words(
    integer_text: str,
    fraction_text: str | None,
    *,
    gender: str | None,
    apocopate: bool,
) -> str:
    integer = int(integer_text.replace(".", ""))
    integer_words = number_to_words(integer, gender=gender, apocopate=apocopate)
    if fraction_text is None:
        return integer_words
    return f"{integer_words} coma {_fraction_words(fraction_text)}"


def _roman_to_int(roman: str) -> int | None:
    values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    total = 0
    previous = 0
    for char in reversed(roman.upper()):
        if char not in values:
            return None
        value = values[char]
        if value < previous:
            total -= value
        else:
            total += value
            previous = value
    if total <= 0 or total > 3999:
        return None
    return total


def _time_to_words(hour: int, minute: int) -> str:
    display_hour = hour % 12
    if display_hour == 0:
        display_hour = 12
    hour_words = "una" if display_hour == 1 else number_to_words(display_hour)
    prefix = "la" if display_hour == 1 else "las"
    if minute == 0:
        suffix = "en punto"
    elif minute == 15:
        suffix = "y cuarto"
    elif minute == 30:
        suffix = "y media"
    else:
        suffix = f"y {number_to_words(minute)}"
    return f"{prefix} {hour_words} {suffix}"


def _currency_words(
    integer_text: str,
    fraction_text: str | None,
    *,
    singular: str,
    plural: str,
    cent_singular: str,
    cent_plural: str,
) -> str:
    integer = int(integer_text.replace(".", ""))
    main_singular = integer == 1
    main_word = singular if main_singular else plural
    main_words = number_to_words(integer, gender="m", apocopate=True)
    parts = f"{main_words} {main_word}"
    if fraction_text is not None:
        padded = (fraction_text + "00")[:2] if len(fraction_text) <= 2 else fraction_text
        cents = int(padded)
        if cents > 0:
            cent_word = cent_singular if cents == 1 else cent_plural
            parts += f" con {number_to_words(cents, gender='m')} {cent_word}"
    return parts


def _unit_number_words(
    number_text: str,
    fraction_text: str | None,
    *,
    singular: str,
    plural: str,
    gender: str,
) -> str:
    negative = number_text.startswith("-")
    positive_text = number_text.lstrip("+-")
    is_one = not positive_text.startswith("0") and int(positive_text.replace(".", "")) == 1
    if fraction_text is not None and int(fraction_text or "0") != 0:
        is_one = False
    noun = singular if is_one and not negative else plural
    base = _decimal_to_words(
        positive_text,
        fraction_text,
        gender="f" if gender == "f" else "m",
        apocopate=True,
    )
    if negative:
        base = f"menos {base}"
    return f"{base} {noun}"


def apply_rules(
    text: str,
    *,
    dictionary: PronunciationDictionary,
) -> tuple[str, list[str], list[str]]:
    """Run all Spanish normalisation rules and return ``(text, rules, warnings)``."""

    work = text
    rules: list[str] = []
    warnings: list[str] = []

    def record(name: str, before: str) -> None:
        nonlocal work
        if work != before and name not in rules:
            rules.append(name)

    # 1. Whitespace normalisation (keeping punctuation intact).
    before = work
    work = re.sub(r"[\u00a0\u202f\u2009]", " ", work)
    work = re.sub(r"[ \t\r\n]+", " ", work).strip()
    record("whitespace", before)

    # 1b. Protect HTTP(S) URLs with temporary markers so later rules cannot
    # fragment schemes (HTTPS), host:port pairs, dots in hosts/paths or paths.
    before = work
    protected_urls: list[str] = []

    def _protect_url(match: re.Match[str]) -> str:
        index = len(protected_urls)
        protected_urls.append(match.group(0))
        return f"\x00{chr(0xE000 + index)}\x00"

    work = URL_RE.sub(_protect_url, work)
    record("urls", before)

    # 2. Abbreviations and Spanish multi-word abbreviations.
    before = work
    abbreviation_pairs = [
        (r"\bEE\.\s*UU\.", "Estados Unidos"),
        (r"\bp\.\s*ej\.", "por ejemplo"),
        (r"\bSra\.", "señora"),
        (r"\bSres\.", "señores"),
        (r"\bSr\.", "señor"),
        (r"\bDra\.", "doctora"),
        (r"\bDr\.", "doctor"),
        (r"\bn\.\s*[ºo]\b", "número"),
        (r"\betc\.", "etcétera."),
    ]
    for pattern, replacement in abbreviation_pairs:
        work = re.sub(pattern, replacement, work, flags=re.IGNORECASE)
    record("abbreviations", before)

    # 3. Configurable pronunciation dictionary (terms, acronyms, IT terms),
    # preceded by POSIX paths so dictionary terms inside path segments are safely
    # expanded per segment without breaking the slash structure.
    before = work

    def _replace_posix_path(match: re.Match[str]) -> str:
        segments = [segment for segment in match.group(0).split("/") if segment]
        rendered: list[str] = []
        for segment in segments:
            if segment.isalnum():
                spoken_segment, _hits = dictionary.apply(segment)
                rendered.append(spoken_segment)
            else:
                rendered.append(segment)
        return " ".join(part for segment in rendered for part in ("barra", segment))

    work = POSIX_PATH_RE.sub(_replace_posix_path, work)
    record("paths", before)

    before = work
    work, dictionary_hits = dictionary.apply(work)
    if dictionary_hits:
        record("dictionary", before)

    # 4. Roman numerals in the context of centuries.
    before = work

    def _replace_century(match: re.Match[str]) -> str:
        roman = match.group(2)
        value = _roman_to_int(roman)
        if value is None:
            return match.group(0)
        prefix = match.group(1)
        return f"{prefix} {number_to_words(value)}"

    work = re.sub(
        r"\b(siglos?)\s+([IVXLCDM]+)\b",
        _replace_century,
        work,
        flags=re.IGNORECASE,
    )

    def _roman_context(match: re.Match[str]) -> str:
        value = _roman_to_int(match.group(2))
        if value is None:
            return match.group(0)
        return f"{match.group(1)} {number_to_words(value)}"

    work = re.sub(
        r"(?i)\b(capítulos?|capitulos?|tomos?|volúmenes?|volumenes?|actos?|escenas?|libros?|partes?)"
        r"\s+([IVXLCDM]+)\b",
        _roman_context,
        work,
    )

    monarch_re = (
        r"\b(Carlos|Alfonso|Fernando|Isabel|Felipe|Juan|Luis|Enrique|Pedro|Sancho|Jaime|"
        r"Ramón|Pío|León|Gregorio|Inocencio|Bonifacio|Clemente|Urbano|Alejandro|Nicolás|"
        r"Francisco|José|María|Eduardo|Jorge|Alberto|Federico|Guillermo|Roberto|Ricardo|"
        r"Arturo|Manuel|Miguel|Ana|Juana|Catalina|Leonor|Sofía|Margarita|Beatriz|Mariana|"
        r"Victoria|Eugenia|Cristina)\s+([IVXLCDM]+)\b"
    )
    feminine_monarchs = {
        "Isabel",
        "María",
        "Ana",
        "Juana",
        "Catalina",
        "Leonor",
        "Sofía",
        "Margarita",
        "Beatriz",
        "Mariana",
        "Victoria",
        "Eugenia",
        "Cristina",
    }

    def _roman_monarch(match: re.Match[str]) -> str:
        value = _roman_to_int(match.group(2))
        if value is None:
            return match.group(0)
        name = match.group(1)
        if value in ORDINALS_M:
            words = ORDINALS_M[value]
            if name in feminine_monarchs:
                if value == 1:
                    words = "primera"
                elif words.endswith("o"):
                    words = words[:-1] + "a"
        else:
            words = number_to_words(value)
        return f"{name} {words}"

    work = re.sub(monarch_re, _roman_monarch, work)
    record("roman_numerals", before)

    # 5. Dates: dd/mm/yyyy and ISO yyyy-mm-dd.
    before = work

    def _date_words(day_text: str, month_text: str, year_text: str) -> str | None:
        day = int(day_text)
        month = int(month_text)
        year = int(year_text)
        if not (1 <= day <= 31 and 1 <= month <= 12 and 1 <= year <= 9999):
            return None
        day_words = number_to_words(day, gender="m")
        return f"{day_words} de {MONTHS[month - 1]} de {number_to_words(year, gender='m')}"

    def _replace_dmy(match: re.Match[str]) -> str:
        rendered = _date_words(match.group(1), match.group(2), match.group(3))
        return rendered if rendered is not None else match.group(0)

    def _replace_ymd(match: re.Match[str]) -> str:
        rendered = _date_words(match.group(3), match.group(2), match.group(1))
        return rendered if rendered is not None else match.group(0)

    work = re.sub(
        r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)",
        _replace_dmy,
        work,
    )
    work = re.sub(
        r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)",
        _replace_ymd,
        work,
    )
    record("dates", before)

    # 6. Times (HH:MM). A leading zero hour is fine; validate ranges.
    before = work

    def _replace_time(match: re.Match[str]) -> str:
        hour = int(match.group(1))
        minute = int(match.group(2))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            return match.group(0)
        return _time_to_words(hour, minute)

    work = re.sub(
        r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?:\s*h\b)?(?!\d)",
        _replace_time,
        work,
    )
    work = re.sub(r"\b(las?)\s+\1\b", lambda m: str(m.group(1)), work, flags=re.IGNORECASE)
    record("times", before)

    # 7. IPv4 addresses (optionally with a port) and host:port.
    before = work

    def _replace_ipv4(match: re.Match[str]) -> str:
        address = match.group(1)
        port = match.group(2)
        octets = address.split(".")
        if len(octets) != 4 or any(int(octet) > 255 for octet in octets):
            return match.group(0)
        rendered = " punto ".join(number_to_words(int(octet)) for octet in octets)
        if port is not None:
            rendered += f" dos puntos {number_to_words(int(port))}"
        return rendered

    work = re.sub(
        r"\b((?:\d{1,3}\.){3}\d{1,3})(?::(\d{1,5}))?\b",
        _replace_ipv4,
        work,
    )
    record("ip_addresses", before)

    before = work
    work = re.sub(
        r"\b([A-Za-z][A-Za-z0-9.-]*):(\d{2,5})\b",
        lambda m: (
            f"{m.group(1)} dos puntos {number_to_words(int(m.group(2)))}"
            if int(m.group(2)) <= 65535
            else m.group(0)
        ),
        work,
    )
    record("host_ports", before)

    # 8. Software versions (v4.0.1, 3.12.16, 24.04) versus thousands separators.
    before = work

    def _replace_prefixed_version(match: re.Match[str]) -> str:
        parts = match.group(2).split(".")
        rendered = " punto ".join(number_to_words(int(part)) for part in parts)
        prefix = match.group(1)
        if prefix:
            return f"{prefix}{rendered}"
        return "versión " + rendered

    work = re.sub(
        r"(?i)(\bversi[oó]n\s+)?\bv(\d+(?:\.\d+)+)\b",
        _replace_prefixed_version,
        work,
    )

    def _replace_dotted(match: re.Match[str]) -> str:
        token = match.group(1)
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", token):
            # Spanish thousands separator written with dots.
            next_gender = _next_word_gender(work[match.end() :])
            return number_to_words(
                int(token.replace(".", "")),
                gender=next_gender,
                apocopate=next_gender is not None and not token.endswith(".000"),
            )
        parts = token.split(".")
        return " punto ".join(number_to_words(int(part)) for part in parts)

    work = re.sub(
        r"(?<![\d.,])(\d+(?:\.\d+)+)(?!\d|,\d)",
        _replace_dotted,
        work,
    )
    record("versions", before)

    # 9. Ranges (en dash, em dash, or hyphen between numeric tokens).
    before = work
    work = re.sub(r"(?<=\d)\s*[–—]\s*(?=\d)", " a ", work)
    work = re.sub(r"(?<=\d)\s*-\s*(?=\d)", " a ", work)
    record("ranges", before)

    # 10. Currency.
    before = work

    currency_amount = r"(-?(?:\d{1,3}(?:\.\d{3})+|\d+))(?:,(\d+))?"

    def _replace_euro_after(match: re.Match[str]) -> str:
        return _currency_words(
            match.group(1),
            match.group(2),
            singular="euro",
            plural="euros",
            cent_singular="céntimo",
            cent_plural="céntimos",
        )

    work = re.sub(
        rf"(?<![\w.,]){currency_amount}\s*€",
        _replace_euro_after,
        work,
    )

    def _replace_euro_before(match: re.Match[str]) -> str:
        return _currency_words(
            match.group(1),
            match.group(2),
            singular="euro",
            plural="euros",
            cent_singular="céntimo",
            cent_plural="céntimos",
        )

    work = re.sub(
        rf"€\s*{currency_amount}(?![\w])",
        _replace_euro_before,
        work,
    )

    def _replace_dollar(match: re.Match[str]) -> str:
        return _currency_words(
            match.group(1),
            match.group(2),
            singular="dólar",
            plural="dólares",
            cent_singular="centavo",
            cent_plural="centavos",
        )

    work = re.sub(
        rf"\$\s*{currency_amount}(?![\w])",
        _replace_dollar,
        work,
    )
    work = re.sub(
        rf"(?<![\w.,]){currency_amount}\s*\$",
        _replace_dollar,
        work,
    )
    record("currency", before)

    # 11. Percentages.
    before = work

    def _replace_percent(match: re.Match[str]) -> str:
        integer_text = match.group(1)
        fraction_text = match.group(2)
        return (
            _decimal_to_words(
                integer_text,
                fraction_text,
                gender=None,
                apocopate=False,
            )
            + " por ciento"
        )

    work = re.sub(
        r"(?<![\w.,])(-?(?:\d{1,3}(?:\.\d{3})+|\d+))(?:,(\d+))?\s*%",
        _replace_percent,
        work,
    )
    record("percentages", before)

    # 12. Measurement units.
    before = work

    def _replace_unit(match: re.Match[str]) -> str:
        sign = match.group(1)
        integer_text = match.group(2)
        fraction_text = match.group(3)
        symbol = match.group(4)
        singular, plural, gender = _UNIT_LOOKUP[symbol]
        number_text = f"{sign}{integer_text}"
        return _unit_number_words(
            number_text,
            fraction_text,
            singular=singular,
            plural=plural,
            gender=gender,
        )

    work = re.sub(
        rf"(?<![\w.,])([+-]?)((?:\d{{1,3}}(?:\.\d{{3}})+|\d+))(?:,(\d+))?\s*({_UNIT_PATTERN})(?!\w)",
        _replace_unit,
        work,
    )
    record("units", before)

    # 13. Multiplication sign.
    before = work
    work = re.sub(r"\s*×\s*", " por ", work)
    record("multiplication", before)

    # 14. Ordinals (1.º, 1.ª, 2.º, 3.er, and common variants).
    before = work

    def _replace_ordinal(match: re.Match[str]) -> str:
        value = int(match.group(1))
        suffix = match.group(2).lower()
        if value not in ORDINALS_M:
            return match.group(0)
        if suffix == "er":
            return "tercer" if value == 3 else ORDINALS_M[value]
        base = ORDINALS_M[value]
        if suffix == "ª":
            if value == 1:
                return "primera"
            if base.endswith("o"):
                return base[:-1] + "a"
            return base
        return base

    work = re.sub(
        r"(?<![\w.,])(\d{1,2})(?:\.)?(º|ª|er)(?![A-Za-zÁÉÍÓÚÜÑáéíóúüñ])",
        _replace_ordinal,
        work,
        flags=re.IGNORECASE,
    )
    record("ordinals", before)

    # 15. Mixed alphanumeric codes (Q4_K_M, 7730U, 24L, Q8, ...).
    before = work

    def _code_segment(segment: str) -> str:
        match_letters_then_digits = re.fullmatch(r"([A-Za-z]+)(\d+)", segment)
        if match_letters_then_digits:
            letters = " ".join(
                LETTER_NAMES.get(char.lower(), char.lower())
                for char in match_letters_then_digits.group(1)
            )
            return f"{letters} {number_to_words(int(match_letters_then_digits.group(2)))}"
        match_digits_then_letters = re.fullmatch(r"(\d+)([A-Za-z]+)", segment)
        if match_digits_then_letters:
            letters = " ".join(
                LETTER_NAMES.get(char.lower(), char.lower())
                for char in match_digits_then_letters.group(2)
            )
            return f"{number_to_words(int(match_digits_then_letters.group(1)))} {letters}"
        if segment.isdigit():
            return number_to_words(int(segment))
        if segment.isalpha() and len(segment) == 1:
            return LETTER_NAMES.get(segment.lower(), segment.lower())
        return segment

    def _replace_underscore_code(match: re.Match[str]) -> str:
        token = match.group(1)
        if not re.search(r"[A-Za-z]\d|\d[A-Za-z]", token):
            return match.group(0)
        return " ".join(_code_segment(part) for part in token.split("_"))

    work = re.sub(
        r"(?<!\w)([A-Za-z0-9]+(?:_[A-Za-z0-9]+)+)(?!\w)",
        _replace_underscore_code,
        work,
    )

    def _replace_letters_digits(match: re.Match[str]) -> str:
        letters = match.group(1)
        digits = match.group(2)
        letters_words = " ".join(LETTER_NAMES.get(char.lower(), char.lower()) for char in letters)
        return f"{letters_words} {number_to_words(int(digits))}"

    def _replace_digits_letters(match: re.Match[str]) -> str:
        digits = match.group(1)
        letters = match.group(2)
        letters_words = " ".join(LETTER_NAMES.get(char.lower(), char.lower()) for char in letters)
        return f"{number_to_words(int(digits))} {letters_words}"

    work = re.sub(
        r"(?<![\w.,])([A-Za-z])(\d+)(?![\w])",
        _replace_letters_digits,
        work,
    )
    work = re.sub(
        r"(?<![\w.,])(\d+)([A-Za-z])(?![\w])",
        _replace_digits_letters,
        work,
    )
    record("codes", before)

    # 16. General cardinals, decimals (Spanish comma) and negative numbers.
    before = work

    def _replace_number(match: re.Match[str]) -> str:
        sign = match.group(1)
        grouped_integer = match.group(2)
        plain_integer = match.group(3)
        fraction_text = match.group(4)
        integer_text = grouped_integer if grouped_integer is not None else plain_integer
        rest = work[match.end() :]
        next_gender = _next_word_gender(rest)
        apocopate = next_gender is not None
        if fraction_text is not None:
            # Decimal numbers keep their natural pronunciation; gender agreement
            # only affects the integer part when a noun follows.
            words = _decimal_to_words(
                integer_text,
                fraction_text,
                gender=next_gender,
                apocopate=apocopate,
            )
        else:
            integer = int(integer_text.replace(".", ""))
            words = number_to_words(
                integer,
                gender=next_gender,
                apocopate=apocopate,
            )
        if sign == "-":
            words = f"menos {words}"
        elif sign == "+":
            words = f"más {words}"
        return words

    work = NUMBER_TOKEN_RE.sub(_replace_number, work)
    record("numbers", before)

    # 17. Clean punctuation spacing artifacts introduced by substitutions.
    before = work
    work = re.sub(r"\s+([,.;:!?])", r"\1", work)
    work = re.sub(r"([,.;:!?])(?=[^\s,.;:!?])", r"\1 ", work)
    work = re.sub(r" {2,}", " ", work).strip()
    record("spacing", before)

    for index, url in enumerate(protected_urls):
        work = work.replace(f"\x00{chr(0xE000 + index)}\x00", url)

    return work, rules, warnings


def chunk_text(text: str, *, max_tokens: int = 50) -> list[str]:
    """Split normalized text into prosody-aware chunks of at most ``max_tokens`` words."""

    if not text.strip():
        return []
    if max_tokens < 1:
        raise ValueError("max_tokens must be >= 1")

    sentence_pattern = re.compile(r"[^.!?…]+(?:[.!?…]+|$)")
    sentences = [match.group(0).strip() for match in sentence_pattern.finditer(text)]
    sentences = [sentence for sentence in sentences if sentence]
    if not sentences:
        sentences = [text.strip()]

    chunks: list[str] = []

    def _split_words(sentence: str) -> list[str]:
        words = sentence.split()
        return [
            " ".join(words[start : start + max_tokens])
            for start in range(0, len(words), max_tokens)
        ]

    for sentence in sentences:
        if len(sentence.split()) <= max_tokens:
            chunks.append(sentence)
            continue
        clauses = [
            clause.strip() for clause in re.split(r"(?<=[;:,])\s+", sentence) if clause.strip()
        ]
        current: list[str] = []
        current_words = 0
        for clause in clauses:
            clause_words = len(clause.split())
            if clause_words > max_tokens:
                if current:
                    chunks.append(" ".join(current))
                    current = []
                    current_words = 0
                chunks.extend(_split_words(clause))
                continue
            if current and current_words + clause_words > max_tokens:
                chunks.append(" ".join(current))
                current = [clause]
                current_words = clause_words
            else:
                current.append(clause)
                current_words += clause_words
        if current:
            chunks.append(" ".join(current))
    return chunks
