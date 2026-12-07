#!/usr/bin/env python3
"""Pronunciación de términos técnicos en inglés para voces TTS en español (edge-tts, etc.).

La PANTALLA y los SUBTÍTULOS llevan la ortografía real (GitHub, React, OpenClaw).
Solo el texto que se envía a la VOZ pasa por aquí.

Uso:
  python3 fonetica.py "Para marzo había superado a React en estrellas de GitHub."
  python3 fonetica.py --archivo guion.txt [--extra '{"Portainer":"Portéiner"}']
Imprime el texto para la voz y, en stderr, los términos adaptados automáticamente
(revísalos: si alguno no suena bien, añádelo a diccionario_fonetico.json → "terminos").
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DIC = Path(__file__).with_name("diccionario_fonetico.json")

LETRAS = {"a": "a", "b": "be", "c": "ce", "d": "de", "e": "e", "f": "efe", "g": "ge", "h": "hache", "i": "i",
          "j": "jota", "k": "ka", "l": "ele", "m": "eme", "n": "ene", "o": "o", "p": "pe", "q": "cu", "r": "erre",
          "s": "ese", "t": "te", "u": "u", "v": "uve", "w": "uve doble", "x": "equis", "y": "i griega", "z": "zeta"}
# siglas que se leen como palabra
SIGLAS_PALABRA = {"NASA", "RAM", "ROM", "LAN", "WAN", "OTAN", "ONU", "PIN", "RAID", "SAAS", "CRUD", "JPEG", "WASM"}
# palabras inglesas frecuentes que el TTS español ya lee aceptablemente o que no conviene tocar
NO_TOCAR = {"ok", "web", "online", "offline", "app", "apps", "bug", "bugs", "chat", "click", "clic", "link", "links",
            "email", "show", "hobby", "hardware", "software", "router", "wifi", "kit", "kilo", "kilos", "km",
            "kg", "ranking", "marketing", "parking", "camping", "test", "tests", "stack", "zoom", "look"}

EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️‍←-⇿⬀-⯿]")
URL = re.compile(r"https?://\S+|www\.\S+")
TOKEN = re.compile(r"[A-Za-zÀ-ÿ][\w.\-]*[A-Za-z0-9]|[A-Za-z]{2,}")


def normalizar_texto(t: str) -> str:
    t = URL.sub(" ", t or "")
    t = EMOJI.sub(" ", t)
    t = re.sub(r"[*_`#>|]+", " ", t)
    t = (t.replace("“", "").replace("”", "").replace("«", "").replace("»", "").replace('"', "")
          .replace("‘", "'").replace("’", "'").replace("…", "...").replace("–", ",").replace("—", ","))
    t = re.sub(r"\s+([,.;:!?])", r"\1", re.sub(r"\s+", " ", t)).strip(" ,")
    if t and t[-1] not in ".!?…":
        t += "."
    return t


def _parece_ingles(w: str) -> bool:
    """¿Token técnico/inglés que el TTS español pronunciaría mal?"""
    if re.search(r"[áéíóúñü]", w, re.I) or w.lower() in NO_TOCAR:
        return False
    if re.fullmatch(r"[A-Z]{2,6}\d*", w):                                   # siglas: RTX, AMD, MCP
        return True
    if re.search(r"[a-z][A-Z]", w) or re.search(r"[A-Za-z]\d|\d[A-Za-z]", w):  # CamelCase / Qwen4 / 120b
        return True
    s = w.lower()
    if re.fullmatch(r"[bcdfghjklmnpqrstvwxz]{2,5}", s):                 # fzf, npm, gpt: sin vocales
        return True
    if len(s) < 3:
        return False
    return bool(re.search(r"w|k|sh|th|ck|ph|oo|ou|ing$|tion$|([bdfgpstz])\1|^s[bcdfgklmnpqtvwz]|"
                          r"[^aeiou]y$|y[^aeiou]|gh|eigh|ee$", s))


def _spell(sig: str) -> str:
    if sig.upper() in SIGLAS_PALABRA:
        return sig.lower()
    return " ".join(LETRAS.get(c.lower(), c) for c in sig if c.isalpha())


def _translit(w: str) -> str:
    s = w.lower()
    reglas = [
        (r"z", "s"), (r"^wh", "gu"), (r"^w", "gu"), (r"w", "u"), (r"qu", "cu"), (r"q", "cu"),
        (r"ph", "f"), (r"ck", "k"), (r"eigh", "ei"), (r"igh", "ai"), (r"gh", "g"), (r"th", "z"),
        (r"tion$", "shon"), (r"sion$", "shon"), (r"ing$", "in"), (r"ee", "i"), (r"oo", "u"), (r"ea", "i"),
        (r"ou", "au"), (r"ow$", "ou"), (r"ai", "ei"), (r"ay", "ei"), (r"ey$", "i"),
        (r"a([bcdfgklmnprstv])e$", r"ei\1"), (r"i([bcdfgklmnprstv])e$", r"ai\1"),
        (r"o([bcdfgklmnprstv])e$", r"ou\1"), (r"u([bcdfgklmnprstv])e$", r"iu\1"),
        (r"([^aeiou])y$", r"\1i"), (r"([^aeiou])y([^aeiou])", r"\1i\2"),
        (r"([bdfgkmnpstz])\1", r"\1"),
        (r"^s([bcdfgklmnpqtvz])", r"es\1"),
        (r"g([ei])", r"gu\1"), (r"j", "y"), (r"c([ei])", r"s\1"), (r"^h", "j"),
    ]
    for a, b in reglas:
        s = re.sub(a, b, s)
    return s


def pronunciar(term: str) -> str:
    """'Ghostty'→'gosti', 'RTX'→'erre te equis', 'LiberNT'→'liber ene te', 'Qwen4'→'cuen 4'."""
    trozos = re.findall(r"[A-Z]{2,}(?=[A-Z][a-z]|\b|\d|$)|[A-Z]?[a-z]+|[A-Z]+|\d+(?:\.\d+)?", term.replace("-", " "))
    out = []
    for t in trozos:
        if t[0].isdigit():
            out.append(t)
        elif t.isupper() and len(t) >= 2:
            out.append(_spell(t))
        elif not re.search(r"[aeiouy]", t.lower()):                       # gpt, fzf → deletrear
            out.append(_spell(t))
        elif len(t) == 1:
            out.append(LETRAS.get(t.lower(), t))
        elif _parece_ingles(t) or len(trozos) > 1:
            out.append(_translit(t))
        else:
            out.append(t.lower())
    return re.sub(r"\s+", " ", " ".join(out)).strip()



def detectar_terminos(texto: str, dic: dict[str, str]) -> list[str]:
    cubiertos = texto
    for term in sorted(dic, key=len, reverse=True):
        cubiertos = _patron(term).sub(" ", cubiertos)
    vistos, res = set(), []
    for tok in TOKEN.findall(URL.sub(" ", cubiertos)):
        tok = tok.strip(".-")
        if len(tok) < 2 or tok.lower() in vistos:
            continue
        if _parece_ingles(tok):
            pron = pronunciar(tok)
            if pron and pron.lower() != tok.lower():
                vistos.add(tok.lower())
                res.append(tok)
    return res


def _patron(term: str) -> re.Pattern:
    plural = "(?P<pl>s)?" if term[-1].isalpha() else ""
    return re.compile(r"(?<![\w.\-])" + re.escape(term) + plural + r"(?![\w\-]|\.\w)", re.IGNORECASE)


def aplicar_fonetica(texto: str, dic: dict[str, str]) -> str:
    """Sustituye términos técnicos por su pronunciación (solo para la voz)."""
    out = texto
    for term in sorted(dic, key=len, reverse=True):       # más largos primero
        pron = dic[term]
        if pron.lower() == term.lower():
            continue
        out = _patron(term).sub(lambda m: pron + ("s" if m.groupdict().get("pl") else ""), out)
    return out




def para_voz(texto: str, extra: dict | None = None) -> tuple[str, dict[str, str]]:
    dic = json.loads(DIC.read_text(encoding="utf-8"))["terminos"] if DIC.exists() else {}
    dic.update(extra or {})
    auto = {t: pronunciar(t) for t in detectar_terminos(texto, dic)}
    return aplicar_fonetica(texto, {**auto, **dic}), auto


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("texto", nargs="?")
    ap.add_argument("--archivo")
    ap.add_argument("--extra", help="JSON con pronunciaciones puntuales")
    a = ap.parse_args()
    t = Path(a.archivo).read_text(encoding="utf-8") if a.archivo else (a.texto or sys.stdin.read())
    voz, auto = para_voz(t, json.loads(a.extra) if a.extra else None)
    print(voz)
    if auto:
        print("[fonetica] adaptados automáticamente: " + json.dumps(auto, ensure_ascii=False), file=sys.stderr)
