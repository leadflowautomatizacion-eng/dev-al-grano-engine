#!/usr/bin/env python3
"""Dev Al Grano — autocorrección del guion antes de la voz (se ejecuta solo, sin órdenes).

1. Limpia el texto: emojis, URLs, markdown, comillas tipográficas, espacios.
2. Palabras clave: si falta, no aparece en el texto o es demasiado larga, elige una válida.
3. Fonética automática: detecta términos en inglés/técnicos que NO están en el diccionario
   y genera su pronunciación en español (siglas deletreadas, reglas inglés→español).
   La ortografía en pantalla no cambia nunca; solo la voz.

Uso directo (informe sin renderizar):
  python autofix.py episodios/<id>.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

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

# ----------------------------------------------------------------------------- detección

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
    from generar_niveles_audio import _patron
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

# ----------------------------------------------------------------------------- guion

def elegir_clave(texto: str, clave: str | None, dic: dict[str, str]) -> tuple[str, str | None]:
    """Devuelve (clave, motivo_del_cambio|None)."""
    from generar_niveles_audio import terminos_en
    if clave and len(clave) <= 24 and re.search(re.escape(clave), texto, re.I):
        return clave, None
    candidatos = []
    if clave:                     # clave larga o desajustada: primer trozo de ella que sí está en el texto
        for trozo in re.split(r"[,;:.]|\s+[-–—]\s+", clave):
            for w in [trozo.strip()] + trozo.split():
                w = w.strip(".,;:!?¿¡ ")
                if 2 < len(w) <= 24 and re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", texto, re.I):
                    candidatos.append(w)
                    break
            if candidatos:
                break
    candidatos = candidatos or terminos_en(texto, dic)
    if not candidatos:
        caps = [w.strip(".,;:!?¿¡") for w in texto.split()[1:] if w[:1].isupper() and len(w.strip(".,;:!?")) > 2]
        candidatos = caps or sorted((w.strip(".,;:!?¿¡") for w in texto.split()), key=len, reverse=True)[:1]
    nueva = candidatos[0] if candidatos else ""
    if len(nueva) > 24:
        nueva = nueva[:24].rsplit(" ", 1)[0]
    motivo = ("faltaba" if not clave else "no aparece en el texto" if len(clave) <= 24 else "demasiado larga")
    return nueva, motivo


def preparar_episodio(ep: dict, dic_base: dict[str, str]) -> tuple[dict, dict]:
    """Devuelve (episodio_corregido, informe). No modifica el original."""
    ep = json.loads(json.dumps(ep))
    informe: dict = {"textos_normalizados": [], "claves_corregidas": [], "fonetica_auto": {}}
    dic = {**dic_base, **(ep.get("fonetica") or {})}
    titulo = normalizar_texto(ep.get("titulo", "")).rstrip(".")
    if titulo != ep.get("titulo", ""):
        informe["textos_normalizados"].append({"escena": "titulo", "antes": ep.get("titulo"), "despues": titulo})
        ep["titulo"] = titulo
    for i, esc in enumerate(ep["escenas"]):
        original = esc.get("texto", "")
        limpio = normalizar_texto(original)
        if limpio != " ".join(original.split()):
            informe["textos_normalizados"].append({"escena": i, "antes": original, "despues": limpio})
        esc["texto"] = limpio
        for term in detectar_terminos(limpio, dic):
            dic[term] = informe["fonetica_auto"][term] = pronunciar(term)
    for i, esc in enumerate(ep["escenas"]):
        clave, motivo = elegir_clave(esc["texto"], esc.get("clave"), dic)
        if motivo:
            informe["claves_corregidas"].append({"escena": i, "antes": esc.get("clave"), "despues": clave,
                                                 "motivo": motivo})
        esc["clave"] = clave
    ep["escenas"] = [e for e in ep["escenas"] if e["texto"].strip(" .")]
    ep["fonetica"] = {**informe["fonetica_auto"], **(ep.get("fonetica") or {})}   # lo manual manda
    return ep, informe


if __name__ == "__main__":
    from generar_niveles_audio import cargar_diccionario
    e = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    _, inf = preparar_episodio(e, cargar_diccionario())
    print(json.dumps(inf, ensure_ascii=False, indent=1))
