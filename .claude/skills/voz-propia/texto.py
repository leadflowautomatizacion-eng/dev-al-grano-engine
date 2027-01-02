"""Del guion escrito a lo que hay que decir: cifras, monedas, siglos, siglas y frases del tamaño justo."""
import json
import re
import unicodedata
from pathlib import Path

from num2words import num2words

AQUI = Path(__file__).parent
MASC = {"días", "mapas", "planetas", "problemas", "programas", "sistemas", "idiomas", "temas", "artistas", "turistas", "poemas", "gramas", "kilogramas", "especialistas", "periodistas", "futbolistas", "atletas", "guardias", "policías", "centímetros"}
FEM = {"mujeres", "ciudades", "veces", "naves", "torres", "calles", "noches", "tardes", "partes", "redes", "leyes", "voces", "luces", "cruces", "claves", "fases", "bases", "clases", "series", "imágenes", "plantas", "manos"}
ABREV = {"es": {r"EE\.? ?UU\.?": "Estados Unidos", r"Sr\.": "señor", r"Sra\.": "señora", r"Dr\.": "doctor", r"Dra\.": "doctora", r"etc\.": "etcétera", r"p\. ej\.": "por ejemplo", r"a\. ?C\.": "antes de Cristo", r"d\. ?C\.": "después de Cristo", r"vs\.?": "contra", r"n\.º|nº": "número", r"aprox\.": "aproximadamente"},
         "en": {r"Mr\.": "mister", r"Mrs\.": "missus", r"Dr\.": "doctor", r"vs\.?": "versus", r"etc\.": "et cetera"}}
MONEDA = {"es": {"€": ("euro", "euros"), "$": ("dólar", "dólares"), "£": ("libra", "libras")}, "en": {"€": ("euro", "euros"), "$": ("dollar", "dollars"), "£": ("pound", "pounds")}}
UNIDAD = {"es": {"km/h": "kilómetros por hora", "km²": "kilómetros cuadrados", "m²": "metros cuadrados", "km": "kilómetros", "kg": "kilos", "cm": "centímetros", "mm": "milímetros", "GB": "gigas", "TB": "teras", "MB": "megas", "°C": "grados", "ºC": "grados", "m": "metros", "h": "horas"}, "en": {"km/h": "kilometers per hour", "km": "kilometers", "kg": "kilos", "GB": "gigabytes", "TB": "terabytes", "°C": "degrees"}}
MAGN = {"es": {"M": ("millón", "millones"), "mill.": ("millón", "millones"), "B": ("mil millones", "mil millones"), "K": ("mil", "mil"), "k": ("mil", "mil")}, "en": {"M": ("million", "million"), "B": ("billion", "billion"), "K": ("thousand", "thousand"), "k": ("thousand", "thousand")}}
NUM = {"es": r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?", "en": r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"}
UNO = set("euro dólar libra año mes día hora vez semana persona minuto segundo millón hombre mujer vídeo canal gramo metro kilómetro punto grado".split())
ROMANO = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def valor(s: str, idi: str):
    s = s.replace(".", "").replace(",", ".") if idi == "es" else s.replace(",", "")
    return float(s) if "." in s else int(s)


def letras(n, idi: str, genero: str = "") -> str:
    if isinstance(n, float):
        e, d = str(n).split(".")
        ceros = ("cero " if idi == "es" else "zero ") * (len(d) - len(d.lstrip("0")))
        if idi == "es":
            return f"{letras(int(e), idi)} coma {ceros}{letras(int(d), idi) if int(d) else ''}".strip()
        return f"{letras(int(e), idi)} point " + " ".join(num2words(int(c)) for c in d)
    t = num2words(n, lang=idi)
    if idi == "es" and genero:
        if genero == "f":
            t = re.sub(r"cientos\b", "cientas", t).replace("quinientos", "quinientas")
            t = re.sub(r"uno$", "una", t).replace("veintiún mil", "veintiuna mil").replace(" un mil", " una mil")
        else:
            t = re.sub(r"veintiuno$", "veintiún", t)
            t = re.sub(r"uno$", "un", t)
    return t


def genero(palabra: str) -> str:
    p = palabra.lower()
    if p in MASC:
        return "m"
    if p in FEM or re.search(r"(as|ciones|siones|dades|tades|tudes)$", p) or p in ("libra", "persona", "hora", "vez", "semana"):
        return "f"
    return "m"


def romano(r: str) -> int:
    v = [ROMANO[c] for c in r]
    return sum(-a if i + 1 < len(v) and a < v[i + 1] else a for i, a in enumerate(v))


def diccionario(extra=None) -> dict:
    d = json.loads((AQUI / "pronuncia.json").read_text())
    for f in filter(None, [extra]):
        x = json.loads(Path(f).read_text())
        d.update(x.get("terminos", x))
    return d


def hablar(t: str, idi: str = "es", dic: dict | None = None) -> str:
    """Texto tal y como se debe leer en voz alta."""
    t = unicodedata.normalize("NFC", t)
    t = re.sub(r"https?://(?:www\.)?|\bwww\.", "", t)
    t = re.sub(r"[*_`#>|~]", "", t).replace("…", "...").replace("“", '"').replace("”", '"')
    t = "".join(c for c in t if unicodedata.category(c) not in ("So", "Cs", "Co") or c in "°º")
    for k, v in sorted((dic or {}).items(), key=lambda x: -len(x[0])):
        t = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", lambda _: v, t, flags=0 if k.isupper() else re.I)
    for k, v in ABREV[idi].items():
        t = re.sub(rf"(?<!\w)(?:{k})(?=\s|,|;|:|\)|$)", v, t)
    N, mon, mag = NUM[idi], MONEDA[idi], MAGN[idi]
    m_mag = "|".join(re.escape(x) for x in mag)
    de = " de " if idi == "es" else " "

    def dinero(s, g, sim):
        n, (uno, varios) = valor(s, idi), mon[sim]
        if g and g.strip() in mag:
            a, b = mag[g.strip()]
            return f"{letras(n, idi, 'm')} {a if n == 1 else b}{de if a.startswith('mill') or 'millones' in b else ' '}{varios}"
        if isinstance(n, float) and idi == "es" and len(re.split(r",", s)[-1]) == 2:
            e, c = int(n), round((n - int(n)) * 100)
            if not e:
                return f"{letras(c, idi, 'm')} {'céntimo' if c == 1 else 'céntimos'}"
            return f"{letras(e, idi, genero(varios))} {uno if e == 1 else varios} con {letras(c, idi, 'm')}" if c else f"{letras(e, idi, genero(varios))} {varios}"
        return f"{letras(n, idi, genero(varios) if idi == 'es' and not isinstance(n, float) else '')} {uno if n == 1 else varios}"
    t = re.sub(rf"([€$£]) ?({N}) (million|billion|trillion|millones|millón|mil millones|billones)\b(?: de)?", lambda m: f"{letras(valor(m[2], idi), idi, 'm')} {m[3]}{de}{mon[m[1]][1]}", t)
    t = re.sub(rf"({N}) (millones|millón|mil millones|billones) ?([€$£])", lambda m: f"{letras(valor(m[1], idi), idi, 'm')} {m[2]}{de}{mon[m[3]][1]}", t)
    t = re.sub(rf"([€$£]) ?({N})(?: ?({m_mag})\b)?", lambda m: dinero(m[2], m[3], m[1]), t)
    t = re.sub(rf"({N})(?: ?({m_mag}))? ?([€$£])", lambda m: dinero(m[1], m[2], m[3]), t)
    t = re.sub(rf"({N}) ?%", lambda m: f"{letras(valor(m[1], idi), idi)} {'por ciento' if idi == 'es' else 'percent'}", t)
    t = re.sub(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", lambda m: f"{letras(int(m[1]), idi, 'f')}{' y ' + letras(int(m[2]), idi) if int(m[2]) else ' en punto' if idi == 'es' else ''}" if idi == "es" else f"{letras(int(m[1]), idi)} {letras(int(m[2]), idi) if int(m[2]) else 'o clock'}", t)
    for u in sorted(UNIDAD[idi], key=len, reverse=True):
        t = re.sub(rf"(?<=\d) ?{re.escape(u)}(?!\w)", " " + UNIDAD[idi][u], t)
    if idi == "en":                            # años: 1923, nineteen twenty-three
        t = re.sub(r"\b(1[1-9]|20)(\d\d)\b", lambda m: num2words(int(m[0]), lang="en", to="year"), t)
    if idi == "es":
        t = re.sub(r"\b([Ss]iglos?) ([IVXLC]+)\b", lambda m: f"{m[1]} {letras(romano(m[2]), idi)}", t)
        t = re.sub(r"\b(\d+)[ºª]", lambda m: re.sub(r"o\b", "a", o) if m[0][-1] == "ª" and (o := num2words(int(m[1]), lang="es", to="ordinal")) else num2words(int(m[1]), lang="es", to="ordinal"), t)
    t = re.sub(rf"(?<![\w.,])({N})(?:(\s+)([^\W\d_]+))?(?!\d)", lambda m: letras(valor(m[1], idi), idi, genero(m[3]) if idi == "es" and m[3] and (m[3][-1] == "s" or m[3].lower() in UNO) else "") + (m[2] or "") + (m[3] or ""), t)
    t = re.sub(r"\d+", lambda m: letras(int(m[0]), idi), t)
    t = t.replace("&", " y " if idi == "es" else " and ").replace("+", " más " if idi == "es" else " plus ").replace("/", " ")
    return re.sub(r"\s+", " ", t).replace(" ,", ",").replace(" .", ".").strip()


def frases(p: str, tope: int = 220) -> list[str]:
    """Trozos de 60 a 220 letras: las frases muy cortas suenan raras solas y las largas se desvían."""
    s = re.findall(r".+?(?:[.!?…]+[\"»)]*(?=\s|$)|$)", p.strip(), flags=re.S)
    trozos = []
    for f in (x.strip() for x in s if x.strip()):
        while len(f) > tope:
            c = max((f.rfind(x, 40, tope) for x in (";", ":", ",")), default=-1)
            c = c + 1 if c > 0 else f.rfind(" ", 0, tope)
            c = c if c > 0 else tope
            trozos.append(f[:c].strip())
            f = f[c:].strip()
        trozos.append(f)
    sal = []
    for f in trozos:
        if sal and (len(sal[-1]) < 60 or len(f) < 25) and len(sal[-1]) + len(f) < tope:
            sal[-1] += " " + f
        else:
            sal.append(f)
    return sal


def limpio(t: str) -> list[str]:
    t = unicodedata.normalize("NFD", t.lower())
    return re.findall(r"[a-zñ]+", "".join(c for c in t if unicodedata.category(c) != "Mn" or c == "\u0303").replace("n\u0303", "ñ"))
