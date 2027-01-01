"""Datos públicos de YouTube, sin clave ni API de pago. Si YouTube bloquea, se sigue sin ese dato."""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
import statistics
import time
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

from .texto import GENERICAS, VACIAS, contenido, log, palabras, parecido, plano, raiz

CACHE = Path.home() / ".cache" / "empaquetador-youtube"
CACHE_H = 72
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
PAIS = {"es": "ES", "en": "US"}


def limpiar() -> None:
    """Borra páginas caducadas: el disco de claude.ai es pequeño."""
    for f in CACHE.glob("*") if CACHE.is_dir() else []:
        if re.fullmatch(r"[0-9a-f]{40}", f.name) and time.time() - f.stat().st_mtime > CACHE_H * 3600:
            f.unlink(missing_ok=True)


def bajar(url: str, idioma: str = "es", binario: bool = False):
    f = CACHE / hashlib.sha1(f"{idioma}|{url}".encode()).hexdigest()
    if f.is_file() and time.time() - f.stat().st_mtime < CACHE_H * 3600:
        d = f.read_bytes()
        d = gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d
    else:
        # Accept-Language manda: sin él, YouTube traduce los títulos y el análisis sale falseado
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": f"{idioma}-{PAIS[idioma]},{idioma}"})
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
        f.write_bytes(d if binario else gzip.compress(d, 1))      # cada página pesa 1-2 MB
    return d if binario else d.decode("utf-8", "ignore")


def datos(url: str, idioma: str) -> dict:
    for i in range(3):
        m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});\s*</script>", bajar(url, idioma), re.S)
        if m:
            break
        (CACHE / hashlib.sha1(f"{idioma}|{url}".encode()).hexdigest()).unlink(missing_ok=True)   # a veces llega una página a medias
        time.sleep(1 + 2 * i)
    if not m:
        raise ValueError("YouTube no ha devuelto datos (bloqueo o cambio de formato)")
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
    s = (s or "").replace("\xa0", " ")
    m = re.search(r"(\d[\d.,]*)\s*(mil\b|thousand|millones|millón|million|m\b|k\b|b\b)?[^\d]*?(visualizaci|visitas|vistas|views?)",
                  s, re.I)
    if not m:
        return None
    n, u = m.group(1), (m.group(2) or "").lower()
    if not u:
        return int(re.sub(r"\D", "", n))
    n = n.replace(",", "") if m.group(3).lower().startswith("view") else n.replace(".", "").replace(",", ".")
    return int(float(n) * (1e3 if u in ("mil", "k", "thousand") else 1e9 if u == "b" else 1e6))


def antiguedad(s: str) -> float | None:
    s = plano(s)
    m = re.search(r"hace\s+(\d+)\s*(segundo|minuto|min|hora|h|dia|semana|sem|mes|ano|d|a|m)", s) or \
        re.search(r"(\d+)\s*(second|minute|min|hour|h|day|d|week|w|month|mo|year|y)\w*\s+ago", s)
    if not m:
        return None
    dias = {"semana": 7, "sem": 7, "week": 7, "w": 7, "mes": 30, "m": 30, "month": 30, "mo": 30, "ano": 365, "a": 365,
            "year": 365, "y": 365, "dia": 1, "day": 1, "d": 1}
    return int(m.group(1)) * dias.get(m.group(2), 0.02)


def _t(o) -> str:
    return (o or {}).get("simpleText") or "".join(r.get("text", "") for r in (o or {}).get("runs", []))


def sugerencias(q: str, idioma: str) -> list[str]:
    u = f"https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl={idioma}&gl={PAIS[idioma]}&oe=utf-8&q="
    try:
        return list(json.loads(bajar(u + urllib.parse.quote(q), idioma))[1])
    except Exception:  # noqa: BLE001
        return []


def _short(s: dict) -> dict | None:
    o = s.get("overlayMetadata", {})
    t = o.get("primaryText", {}).get("content", "")
    n = visitas(" ".join(x for x in nodos(o, "content") if isinstance(x, str) and x != t)) or visitas(s.get("accessibilityText", ""))
    vid = s.get("entityId", "").split("item-")[-1]
    return {"id": vid, "titulo": t, "vistas": n, "dias": None, "short": True} if t and n and not t.endswith("...") else None


def _minutos(l: dict) -> float | None:
    """Duración en minutos, leída de la etiqueta de la miniatura."""
    for b in nodos(l.get("contentImage", {}), "thumbnailBadgeViewModel"):
        if re.fullmatch(r"(\d+:)?\d{1,2}:\d\d", b.get("text", "")):
            s = 0
            for x in b["text"].split(":"):
                s = s * 60 + int(x)
            return round(s / 60, 1)
    return None


ESTE_MES = "&sp=CAMSBAgEEAE%253D"                          # filtro del propio YouTube: vídeos de este mes, por visitas


def buscar(q: str, idioma: str, corto: bool = False, filtro: str = "") -> list[dict]:
    d = datos(f"https://www.youtube.com/results?hl={idioma}&gl={PAIS[idioma]}&search_query=" + urllib.parse.quote_plus(q) + filtro, idioma)
    out = []
    for v in nodos(d, "videoRenderer"):
        try:
            c = v["ownerText"]["runs"][0]
            out.append({"id": v["videoId"], "titulo": _t(v["title"]), "canal": c["text"],
                        "canal_id": c["navigationEndpoint"]["browseEndpoint"]["browseId"], "short": False,
                        "vistas": visitas(_t(v.get("viewCountText"))) or 0, "dias": antiguedad(_t(v.get("publishedTimeText")))})
        except (KeyError, IndexError):
            continue
    if corto:
        out += [x for x in map(_short, nodos(d, "shortsLockupViewModel")) if x]
    return out


def videos_canal(ruta: str, corto: bool, idioma: str, minimo: int = 8) -> list[dict]:
    """Últimos ~30 vídeos con su multiplicador: visitas / mediana del propio canal."""
    d = datos(f"https://www.youtube.com/{ruta}/{'shorts' if corto else 'videos'}?hl={idioma}&gl={PAIS[idioma]}", idioma)
    nombre = next(nodos(d, "channelMetadataRenderer"), {})
    vs = []
    if corto:
        vs = [x for x in map(_short, nodos(d, "shortsLockupViewModel")) if x][3:]      # los recién subidos aún no cuentan
    else:
        for l in nodos(d, "lockupViewModel"):
            m = l.get("metadata", {}).get("lockupMetadataViewModel")
            if not m:
                continue
            p = [x.get("accessibilityLabel") or x.get("text", {}).get("content", "")
                 for ps in nodos(m.get("metadata", {}), "metadataParts") for x in ps]
            n = next((x for x in map(visitas, p) if x), None)
            a = next((x for x in map(antiguedad, p) if x is not None), None)
            if n and a is not None and a <= 1100:
                vs.append({"id": l["contentId"], "titulo": m["title"]["content"], "vistas": n, "dias": a, "short": False, "min": _minutos(l)})
    hechos = [v["vistas"] for v in vs if v["dias"] is None or v["dias"] >= 7]   # lo de esta semana aún está creciendo
    if len(hechos) < minimo:
        return []
    med = statistics.median(hechos)
    return [{**v, "canal_id": nombre.get("externalId", ruta), "canal": nombre.get("title", ruta), "mediana": int(med),
             "x": round(v["vistas"] / max(med, 1), 2), "orden": i} for i, v in enumerate(vs)]


def ficha(canal_id: str, idioma: str) -> dict:
    """Fecha de alta, país y suscriptores públicos de un canal."""
    d = datos(f"https://www.youtube.com/channel/{canal_id}/about?hl=en&gl={PAIS[idioma]}", "en")
    a = next(nodos(d, "aboutChannelViewModel"), {})
    m = re.search(r"([A-Z][a-z]{2}) (\d{1,2}), (\d{4})", json.dumps(a.get("joinedDateText", "")))
    alta = time.mktime(time.strptime(" ".join(m.groups()), "%b %d %Y")) if m else None
    n = re.search(r"([\d.,]+)\s*([KMB]?)", a.get("subscriberCountText", "") if isinstance(a.get("subscriberCountText"), str) else "")
    subs = int(float(n.group(1).replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[n.group(2)]) if n else None
    return {"meses": round((time.time() - alta) / 2629800, 1) if alta else None, "pais": a.get("country"), "subs": subs}


def titulo_original(vid: str) -> str | None:
    """El título tal como lo escribió el autor: delata los canales extranjeros traducidos o doblados."""
    try:
        return json.loads(bajar(f"https://www.youtube.com/oembed?url=https://youtu.be/{vid}&format=json", "en"))["title"]
    except Exception:  # noqa: BLE001
        return None


def miniatura(v: dict) -> Image.Image | None:
    for n in (["oardefault", "hqdefault"] if v.get("short") else ["mqdefault"]):
        try:
            return Image.open(io.BytesIO(bajar(f"https://i.ytimg.com/vi/{v['id']}/{n}.jpg", binario=True))).convert("RGB")
        except Exception:  # noqa: BLE001
            continue
    return None


def adivina_idioma(t: str) -> str:
    return "en" if t and _idioma_ok([t], "en") else "es"


def nicho_auto(semillas: list[str], resultados: list[dict]) -> list[str]:
    """Sin nicho indicado: el tema más los títulos que mejor funcionan en esas búsquedas."""
    mejores = sorted((v for v in resultados if not v["short"]), key=lambda v: -v["vistas"] / max(v["dias"] or 365, 1))
    return semillas[:4] + [" ".join(v["titulo"].split()[:8]) for v in mejores[:4]]


RARO = re.compile(r"[ãõ]|ção|\b(?:não|você|uma|sua|ao|com|tenho|meu)\b|[\u0400-\u04ff\u0600-\u06ff\u0900-\u097f]{3}")   # portugués, ruso, árabe, hindi
LUGARES = {   # palabras que delatan para qué país es un vídeo
    "ES": "españa español española dgt imserso",
    "MX": "méxico mexicano mexicanos mexicana imss issste infonavit sheinbaum amlo afore cdmx",
    "CO": "colombia colombiano colombianos colpensiones petro bogotá",
    "AR": "argentina argentino argentinos anses milei pami",
    "PE": "perú peruano peruanos onp lima",
    "CL": "chile chileno chilenos boric kast",
    "EC": "ecuador ecuatoriano iess", "VE": "venezuela venezolano ivss maduro", "CR": "rop fcl ccss", "US": "uscis eeuu medicare medicaid roth 401k ssdi", "GB": "hmrc britain nhs"}


def de_fuera(pais: str | None, excluir: list[str]) -> re.Pattern | None:
    """Patrón con lo que delata a otro país, más lo que se pida excluir."""
    ws = [w for p, t in LUGARES.items() if pais and p != pais for w in t.split()] + excluir
    return re.compile(r"\b(" + "|".join(sorted({re.escape(plano(w)) for w in ws}, key=len, reverse=True)) + r")\b") if ws else None


def quitar(vs: list[dict], pat: re.Pattern | None) -> list[dict]:
    """Fuera los vídeos de otro país y, si son 1 de cada 5 en un canal, el canal entero."""
    if not pat:
        return vs
    malos = [bool(pat.search(plano(v["titulo"]))) for v in vs]
    return [] if vs and sum(malos) >= .2 * len(vs) and len(vs) >= 8 else [v for v, m in zip(vs, malos) if not m]


def _idioma_ok(ts: list[str], idioma: str) -> bool:
    t = " ".join(ts).lower()
    if len(RARO.findall(t)) >= max(1, len(ts) * .25):
        return False                                        # portugués y ruso
    es = len(re.findall(r"\b(el|la|los|las|de|que|con|para|una|en|tu|cómo|y|por)\b", t))
    en = len(re.findall(r"\b(the|with|for|your|how|to|and|of|is|why)\b", t))
    a, b = (es, en) if idioma == "es" else (en, es)
    return a > 2 * b and a >= len(ts) * .4


# ----------------------------------------------------------------------------- qué busca la gente

def busquedas(semillas: list[str], vocab: set[str], idioma: str, corto: bool) -> tuple[list[dict], list[dict], list[dict]]:
    """Frases que la gente escribe de verdad en el buscador, con lo que rinde cada una.

    YouTube no publica volúmenes de búsqueda. Se estima con señales públicas: que el buscador la autocomplete
    y su posición, las visitas diarias de los vídeos que salen y cuántos ya llevan la frase en el título.
    Devuelve (frases, resultados, no_cubiertas)."""
    tema = semillas[0]
    pref = ["", " "] + [f" {c}" for c in "abcdefghilmnopqrstuv"]
    dentro = ["cómo", "qué es", "por qué"] if idioma == "es" else ["how to", "what is", "why"]
    preg = [tema + p for p in pref] + [f"{p} {tema}" for p in dentro] + semillas[1:]
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda q: sugerencias(q, idioma), preg))
    punt: Counter = Counter()
    nucleo = [contenido(s) for s in semillas]
    for q, ss in zip(preg, res):
        for i, s in enumerate(ss):
            if any(n and len(n & contenido(s)) >= max(1, len(n) * .5) for n in nucleo):
                punt[s] += (3 if q == tema or q in semillas else 1) * (10 - min(i, 9)) / 10
    for s in semillas:
        punt[plano(s) if plano(s) in punt else s.lower()] += .5
    ok, fuera = [], []
    permit = vocab | {raiz(x) for x in GENERICAS}
    for s, p in punt.most_common(80):
        c = contenido(s)
        if not c or not (set(palabras(s)) - VACIAS):
            continue
        (ok if len(c & permit) / len(c) >= .99 else fuera).append((s, p))
    vistos, frases = [], []
    for s, p in ok:                                         # «las meninas» y «meninas las» son la misma búsqueda
        if contenido(s) not in vistos:
            vistos.append(contenido(s)); frases.append((s, p))
    frases = frases[:14]

    def medir(sp):
        try:
            return buscar(sp[0], idioma, corto)
        except Exception as e:  # noqa: BLE001
            log(f"[youtube] «{sp[0]}»: {str(e)[:70]}")
            return []
    with ThreadPoolExecutor(3) as ex:
        rs = list(ex.map(medir, frases))
    out, todos = [], {}
    for (s, p), r in zip(frases, rs):
        for v in r:
            todos.setdefault(v["id"], {**v, "frase": s})
        top = [v for v in r if not v["short"]][:10]
        vd = [v["vistas"] / max(v["dias"], 1) for v in top if v["dias"]]
        if not vd:
            continue
        c = contenido(s)
        out.append({"frase": s, "autocompletado": round(p, 1), "visitas_dia": round(statistics.median(vd), 1),
                    "la_llevan": round(sum(c <= contenido(v["titulo"]) for v in top) / len(top), 2),
                    "antiguedad_dias": round(statistics.median(v["dias"] for v in top if v["dias"]))})
    if out:                                                 # nota 0-100: demanda 50, interés en buscador 30, hueco 20
        import math
        md, mp = max(math.log1p(o["visitas_dia"]) for o in out), max(o["autocompletado"] for o in out)
        for o in out:
            o["nota"] = round(50 * math.log1p(o["visitas_dia"]) / max(md, .01) + 30 * o["autocompletado"] / mp
                              + 20 * (1 - o["la_llevan"]))
            if not contenido(tema) <= contenido(o["frase"]):   # lo de alrededor interesa menos que el tema
                o["nota"] = round(o["nota"] * .6)
    fuera.sort(key=lambda s: (not contenido(tema) <= contenido(s[0]), -s[1]))
    return sorted(out, key=lambda o: -o["nota"]), list(todos.values()), [{"frase": s} for s, _ in fuera[:12]]


# ----------------------------------------------------------------------------- competidores y muestra

def afinidades(lotes: list[list[dict]], temas: list[str]) -> list[float] | None:
    """Parecido de significado entre lo que publica cada canal y tu nicho (0-1). None si no hay modelo."""
    import numpy as np

    from .modelo import Incrustador
    inc, plan = Incrustador("texto"), [v["titulo"] for l in lotes for v in l]
    if not plan:
        return []
    E, T = inc(list(dict.fromkeys(plan))), inc(temas)
    if E is None or T is None:
        return None
    pos = {t: i for i, t in enumerate(dict.fromkeys(plan))}
    norm = lambda M: M / (np.linalg.norm(M, axis=-1, keepdims=True) + 1e-9)  # noqa: E731
    T = norm(T)
    return [float(np.sort(norm(E[[pos[v["titulo"]] for v in l]]) @ T.T, axis=1)[:, -2:].mean()) if l else 0.0 for l in lotes]


def competencia(conf: dict, resultados: list[dict], idioma: str, corto: bool, maximo: int = 75, pat: re.Pattern | None = None) -> dict:
    def una(q):
        try:
            return buscar(q, idioma)
        except Exception as e:  # noqa: BLE001
            log(f"[youtube] nicho «{q}»: {str(e)[:70]}")
            return []
    base = conf.get("nicho", [])
    with ThreadPoolExecutor(3) as ex:                       # cada consulta del nicho, más lo que el buscador sugiere de ella
        mas = [s for ss in ex.map(lambda q: sugerencias(q, idioma)[1:3], base) for s in ss]
        nicho = [v for r in ex.map(una, list(dict.fromkeys(base + mas))) for v in r]
    veces: Counter = Counter()
    for v in resultados:
        if v.get("canal_id"):
            veces[v["canal_id"]] += 2
    for v in nicho:
        veces[v["canal_id"]] += 1
    fijos = conf.get("competidores", [])
    rutas = fijos + [f"channel/{c}" for c, _ in veces.most_common(maximo)]
    cuenta = Counter(w for v in resultados + nicho for w in contenido(v["titulo"]))
    tema = {w for w, n in cuenta.items() if n >= 3 and len(w) > 2 and w not in GENERICAS}
    tema |= {w for q in conf.get("nicho", []) for w in contenido(q)}

    def uno(r):
        try:
            return videos_canal(r, corto, idioma)
        except Exception as e:  # noqa: BLE001
            log(f"[youtube] {r}: {str(e)[:60]}")
            return []
    with ThreadPoolExecutor(4) as ex:
        lotes = list(ex.map(uno, rutas))
    propio = uno(conf["handle"]) if conf.get("handle") else []
    yo = propio[0]["canal_id"] if propio else None
    corpus, rivales, vistos, nuevos = [], [], set(), []
    af = afinidades(lotes, conf["nicho"])
    corte = None
    if af:                                                  # el listón lo pone el propio nicho, no un número fijo
        buenos = sorted((a for a, l in zip(af, lotes) if l), reverse=True)
        corte = .72 * statistics.mean(buenos[:5]) if buenos else 0
    for i, (r, l) in enumerate(zip(rutas, lotes)):
        if not l or l[0]["canal_id"] in vistos or l[0]["canal_id"] == yo:
            continue
        ts = [v["titulo"] for v in l]
        afin = af[i] if af else sum(bool(contenido(t) & tema) for t in ts) / len(ts)
        fijo = r in fijos
        l = l if fijo else quitar(l, pat)
        if not l:
            continue
        if not fijo and (not _idioma_ok(ts, idioma) or afin < (.3 if corte is None else corte) or l[0]["mediana"] < 100):
            continue
        vistos.add(l[0]["canal_id"])
        nuevos += [v for v in l if v["dias"] is not None and v["dias"] < 7]
        l = [v for v in l if v["dias"] is None or v["dias"] >= 7]
        corpus += l
        rivales.append({"canal": l[0]["canal"], "canal_id": l[0]["canal_id"], "mediana": l[0]["mediana"], "fijo": fijo,
                        "apariciones": veces[l[0]["canal_id"]], "afinidad": round(afin, 2),
                        "mejores": [{k: v[k] for k in ("id", "titulo", "vistas", "x", "short")} for v in sorted(l, key=lambda v: -v["x"])[:3]]})
    rivales.sort(key=lambda r: (-r["fijo"], -r["afinidad"] * min(r["apariciones"], 6) ** .5))
    return {"corpus": corpus, "nuevos": nuevos, "rivales": rivales, "propio": sorted(propio, key=lambda v: -v["x"])}


def ganadores(semillas: list[str], resultados: list[dict], corpus: list[dict], corto: bool, n: int = 12) -> list[dict]:
    """Los que han triunfado sobre este tema: visitas totales, ritmo diario y cuánto superan a su canal."""
    x = {v["id"]: v["x"] for v in corpus}
    nucleo = set().union(*(contenido(s) for s in semillas)) - GENERICAS
    c0 = contenido(semillas[0])
    todos = {v["id"]: v for v in corpus + resultados}
    out = []
    for v in todos.values():
        c = contenido(v["titulo"])
        if bool(v.get("short")) != corto or not (c0 & c and len(nucleo & c) >= min(2, len(c0))):
            continue
        if v["vistas"] < 1000:
            continue
        mult = x.get(v["id"])
        out.append({**{k: v.get(k) for k in ("id", "titulo", "canal", "vistas", "dias", "short")}, "x": mult,
                    "fuerza": v["vistas"] ** .5 * min(mult or 1, 20) ** .5})
    out.sort(key=lambda v: -v["fuerza"])
    fin = []
    for v in out:
        if all(parecido(v["titulo"], f["titulo"]) < .95 for f in fin):
            fin.append(v)
    return fin[:n]
