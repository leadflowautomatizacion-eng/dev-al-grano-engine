#!/usr/bin/env python3
"""Dev Al Grano — empaquetado de YouTube: miniatura, título, descripción y tags con datos reales.

Nadie fuera de YouTube conoce el algoritmo. Esta herramienta mide lo que sí es público:
  1. Busca el tema en YouTube (en español) y localiza los canales que compiten.
  2. Descarga los ~30 últimos vídeos de cada canal y calcula su MULTIPLICADOR:
     visitas / mediana del propio canal (así un canal grande no distorsiona).
  3. Aprende qué rasgos de título y de miniatura van con multiplicadores altos y lo valida con
     canales que no ha visto. Si los datos no predicen nada, su peso en la nota baja hasta 0.
  4. Puntúa los candidatos (los tuyos, los de Ollama si está en marcha y los extraídos del guion).
  5. Renderiza las miniaturas, pasa su QA y elige 3 distintas para «Probar y comparar» de YouTube.
Sin API de pago, sin clave y sin copiar cifras ajenas: un número que no está en el guion se descarta.

Uso
  python empaquetar.py episodios/<ep>.json
  python empaquetar.py --tema "Ollama" --guion guion.txt [--formato largo]
  python empaquetar.py episodios/<ep>.json --sin-red       # sin YouTube: solo reglas
Candidatos propios (opcional), en empaquetados/<id>.json:
  {
    "tema": "OpenClaw",
    "titulos": ["..."],
    "miniaturas": [{"plantilla": "cifra|alerta|terminal|versus", "texto": "380 $", "sub": "en una noche",
                    "icono": "alerta|dinero|terminal|rayo|candado", "contra": "solo versus",
                    "imagen": "ruta a tu PNG (cara, logo, captura); muy recomendable; no en terminal"}],
    "descripcion": "párrafo opcional",
    "enlaces": ["Repositorio: https://..."],
    "tags": ["..."]
  }
Salida: build/<id>/paquete/  PAQUETE.md · paquete.json · miniatura_A/B/C.png · estanteria.png
Códigos de salida: 0 = QA: OK · 1 = QA: FAIL · 2 = error de entrada
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import re
import statistics
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from generar_niveles_audio import cargar_diccionario, terminos_en

ROOT = Path(__file__).resolve().parent
HTML = ROOT / "miniatura.html"
CACHE = ROOT / "build" / ".cache_youtube"
CACHE_H = 72
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
# consultas del nicho: completan la muestra cuando el tema es demasiado nuevo
NICHO = ["ia en local", "alternativas open source", "herramientas para programadores", "self hosted docker",
         "agentes de ia programar", "claude code tutorial", "modelos ia local pc", "homelab servidor casa",
         "n8n automatización", "linux terminal comandos", "noticias inteligencia artificial programación"]
# un canal entra en la muestra si al menos el 30 % de sus títulos son de tecnología
TECNO = re.compile(r"\b(ia|ai|llms?|gpt\w*|chatgpt|claude|gemini|openai|ollama|llama|qwen|deepseek|agentes?|open ?source|"
                   r"código|code|program\w+|desarroll\w+|docker|linux|ubuntu|windows|server|servidor|self.?hosted|nas|"
                   r"homelab|proxmox|github|git|python|javascript|react|rust|api|apis|cli|terminal|software|apps?|web|"
                   r"n8n|automatiza\w*|gpu|rtx|nvidia|pc|mcp|tokens|vps|cloud|nube|local|hack\w*|ciberseguridad)\b", re.I)
VACIAS = set("a al ante con contra de del desde el ella en entre es esa ese eso esta este esto ha han hay he la las le "
             "lo los mas me mi muy ni no o para pero por que se ser si sin sobre son su sus te tu tus un una uno unos "
             "y ya yo como cuando donde todo todos the of and to for in on is".split())
GENERICAS = set("español espanol gratis local tutorial opiniones review que es como usar instalar 2026 2027 ia ai".split())


def log(m: str) -> None:
    print(m, file=sys.stderr, flush=True)


def plano(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def palabras(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9][a-z0-9.+#-]*", plano(s).replace("$", " ")) if w.strip(".-")]


# ----------------------------------------------------------------------------- 1. datos públicos de YouTube

def bajar(url: str, binario: bool = False):
    """GET con caché en disco. Sin trucos: si YouTube bloquea, se sigue sin esos datos."""
    f = CACHE / hashlib.sha1(url.encode()).hexdigest()
    if f.is_file() and time.time() - f.stat().st_mtime < CACHE_H * 3600:
        d = f.read_bytes()
    else:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "es-ES,es;q=0.9"})
        for i in range(3):
            try:
                with urllib.request.urlopen(req, timeout=25) as r:
                    d = r.read()
                break
            except Exception as e:  # noqa: BLE001
                if getattr(e, "code", 500) in (403, 404) or i == 2:
                    raise
                time.sleep(2 ** (i + 1))
        CACHE.mkdir(parents=True, exist_ok=True)
        f.write_bytes(d)
    return d if binario else d.decode("utf-8", "ignore")


def yt_data(url: str) -> dict:
    m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});\s*</script>", bajar(url), re.S)
    if not m:
        raise ValueError("sin ytInitialData (bloqueo o cambio de formato de YouTube)")
    return json.loads(m.group(1))


def nodos(o, clave: str):
    if isinstance(o, dict):
        if clave in o:
            yield o[clave]
        for v in o.values():
            yield from nodos(v, clave)
    elif isinstance(o, list):
        for v in o:
            yield from nodos(v, clave)


def visitas(s: str) -> int | None:
    """'534.206 visualizaciones', '1,2 M de visualizaciones', '53 mil visualizaciones' → int."""
    m = re.search(r"(\d[\d.,]*)\s*(mil\b|millones|millón|m\b|k\b)?[^\d]*?(?:visualizaci|visitas|vistas|views)",
                  (s or "").replace("\xa0", " "), re.I)
    if not m:
        return None
    n, u = m.group(1), (m.group(2) or "").lower()
    if not u:
        return int(re.sub(r"\D", "", n))
    return int(float(n.replace(".", "").replace(",", ".")) * (1e3 if u in ("mil", "k") else 1e6))


def antiguedad(s: str) -> float | None:
    m = re.search(r"hace\s+(\d+)\s*(segundo|minuto|min|hora|h|día|dia|semana|mes|año|d|a)", s or "", re.I)
    if not m:
        return None
    d = {"s": 1 / 86400, "m": 1 / 1440, "h": 1 / 24, "d": 1, "a": 365}
    u = plano(m.group(2))
    return int(m.group(1)) * (7 if u == "semana" else 30 if u == "mes" else d[u[0]])


def _runs(o) -> str:
    return (o or {}).get("simpleText") or "".join(r.get("text", "") for r in (o or {}).get("runs", []))


def sugerencias(q: str) -> list[str]:
    url = "https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl=es&gl=ES&oe=utf-8&q="
    try:
        return [s for s in json.loads(bajar(url + urllib.parse.quote(q)))[1]]
    except Exception as e:  # noqa: BLE001
        log(f"[paquete] sin autocompletado para «{q}» ({str(e)[:60]})")
        return []


def buscar(q: str) -> list[dict]:
    d = yt_data("https://www.youtube.com/results?sp=EgQIBRAB&hl=es&gl=ES&search_query=" + urllib.parse.quote_plus(q))
    out = []
    for v in nodos(d, "videoRenderer"):
        try:
            canal = v["ownerText"]["runs"][0]
            out.append({"id": v["videoId"], "titulo": _runs(v["title"]), "canal": canal["text"],
                        "canal_id": canal["navigationEndpoint"]["browseEndpoint"]["browseId"]})
        except (KeyError, IndexError):
            continue
    return out


def videos_canal(cid: str, formato: str) -> list[dict]:
    """Últimos vídeos (o Shorts) del canal con su multiplicador frente a la mediana del canal."""
    pestana = "shorts" if formato == "short" else "videos"
    d = yt_data(f"https://www.youtube.com/channel/{cid}/{pestana}?hl=es&gl=ES")
    vs = []
    if formato == "short":
        for s in nodos(d, "shortsLockupViewModel"):
            o = s.get("overlayMetadata", {})
            t = o.get("primaryText", {}).get("content", "")
            n = visitas(" ".join(nodos(o.get("secondRow", {}), "content")) or
                        o.get("secondaryText", {}).get("content", "") or s.get("accessibilityText", ""))
            if t and n and not t.endswith("..."):
                vs.append({"id": s.get("entityId", "").split("item-")[-1], "titulo": t, "vistas": n, "dias": None})
        vs = vs[3:]                                     # los más nuevos aún no han acumulado visitas
    else:
        for l in nodos(d, "lockupViewModel"):
            m = l.get("metadata", {}).get("lockupMetadataViewModel")
            if not m:
                continue
            partes = [p.get("accessibilityLabel") or p.get("text", {}).get("content", "")
                      for ps in nodos(m.get("metadata", {}), "metadataParts") for p in ps]
            n = next((x for x in map(visitas, partes) if x), None)
            a = next((x for x in map(antiguedad, partes) if x is not None), None)
            if n and a is not None and 7 <= a <= 1100:
                vs.append({"id": l["contentId"], "titulo": m["title"]["content"], "vistas": n, "dias": a})
    if len(vs) < 8:
        return []
    med = statistics.median(v["vistas"] for v in vs)
    if med < 100:
        return []
    return [{**v, "canal_id": cid, "x": round(v["vistas"] / med, 2)} for v in vs]


def es_espanol(ts: list[str]) -> bool:
    t = " ".join(ts).lower()
    es = len(re.findall(r"\b(el|la|los|las|de|que|con|para|una|en|tu|cómo|y)\b", t))
    en = len(re.findall(r"\b(the|with|for|your|how|to|and|of|is)\b", t))
    return es > 2 * en and es >= len(ts) / 2


def recoger(tema: str, formato: str, max_canales: int) -> dict:
    sug = sugerencias(tema)
    consultas = [tema, f"{tema} español"] + sug[1:4] + NICHO
    comp, canales, fallos = [], {}, 0
    for i, q in enumerate(consultas):
        try:
            res = buscar(q)
        except Exception as e:  # noqa: BLE001
            fallos += 1
            log(f"[paquete] búsqueda «{q}»: {str(e)[:80]}")
            continue
        for v in res:
            canales.setdefault(v["canal_id"], v["canal"])
            if i < len(consultas) - len(NICHO) and v["id"] not in {c["id"] for c in comp} \
                    and plano(tema) in plano(v["titulo"]):
                comp.append(v)

    def uno(cid):
        try:
            return videos_canal(cid, formato)
        except Exception as e:  # noqa: BLE001
            log(f"[paquete] canal {canales[cid]}: {str(e)[:70]}")
            return []
    with ThreadPoolExecutor(4) as ex:
        lotes = [l for l in ex.map(uno, list(canales)[:max_canales]) if l and es_espanol([v["titulo"] for v in l])
                 and sum(bool(TECNO.search(v["titulo"])) for v in l) >= .3 * len(l)]
    return {"sugerencias": sug, "competencia": comp[:12], "corpus": [v for l in lotes for v in l],
            "canales": len(lotes), "busquedas_fallidas": fallos}


# ----------------------------------------------------------------------------- 2. rasgos y modelo

RASGOS_TITULO = {
    "cifra": r"\d",
    "dinero": r"[$€]|\b(dólares|euros|dinero|precio|coste|cuesta|pagar|pagando|factura)\b",
    "gratis": r"\b(gratis|gratuit\w+|free|0 ?[$€]|sin pagar)",
    "pregunta": r"[¿?]",
    "exclamación": r"[¡!]",
    "pérdida o aviso": r"\b(no|nunca|deja|dejes|error(es)?|trampa|peligro|cuidado|adiós|fin|muerte|muere|mentira|"
                       r"problema|nadie|peor|roto|hack\w*|roba\w*)\b",
    "cómo / tutorial": r"\b(cómo|tutorial|curso|guía|paso a paso|aprende|instala\w*)\b",
    "experiencia propia": r"\b(he|probé|probando|hice|mi|mis|me|uso)\b",
    "habla al espectador": r"\b(tu|tus|te|ti|tienes|puedes|necesitas|deberías|estás)\b",
    "comparativa": r"\bvs\.?\b|\bcontra\b|\bmejor que\b|\balternativa",
    "novedad": r"\b(nuev[oa]s?|acaba\w*|ya|ahora|202[5-9]|por fin|lanza\w*)\b",
    "superlativo": r"\b(mejor(es)?|top|más|increíble|brutal|definitiv\w+|total)\b",
    "dos partes (: | –)": r"[:|–—]|\s-\s",
    "palabra EN MAYÚSCULAS": None,
    "corto (≤45)": None,
    "largo (>65)": None,
    "emoji": r"[\U0001F000-\U0001FAFF☀-➿]",
}


def rasgos_titulo(t: str) -> dict[str, float]:
    f = {k: float(bool(re.search(p, t, re.I))) for k, p in RASGOS_TITULO.items() if p}
    f["palabra EN MAYÚSCULAS"] = float(bool(re.search(r"\b[A-ZÁÉÍÓÚÑ]{5,}\b", t)))
    f["corto (≤45)"] = float(len(t) <= 45)
    f["largo (>65)"] = float(len(t) > 65)
    return {k: f[k] for k in RASGOS_TITULO}


RASGOS_IMG = ["brillo", "contraste", "saturación", "detalle (bordes)", "zona oscura", "zona clara"]


def rasgos_imagen(im: Image.Image) -> dict[str, float]:
    a = np.asarray(im.convert("RGB").resize((160, 90)), dtype=np.float32) / 255
    g = a @ np.array([.299, .587, .114], dtype=np.float32)
    mx, mn = a.max(2), a.min(2)
    return dict(zip(RASGOS_IMG, map(float, (
        g.mean(), g.std(), ((mx - mn) / (mx + 1e-6)).mean(),
        (np.abs(np.diff(g, axis=0)).mean() + np.abs(np.diff(g, axis=1)).mean()),
        (g < .2).mean(), (g > .8).mean()))))


def _rangos(x: np.ndarray) -> np.ndarray:
    _, inv, n = np.unique(x, return_inverse=True, return_counts=True)
    return (np.cumsum(n) - (n - 1) / 2)[inv]


def spearman(a, b) -> float:
    ra, rb = _rangos(np.asarray(a)), _rangos(np.asarray(b))
    return 0.0 if ra.std() == 0 or rb.std() == 0 else float(np.corrcoef(ra, rb)[0, 1])


class Modelo:
    """Ridge sobre log2(multiplicador), validado dejando canales enteros fuera."""

    def __init__(self, filas: list[dict], nombres: list[str]):
        self.nombres, self.ok, self.r, self.n = nombres, False, 0.0, len(filas)
        grupos = np.array([f["canal_id"] for f in filas])
        if len(filas) < 120 or len(set(grupos)) < 6:
            return
        X = np.array([[f["f"][k] for k in nombres] for f in filas])
        edad = np.log1p(np.array([f["dias"] or 0 for f in filas], dtype=float))
        y = np.clip(np.log2(np.array([f["x"] for f in filas])), -3, 4)
        for g in set(grupos):                            # todo se compara dentro del canal
            m = grupos == g
            y[m] -= y[m].mean()
            edad[m] -= edad[m].mean()
        cs = sorted(set(grupos))
        rs = []
        for k in range(5):
            test = np.isin(grupos, cs[k::5])
            p = self._ajusta(X[~test], edad[~test], y[~test])
            pred = (X[test] - p[0]) / p[1] @ p[2]
            rs += [spearman(pred[grupos[test] == g], y[test][grupos[test] == g]) for g in cs[k::5]]
        self.r = float(np.mean(rs))
        self.mu, self.sd, self.w = self._ajusta(X, edad, y)
        self.base = np.sort((X - self.mu) / self.sd @ self.w)
        self.ok = True
        self.X, self.y = X, y

    @staticmethod
    def _ajusta(X, edad, y, lam=30.0):
        mu, sd = X.mean(0), X.std(0) + 1e-6
        Z = np.column_stack([(X - mu) / sd, edad / (edad.std() + 1e-6)])
        w = np.linalg.solve(Z.T @ Z + lam * np.eye(Z.shape[1]), Z.T @ (y - y.mean()))
        return mu, sd, w[:-1]                            # la edad solo corrige; no puntúa

    @property
    def peso(self) -> float:
        """0 si no predice en canales no vistos; máximo 0.5 con correlación ≥ 0.25."""
        return round(0.5 * float(np.clip(self.r / 0.25, 0, 1)), 2) if self.ok else 0.0

    def percentil(self, f: dict[str, float]) -> float:
        if not self.ok:
            return 50.0
        p = float((np.array([f[k] for k in self.nombres]) - self.mu) / self.sd @ self.w)
        return 100 * (np.searchsorted(self.base, p, "left") + np.searchsorted(self.base, p, "right")) / 2 / len(self.base)

    def efectos(self, minimo: int = 25) -> list[dict]:
        """Con/sin cada rasgo, dentro del canal, con margen del 95 %.

        «claro» exige 3 errores típicos: con 17 rasgos, alguno pasaría el 95 % por azar."""
        if not self.ok:
            return []
        out = []
        for j, k in enumerate(self.nombres):
            con, sin = self.y[self.X[:, j] > .5], self.y[self.X[:, j] <= .5]
            if min(len(con), len(sin)) < minimo:
                continue
            d = con.mean() - sin.mean()
            e = 1.96 * (con.var() / len(con) + sin.var() / len(sin)) ** .5
            out.append({"rasgo": k, "efecto_pct": round(100 * (2 ** d - 1)), "n": int(len(con)),
                        "min_pct": round(100 * (2 ** (d - e) - 1)), "max_pct": round(100 * (2 ** (d + e) - 1)),
                        "claro": bool(abs(d) > 1.53 * e)})
        return sorted(out, key=lambda r: -r["efecto_pct"])


# ----------------------------------------------------------------------------- 3. guion y candidatos

def simbolos(t: str) -> str:
    t = re.sub(r"(\d)\s*(?:dólares|dolares|USD)\b", r"\1 $", t)
    return re.sub(r"(\d)\s*(?:euros|EUR)\b", r"\1 €", t)


NUM_PAL = {"cero": "0", "un": "1", "uno": "1", "una": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5",
           "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10"}


def cifras(t: str) -> set[str]:
    return {re.sub(r"[.,](?=\d{3}\b)", "", n).replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)*", t)}


class Guion:
    def __init__(self, ep: dict, tema: str | None):
        self.ep, self.extra = ep, ep.get("empaquetado") or {}
        self.formato = ep.get("formato", "largo")
        self.titulo = simbolos(ep.get("titulo", "")).strip()
        self.frases = [simbolos(e["texto"]).strip() for e in ep["escenas"] if e.get("texto", "").strip()]
        self.texto = " ".join([self.titulo] + self.frases)
        dic = cargar_diccionario(ep.get("fonetica"))
        self.terminos = terminos_en(self.texto, dic)
        self.terminos = [re.search(re.escape(t), self.texto, re.I).group(0) for t in self.terminos]
        self.tema = tema or self.extra.get("tema") or self._tema()
        self.cifras = cifras(self.texto) | {NUM_PAL[w] for w in palabras(self.texto) if w in NUM_PAL}
        if re.search(r"\bgratis\b|sin pagar", self.texto, re.I):
            self.cifras.add("0")                         # «gratis» permite escribir «0 $»
        self.vocab = set(palabras(self.texto)) | set(palabras(self.tema))

    def _tema(self) -> str:
        if not self.terminos:
            caps = re.findall(r"(?<![.!?¿¡] )(?<!^)\b[A-ZÁÉÍÓÚ]\w{3,}", self.texto)
            return statistics.mode(caps) if caps else self.titulo
        bajo = plano(self.texto)
        # primero nombres propios (OpenClaw antes que token); luego el que más aparece, el del título y el primero
        return max(self.terminos, key=lambda t: (t != t.lower(), bajo.count(plano(t)), plano(t) in plano(self.titulo),
                                                 -bajo.find(plano(t))))


TENSION = re.compile(RASGOS_TITULO["pérdida o aviso"] + "|" + RASGOS_TITULO["dinero"] + r"|\d|[¿?]|\bgratis\b|\bsin\b",
                     re.I)


def motivo_descarte(t: str, g: Guion) -> str | None:
    if not 12 <= len(t) <= 100:
        return f"longitud {len(t)} (12-100)"
    falsas = {c for c in cifras(t) if c not in g.cifras}
    if falsas:
        return f"cifra que no está en el guion: {', '.join(sorted(falsas))}"
    if "$" in t + g.texto and "€" in t + g.texto:
        return "mezcla $ y €"
    if re.search(RASGOS_TITULO["emoji"], t):
        return "emoji"
    if re.match(r"\s*(hola|bienvenid|buenas)", t, re.I):
        return "saludo"
    return None


def con_tema(T: str, c: str) -> str:
    c = c if re.match(r"\w*[A-ZÁÉÍÓÚÑ]{2}|\w+[A-Z]", c) else c[:1].lower() + c[1:]
    return f"{T}{',' if ':' in c else ':'} {c}"               # nunca dos veces «:»


def titulos_extraidos(g: Guion) -> list[str]:
    """Sin IA: títulos sacados del guion, sin añadir afirmaciones."""
    T, out = g.tema, [g.titulo]
    if plano(T) not in plano(g.titulo):
        out.append(con_tema(T, g.titulo))
    for f in g.frases:
        for c in [f] + re.split(r"(?<=[.:;?!])\s+", f):
            c = c.strip(" .,:;")
            if 15 <= len(c) <= 60 and TENSION.search(c) and not re.search(r"canal|vídeo (completo|largo)", c, re.I):
                out.append(c if plano(T) in plano(c) else con_tema(T, c))
    out.append(f"¿Merece la pena {T}? Análisis sin humo")
    return out


def minis_extraidas(g: Guion) -> list[dict]:
    out = []
    for f in [g.titulo] + g.frases:
        for m in re.finditer(r"(\d[\d.,]*\s*(?:\$|€|%|tokens?|años|días|horas|minutos|GB|x)?)\s*((?:en|al|de|por)\s+"
                             r"(?:\w+\s?){1,3})?", f):
            c, resto = m.group(1).strip(" .,"), (m.group(2) or "").strip()
            if not re.search(r"\D$", c) or re.fullmatch(r"[\d.,]+", c):
                continue
            resto = re.split(r"\s(?:y|o|que|para|pero)\b", resto)[0]
            while resto and plano(resto.split()[-1]) in VACIAS:
                resto = " ".join(resto.split()[:-1])
            out.append({"plantilla": "cifra", "texto": c, "sub": resto or g.tema,
                        "icono": "dinero" if re.search("[$€]", c) else "rayo"})
    claves = [e.get("clave", "") for e in g.ep["escenas"]]
    for k in claves:
        if k and len(k.split()) <= 3 and plano(k) != plano(g.tema) and not re.search("vídeo|canal", k, re.I):
            k = simbolos(k)
            out += [{"plantilla": "terminal", "texto": k, "sub": g.tema, "icono": "terminal"}]
            if TENSION.search(k):
                out += [{"plantilla": "alerta", "texto": k, "sub": g.tema, "icono": "alerta"}]
    out.append({"plantilla": "alerta", "texto": "¿Merece la pena?", "sub": g.tema, "icono": "alerta"})
    return out


def pedir_ollama(g: Guion, datos: dict, modelo_t: Modelo) -> dict:
    """Candidatos con un LLM local. Si Ollama no está, se sigue sin él (0 $)."""
    host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
    host = host if host.startswith("http") else "http://" + host
    try:
        with urllib.request.urlopen(host + "/api/tags", timeout=2) as r:
            inst = [m["name"] for m in json.load(r).get("models", [])]
        modelo = os.environ.get("OLLAMA_MODEL") or (inst[0] if inst else None)
        if not modelo:
            return {}
        top = sorted(datos.get("corpus", []), key=lambda v: -v["x"])[:12]
        fx = [e["rasgo"] for e in modelo_t.efectos() if e["claro"] and e["efecto_pct"] > 0]
        prompt = (f"Canal Dev Al Grano: español directo, sin relleno ni saludos. Tema: {g.tema}.\nGUION:\n{g.texto}\n\n"
                  "Títulos que han rendido por encima de la media en canales parecidos (inspírate en la estructura, "
                  "no los copies):\n" + "\n".join("- " + v["titulo"] for v in top) +
                  (f"\nRasgos que funcionan: {', '.join(fx)}.\n" if fx else "\n") +
                  "Devuelve JSON {\"titulos\": [10 títulos de menos de 60 caracteres con el tema al principio], "
                  "\"miniaturas\": [5 objetos {\"plantilla\": \"cifra|alerta|terminal\", \"texto\": máximo 3 palabras que "
                  "NO repitan el título, \"sub\": máximo 4 palabras, \"icono\": \"alerta|dinero|terminal|rayo|candado\"}]}. "
                  "Usa solo datos y cifras del guion. Sin emojis.")
        body = json.dumps({"model": modelo, "prompt": prompt, "stream": False, "format": "json"}).encode()
        req = urllib.request.Request(host + "/api/generate", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            d = json.loads(json.load(r)["response"])
        log(f"[paquete] candidatos de Ollama ({modelo})")
        return {"titulos": [t for t in d.get("titulos", []) if isinstance(t, str)],
                "miniaturas": [m for m in d.get("miniaturas", []) if isinstance(m, dict)]}
    except Exception as e:  # noqa: BLE001
        log(f"[paquete] sin Ollama ({str(e)[:60]}): se usan los candidatos del guion")
        return {}


def puntuar_titulo(t: str, g: Guion, sug: list[str], modelo: Modelo) -> dict:
    p, pos = {}, plano(t).find(plano(g.tema))
    p["tema visible"] = 30 if 0 <= pos <= 25 else 15 if pos >= 0 else 0
    p["se lee entero en móvil"] = 25 if len(t) <= 55 else 15 if len(t) <= 65 else 0
    p["tensión (cifra, dinero, aviso, pregunta)"] = min(30, 15 * len({m.lower() for m in TENSION.findall(t) and
                                                                     [x.group(0) for x in TENSION.finditer(t)]}))
    extra = {w for s in sug for w in palabras(s)} - VACIAS - set(palabras(g.tema)) - {"vs"}
    p["usa palabras que la gente busca"] = 15 if extra & set(palabras(t)) else 0
    if len(re.findall(r"\b[A-ZÁÉÍÓÚÑ]{5,}\b", t)) > 1 or re.search(r"[!?]{2,}", t):
        p["gritón"] = -20
    reglas = max(0, min(100, sum(p.values())))
    d = modelo.percentil(rasgos_titulo(t))
    w = modelo.peso
    return {"titulo": t, "nota": round((1 - w) * reglas + w * d, 1), "reglas": reglas,
            "datos": round(d) if modelo.ok else None, "detalle": p}


def casi_igual(a: str, b: str) -> bool:
    A, B = set(palabras(a)) - VACIAS, set(palabras(b)) - VACIAS
    return bool(A and B) and len(A & B) / len(A | B) > .7


# ----------------------------------------------------------------------------- 4. miniaturas

def rgb_contraste(a: str, b: str) -> float:
    def lum(h):
        v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
        return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def validar_mini(m: dict, g: Guion) -> str | None:
    t = str(m.get("texto", "")).strip()
    todo = " ".join(str(m.get(k, "")) for k in ("texto", "sub", "contra"))
    if m.get("plantilla") not in ("cifra", "alerta", "terminal", "versus"):
        return "plantilla desconocida"
    if m["plantilla"] == "versus" and not m.get("contra"):
        return "versus sin «contra»"
    if not t or len(t.split()) > 4 or len(t) > 24:
        return "texto principal: máximo 4 palabras y 24 caracteres"
    if len(str(m.get("sub", ""))) > 32:
        return "sub: máximo 32 caracteres"
    if cifras(todo) - g.cifras:
        return "cifra que no está en el guion"
    if "$" in todo + g.texto and "€" in todo + g.texto:
        return "mezcla $ y €"
    if re.search(RASGOS_TITULO["emoji"], todo):
        return "emoji"
    if m.get("imagen") and not (ROOT / m["imagen"]).is_file():
        return f"no existe la imagen {m['imagen']}"
    return None


def render_minis(specs: list[dict], formato: str, modelo: Modelo) -> list[dict]:
    from playwright.sync_api import sync_playwright

    from render_video import lanzar_chromium
    w, h = (1080, 1920) if formato == "short" else (1280, 720)
    out = []
    with sync_playwright() as pw:
        nav = lanzar_chromium(pw)
        pag = nav.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        pag.goto(HTML.as_uri())
        # sin esto, la primera miniatura se mide con la fuente de reserva
        pag.evaluate("Promise.all(['900 20px Inter','800 20px Inter','800 20px JB'].map(f=>document.fonts.load(f)))")
        for s in specs:
            uri = None
            if s.get("imagen"):
                with Image.open(ROOT / s["imagen"]) as orig:
                    buf = io.BytesIO()
                    orig.convert("RGBA").save(buf, "PNG")
                uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
            for tono in ("noche", "claro", "impacto"):
                qa = pag.evaluate("([d,w,h]) => window.pintar(d,w,h)", [{**s, "imagen": uri, "tono": tono}, w, h])
                if uri:
                    pag.wait_for_function("document.querySelector('#ico img')?.complete ?? true")
                im = Image.open(io.BytesIO(pag.screenshot(type="png"))).convert("RGB")
                fallos = list(qa["problemas"])
                # en el móvil la miniatura se ve a ~168 px de ancho (~150 en vertical)
                esc = (150 if formato == "short" else 168) / w
                if qa["px"] * esc < 11:
                    fallos.append(f"texto principal ilegible en móvil ({qa['px'] * esc:.0f} px)")
                c = rgb_contraste(qa["tinta"], qa["fondo"])
                if c < 4.5:
                    fallos.append(f"contraste {c:.1f} < 4.5")
                legible = min(100, qa["px"] * esc / 26 * 100)
                reglas = .6 * legible + .4 * min(100, c / 12 * 100)
                f = rasgos_imagen(im)
                d, peso = modelo.percentil(f), modelo.peso
                out.append({**s, "tono": tono, "lienzo": im, "fallos": fallos, "px_movil": round(qa["px"] * esc, 1),
                            "contraste": round(c, 1), "reglas": round(reglas), "datos": round(d) if modelo.ok else None,
                            "nota": round((1 - peso) * reglas + peso * d, 1)})
        nav.close()
    return out


def corpus_imagenes(corpus: list[dict], maximo: int = 400) -> list[dict]:
    paso = max(1, len(corpus) // maximo)

    def una(v):
        try:
            im = Image.open(io.BytesIO(bajar(f"https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg", True)))
            return {**v, "f": rasgos_imagen(im)}
        except Exception:  # noqa: BLE001
            return None
    with ThreadPoolExecutor(8) as ex:
        return [x for x in ex.map(una, corpus[::paso]) if x]


def estanteria(minis: list[dict], titulo: str, comp: list[dict], destino: Path) -> None:
    """Tus 3 miniaturas mezcladas con la competencia real, a tamaño de móvil (x2)."""
    def fuente(n, t):
        return ImageFont.truetype(str(ROOT / "public/fonts" / n), t)
    vert = minis[0]["lienzo"].height > minis[0]["lienzo"].width
    cw, ch = (300, 533) if vert else (336, 189)
    celdas = [(m["lienzo"], f"TUYA {l} · {titulo}", True) for l, m in zip("ABC", minis)]
    rivales = []
    for v in comp if not vert else []:
        try:
            rivales.append((Image.open(io.BytesIO(bajar(f"https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg", True))),
                            v["titulo"], False))
        except Exception:  # noqa: BLE001
            continue
    orden, riv = [], rivales[:6]
    for c in celdas:                                     # una tuya y dos rivales por fila
        orden += [c] + riv[:2]
        riv = riv[2:]
    filas = -(-len(orden) // 3)
    lienzo = Image.new("RGB", (3 * (cw + 24) + 24, filas * (ch + 84) + 24), "#FFFFFF")
    d = ImageDraw.Draw(lienzo)
    for i, (im, t, mia) in enumerate(orden):
        x, y = 24 + i % 3 * (cw + 24), 24 + i // 3 * (ch + 84)
        lienzo.paste(im.convert("RGB").resize((cw, ch), Image.LANCZOS), (x, y))
        f, lineas, l = fuente("Inter-Bold.otf" if mia else "Inter-SemiBold.otf", 17), [], ""
        for p in t.split():
            if d.textlength(f"{l} {p}".strip(), f) > cw:
                lineas.append(l); l = p
            else:
                l = f"{l} {p}".strip()
        for k, s in enumerate((lineas + [l])[:2]):
            d.text((x, y + ch + 10 + k * 24), s, fill="#0F172A" if mia else "#475569", font=f)
    lienzo.save(destino)


# ----------------------------------------------------------------------------- 5. descripción y tags

def capitulos(build: Path, g: Guion) -> list[str]:
    """Solo en largos y con tiempos reales de timeline.json (mín. 3 capítulos de ≥10 s, empezando en 0:00)."""
    f = build / "timeline.json"
    if g.formato == "short" or not f.is_file():
        return []
    inicio: dict[int, float] = {}
    for c in json.loads(f.read_text(encoding="utf-8"))["captions"]:
        inicio.setdefault(c["scene"], c["start"])
    escenas, out, ult = g.ep["escenas"], [], -99.0
    manual = any("capitulo" in e for e in escenas)       # «capitulo» en la escena manda; si no, la clave cada 45 s
    for i, e in enumerate(escenas):
        nombre, ini = e.get("capitulo" if manual else "clave"), inicio.get(i, 0.0) if i else 0.0
        if nombre and ini - ult >= (10 if manual else 45):
            out.append(f"{int(ini // 60)}:{int(ini % 60):02d} {nombre[:1].upper() + nombre[1:]}")
            ult = ini
    return out if len(out) >= 3 and out[0].startswith("0:00") else []


def partido_tema(t: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", t)


def hacer_tags(g: Guion, sug: list[str]) -> list[str]:
    """Solo etiquetas que el vídeo cumple: todas sus palabras están en el guion o son genéricas."""
    util = g.vocab | GENERICAS | VACIAS
    base = [g.tema] + list(g.extra.get("tags", []))
    partido = partido_tema(g.tema)                       # «Open Claw»: las erratas son para lo que sirven los tags
    base += [partido.lower()] if partido != g.tema else []
    base += [s for s in sug if set(palabras(s)) <= util]
    claves = [t for t in g.terminos if plano(t) != plano(g.tema) and plano(g.texto).count(plano(t)) >= 1]
    base += [f"{g.tema} español"] + claves + ["Dev Al Grano"]
    out, total = [], 0
    for t in base:
        t = re.sub(r"[<>,\"]", "", t).strip()
        coste = len(t) + (2 if " " in t else 0) + 1      # YouTube cuenta comillas y comas: máx. 500
        if t and plano(t) not in {plano(x) for x in out} and total + coste <= 480 and len(out) < 15:
            out.append(t); total += coste
    return out


def hacer_descripcion(g: Guion, titulo: str, tags: list[str], caps: list[str]) -> str:
    gancho = g.extra.get("descripcion")
    if not gancho:
        gancho = ""
        for f in g.frases:                               # lo primero que se ve: ~150 caracteres
            if gancho and len(gancho) + len(f) > 260:
                break
            gancho = f"{gancho} {f}".strip()
    if plano(g.tema) not in plano(gancho[:150]):
        gancho = f"{g.tema}: {gancho[:1].lower() + gancho[1:]}"
    partes = [gancho]
    if caps:
        partes.append("CAPÍTULOS\n" + "\n".join(caps))
    if g.extra.get("enlaces"):
        partes.append("ENLACES\n" + "\n".join(g.extra["enlaces"]))
    partes.append("Dev Al Grano: software Open Source, IA en local y herramientas CLI. Sin humo.")
    hs = []
    for t in [g.tema] + [x for x in tags if x != g.tema]:
        if "español" in t or (t != g.tema and plano(g.tema) in plano(t)) or plano(t) == plano(partido_tema(g.tema)):
            continue
        h = "#" + re.sub(r"\W", "", t)
        if len(h) > 2 and len(t.split()) <= 3 and plano(h) not in {plano(x) for x in hs} and not h[1:].isdigit():
            hs.append(h)
    partes.append(" ".join(hs[:3]))
    return "\n\n".join(partes)


# ----------------------------------------------------------------------------- salida

def markdown(r: dict) -> str:
    L = [f"# Paquete de YouTube — {r['tema']}", "", f"**QA: {'OK' if r['ok'] else 'FAIL'}**"]
    L += [f"- {x}" for x in r["problemas"]]
    L += ["", "## Título", "```text", r["titulo"], "```", "Para «Probar y comparar»:"]
    L += [f"- {l}: {t['titulo']} (nota {t['nota']})" for l, t in zip("ABC", r["titulos"])]
    L += ["", "## Miniatura", f"Principal: `{r['miniaturas'][0]['archivo']}`" if r["miniaturas"] else "Ninguna válida"]
    L += [f"- {m['archivo']}: «{m['texto']}» / «{m.get('sub', '')}» · {m['plantilla']}, tono {m['tono']} · nota "
          f"{m['nota']} · {m['px_movil']} px en móvil" for m in r["miniaturas"]]
    if r["formato"] == "short":
        L += ["", "En Shorts la portada es un fotograma: mete la miniatura A en el vídeo y elígela al subirlo."]
    L += ["", "## Descripción", "```text", r["descripcion"], "```", "", "## Tags", "```text", ", ".join(r["tags"]), "```"]
    d = r["datos"]
    L += ["", "## Con qué datos", f"- {d['videos']} vídeos de {d['canales']} canales en español.",
          f"- Modelo de títulos: correlación {d['r_titulo']} en canales no vistos → pesa {d['peso_titulo']:.0%} de la nota.",
          f"- Modelo de miniaturas: correlación {d['r_miniatura']} → pesa {d['peso_miniatura']:.0%}.",
          "- El resto de la nota son reglas de legibilidad y claridad. Ninguna nota garantiza visitas."]
    if d["efectos"]:
        L += ["", "| Rasgo del título | Visitas frente a sin él | Margen 95 % | Vídeos | ¿Claro? |", "|---|---|---|---|---|"]
        L += [f"| {e['rasgo']} | {e['efecto_pct']:+d} % | {e['min_pct']:+d} a {e['max_pct']:+d} % | {e['n']} | "
              f"{'sí' if e['claro'] else 'no'} |" for e in d["efectos"]]
    if d["ejemplos"]:
        L += ["", "Los que más superan a su canal:"]
        L += [f"- x{v['x']} · {v['titulo']} (https://youtu.be/{v['id']})" for v in d["ejemplos"]]
    if r["descartados"]:
        L += ["", "## Descartados"] + [f"- «{a}»: {b}" for a, b in r["descartados"]]
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Miniatura, título, descripción y tags con datos reales de YouTube")
    ap.add_argument("episodio", nargs="?")
    ap.add_argument("--tema")
    ap.add_argument("--guion", help="texto plano del guion, si no hay episodio JSON")
    ap.add_argument("--formato", choices=["short", "largo"])
    ap.add_argument("--canales", type=int, default=90)
    ap.add_argument("--sin-red", action="store_true")
    a = ap.parse_args()
    if a.episodio:
        ep = json.loads(Path(a.episodio).read_text(encoding="utf-8"))
    elif a.guion and a.tema:
        t = Path(a.guion).read_text(encoding="utf-8")
        fr = [x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+", t) if x.strip()]
        ep = {"id": re.sub(r"\W+", "_", plano(a.tema)).strip("_"), "titulo": a.tema, "formato": "largo",
              "escenas": [{"texto": x} for x in fr]}
    else:
        log("Indica un episodio o bien --tema y --guion")
        return 2
    propio = ROOT / "empaquetados" / f"{ep['id']}.json"      # aparte de episodios/: editarlo no relanza el render
    if propio.is_file():
        ep["empaquetado"] = {**(ep.get("empaquetado") or {}), **json.loads(propio.read_text(encoding="utf-8"))}
    if a.formato:
        ep["formato"] = a.formato
    g = Guion(ep, a.tema)
    build = ROOT / "build" / ep["id"]
    sal = build / "paquete"
    sal.mkdir(parents=True, exist_ok=True)
    for viejo in [*sal.glob("miniatura_*.png"), *sal.glob("estanteria.png")]:
        viejo.unlink()
    log(f"[paquete] tema: {g.tema} · formato: {g.formato}")

    datos = {"sugerencias": [], "competencia": [], "corpus": [], "canales": 0} if a.sin_red else \
        recoger(g.tema, g.formato, a.canales)
    corpus = datos["corpus"]
    mt = Modelo([{**v, "f": rasgos_titulo(v["titulo"])} for v in corpus], list(RASGOS_TITULO))
    # las miniaturas de Shorts son fotogramas: no enseñan nada sobre diseño
    mi = Modelo(corpus_imagenes(corpus) if g.formato == "largo" else [], RASGOS_IMG)
    log(f"[paquete] {len(corpus)} vídeos de {datos['canales']} canales · títulos r={mt.r:.2f} · miniaturas r={mi.r:.2f}")

    ia = pedir_ollama(g, datos, mt)
    descartados, cand = [], []
    for t in [*g.extra.get("titulos", []), *ia.get("titulos", []), *titulos_extraidos(g)]:
        t = simbolos(re.sub(r"\s+", " ", t)).strip(" .")
        if any(plano(t) == plano(c["titulo"]) for c in cand):
            continue
        m = motivo_descarte(t, g)
        if m:
            descartados.append((t, m))
        else:
            cand.append(puntuar_titulo(t, g, datos["sugerencias"], mt))
    cand.sort(key=lambda c: -c["nota"])
    titulos = []
    for c in cand:
        if len(titulos) < 3 and not any(casi_igual(c["titulo"], x["titulo"]) for x in titulos):
            titulos.append(c)
    titulo = titulos[0]["titulo"] if titulos else g.titulo

    specs, vistos = [], set()
    for m in [*g.extra.get("miniaturas", []), *ia.get("miniaturas", []), *minis_extraidas(g)]:
        m = {**m, "texto": str(m.get("texto", "")).strip()}
        if m["texto"].islower() and not re.match(r"\d", m["texto"]):
            m["texto"] = m["texto"][:1].upper() + m["texto"][1:]
        k = (m.get("plantilla"), plano(m["texto"]))
        mot = validar_mini(m, g)
        if mot:
            descartados.append((f"miniatura {m.get('texto')}", mot))
        elif k not in vistos and len(specs) < 14:
            vistos.add(k)
            specs.append(m)
    pint = render_minis(specs, g.formato, mi)
    propias = {(m.get("plantilla"), m.get("texto")) for m in g.extra.get("miniaturas", [])}
    for p in pint:
        p["nota"] = round(.8 * p["nota"] + (10 if (p["plantilla"], p["texto"]) in propias else 0)
                          + (10 if TENSION.search(p["texto"]) else 0), 1)
    buenas = sorted((p for p in pint if not p["fallos"]), key=lambda p: -p["nota"])
    # título y miniatura se eligen juntos: si dicen lo mismo, se pierde la mitad del mensaje
    def choque(t: dict, p: dict) -> int:
        rep = (set(palabras(p["texto"])) - VACIAS) & set(palabras(t["titulo"]))
        return 0 if not rep else 12 if all(re.match(r"\d", x) for x in rep) else 25
    if titulos and buenas:
        mejor = max(((t, p) for t in titulos for p in buenas), key=lambda c: c[0]["nota"] + c[1]["nota"] - choque(*c))
        titulos = [mejor[0]] + [t for t in titulos if t is not mejor[0]]
        titulo = mejor[0]["titulo"]
        buenas = [mejor[1]] + sorted((p for p in buenas if p is not mejor[1]),
                                     key=lambda p: choque(mejor[0], p) - p["nota"])
    eleg = []
    def otro(p, e):
        return plano(p["texto"]) != plano(e["texto"])
    for regla in (lambda p, e: otro(p, e) and p["plantilla"] != e["plantilla"] and p["tono"] != e["tono"],
                  lambda p, e: otro(p, e) and p["tono"] != e["tono"],
                  lambda p, e: p["tono"] != e["tono"]):
        for p in buenas:
            if len(eleg) < 3 and p not in eleg and all(regla(p, e) for e in eleg):
                eleg.append(p)
    for l, p in zip("ABC", eleg):
        p["archivo"] = f"miniatura_{l}.png"
        p["lienzo"].save(sal / p["archivo"], optimize=True)
    if eleg:
        estanteria(eleg, titulo, datos["competencia"], sal / "estanteria.png")

    tags = hacer_tags(g, datos["sugerencias"])
    desc = hacer_descripcion(g, titulo, tags, capitulos(build, g))

    prob = []
    if len(titulos) < 3:
        prob.append(f"solo {len(titulos)} títulos válidos distintos (hacen falta 3)")
    if len(eleg) < 3:
        prob.append(f"solo {len(eleg)} miniaturas pasan el QA (hacen falta 3)")
    prob += [f"{p['archivo']} pesa más de 2 MB" for p in eleg if (sal / p["archivo"]).stat().st_size > 2_000_000]
    if len(desc) > 5000 or re.search("[<>]", desc):
        prob.append("descripción: más de 5000 caracteres o contiene < >")
    if "$" in desc + titulo and "€" in desc + titulo:
        prob.append("mezcla $ y €")
    if not a.sin_red and not mt.ok:
        prob.append("YouTube no ha dado datos suficientes: títulos puntuados solo con reglas")
    r = {"id": ep["id"], "tema": g.tema, "formato": g.formato, "ok": not prob, "problemas": prob, "titulo": titulo,
         "titulos": titulos, "descripcion": desc, "tags": tags,
         "miniaturas": [{k: v for k, v in p.items() if k not in ("lienzo", "fallos")} for p in eleg],
         "datos": {"videos": len(corpus), "canales": datos["canales"], "sugerencias": datos["sugerencias"],
                   "r_titulo": round(mt.r, 2), "peso_titulo": mt.peso, "r_miniatura": round(mi.r, 2),
                   "peso_miniatura": mi.peso, "efectos": mt.efectos(),
                   "ejemplos": sorted(corpus, key=lambda v: -v["x"])[:8]},
         "descartados": descartados, "todos_los_titulos": cand}
    (sal / "paquete.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    (sal / "PAQUETE.md").write_text(markdown(r), encoding="utf-8")
    print(f"Título: {titulo}\nMiniatura: {sal / 'miniatura_A.png'}\nTags: {', '.join(tags)}\n"
          f"Todo en: {sal / 'PAQUETE.md'}\nQA: {'OK' if r['ok'] else 'FAIL'}")
    for p in prob:
        print(f"  - {p}")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
