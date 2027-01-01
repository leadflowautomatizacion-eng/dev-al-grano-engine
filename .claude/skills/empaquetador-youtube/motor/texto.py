"""Utilidades de texto comunes."""
from __future__ import annotations

import re
import sys
import unicodedata

VACIAS = set("a al ante con contra de del desde el ella en entre es esa ese eso esta este esto ha han hay he la las le "
             "lo los mas me mi muy ni no o para pero por que se ser si sin sobre son su sus te tu tus un una uno unos "
             "unas y ya yo como cuando donde quien cual todo todos toda todas asi aqui ahi fue era eran solo tan tambien "
             "the of and to for in on is a an it this that with your you my i how what why vs".split())
GENERICAS = set("espanol tutorial explicacion explicado gratis mejor mejores significado historia curiosidades "
                "documental resumen completo shorts video hoy".split())
EMOJI = re.compile(r"[\U0001F000-\U0001FAFF☀-➿⭐⬆]")
NUM_PAL = {"cero": "0", "un": "1", "uno": "1", "una": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5",
           "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10", "cien": "100", "mil": "1000"}


def log(m: str) -> None:
    print(m, file=sys.stderr, flush=True)


def plano(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")


def palabras(s: str) -> list[str]:
    return [w.strip(".-") for w in re.findall(r"[a-z0-9][a-z0-9.+#-]*", plano(s)) if w.strip(".-")]


def raiz(w: str) -> str:
    """Plural y singular cuentan igual."""
    return re.sub(r"(?<=[aeiou])s$|(?<=[^aeiou])es$", "", w) if len(w) > 4 else w


def contenido(s: str) -> set[str]:
    return {raiz(w) for w in palabras(s) if w not in VACIAS and len(w) > 1}


def cifras(t: str) -> set[str]:
    return {re.sub(r"[.,](?=\d{3}(?!\d))", "", n).replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)*", str(t))}


def simbolos(t: str) -> str:
    t = re.sub(r"(\d)\s*(?:dólares|dolares|USD)\b", r"\1 $", str(t))
    return re.sub(r"\s+", " ", re.sub(r"(\d)\s*(?:euros|EUR)\b", r"\1 €", t)).strip()


def parecido(a: str, b: str) -> float:
    A, B = contenido(a), contenido(b)
    return len(A & B) / len(A | B) if A and B else 0.0
