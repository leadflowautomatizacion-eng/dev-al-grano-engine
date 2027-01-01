#!/usr/bin/env python3
"""Cazador de nichos: qué está triunfando AHORA en YouTube en inglés y dónde queda hueco rentable en español.

  python nichos.py explorar                       # barre el mercado inglés: nichos calientes y canales nuevos que lo petan
  python nichos.py descubrir                      # sin lista de temas: canales nuevos de nichos que no conocemos
  python nichos.py comparar nichos.json           # mide cada nicho en inglés y en español: hueco, dinero y veredicto
  python nichos.py comparar --top 10              # lo mismo con los más calientes de la exploración
  python nichos.py idea "título 1" "título 2"     # ¿está ya hecho en español? ¿funcionó?
Salida en ./nichos/: EXPLORACION.md, NICHOS.md, PANEL.html y sus .json. Si se corta, repite el comando: retoma lo ya bajado. Solo datos públicos de YouTube, sin clave ni vidIQ."""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from motor import yt  # noqa: E402
from motor.modelo import Incrustador, spearman  # noqa: E402
from motor.texto import contenido, log  # noqa: E402

yt.CACHE_H = 6                               # «ahora» no puede ser de hace tres días
SALIDA = Path.cwd() / "nichos"
DINERO = json.loads((AQUI / "dinero.json").read_text(encoding="utf-8"))
FORMATOS = json.loads((AQUI / "formatos.json").read_text(encoding="utf-8"))
NUEVO = 12                                   # meses
EXITO = {"en": 100_000, "es": 30_000}        # visitas al mes para decir que un canal nuevo funciona
META_HORAS, META_SUBS = 8000, 1000           # anuncios para canales nuevos desde el 1-feb-2027 (support.google.com/youtube/answer/12843009)
RIESGO = {
    "dinero": "YouTube no monetiza presentadores de IA que se hacen pasar por expertos en finanzas: hace falta persona real o formato documental con fuentes.",
    "salud": "YouTube no monetiza «médicos» o expertos de IA dando consejos de salud: hace falta experto real o formato divulgativo con fuentes.",
    "legal": "YouTube no monetiza expertos de IA interpretando leyes: hace falta abogado real o contar casos, no aconsejar.",
    "anuncios": "Violencia y sucesos pueden quedarse con anuncios limitados.",
    "reutilizado": "Riesgo de «contenido reutilizado» si se apoya en material de otros sin comentario propio de peso.",
    "infantil": "Contenido infantil: anuncios muy limitados.", "": ""}


def n(x) -> str:
    return f"{round(x):,}".replace(",", ".")


def en_paralelo(f, xs, k=5):
    with ThreadPoolExecutor(k) as ex:
        return list(ex.map(f, xs))


def seguro(f, *a, d=None):
    try:
        return f(*a)
    except Exception as e:  # noqa: BLE001
        log(f"[youtube] {str(a[0])[:50]}: {str(e)[:60]}")
        return d


def por_dia(v: dict) -> float:
    return v["vistas"] / max(v["dias"] or 30, 2)


FALLIDAS: set = set()                        # una búsqueda caída no es «no hay demanda»


def del_mes(q: str, idioma: str) -> list[dict]:
    r = seguro(lambda q: yt.buscar(q, idioma, filtro=yt.ESTE_MES), q)
    if r is None:
        FALLIDAS.add(q)
        return []
    return [v for v in r if v["dias"] is not None and v["dias"] <= 45 and v["vistas"] >= 100]


_inc = None


def vect(ts: list[str]) -> np.ndarray | None:
    global _inc
    _inc = _inc or Incrustador("texto")
    E = _inc(ts) if ts else None
    return None if E is None else E / (np.linalg.norm(E, axis=1, keepdims=True) + 1e-9)


def relevantes(titulos: list[str], nicho: dict) -> list[bool]:
    """¿El título va de este nicho? YouTube rellena con lo que tenga cuando no hay nada."""
    if not titulos:
        return []
    ancla = [nicho["nicho"]] + nicho["en"] + nicho["es"]
    T, A = vect(titulos), vect(ancla)
    pal = set().union(*(contenido(x) for x in ancla))
    if T is None or A is None:
        return [bool(contenido(t) & pal) for t in titulos]
    return [bool(s >= .38 or (s >= .28 and contenido(t) & pal)) for t, s in zip(titulos, (T @ A.T).max(1))]


def horas(vs: list[dict]) -> float:
    """Horas vistas estimadas: YouTube no publica la retención, se supone ~4 min de un vídeo de 10 y ~12 de uno de 60."""
    return sum(v["vistas"] * (v.get("min") or 8) ** .6 / 60 for v in vs)


def meses_meta(c: dict, escala: float = 1) -> float | None:
    """Al ritmo que lleva este canal desde que empezó, meses hasta 1.000 suscriptores y 8.000 horas."""
    if not c["meses"] or not c["subs"] or not c["horas"]:
        return None
    return round(max(c["meses"], .5) * max(META_HORAS / (c["horas"] * escala), META_SUBS / (c["subs"] * escala)), 1)


def otro_idioma(ts: list[str], idioma: str) -> bool:
    """Canales de India, Brasil, etc. que salen en la búsqueda: otro público y otro precio de anuncios."""
    return sum(bool(yt.RARO.search(t.lower())) for t in ts) >= max(1, .15 * len(ts)) or not yt._idioma_ok(ts, idioma)


def foco(c: dict, s: dict) -> float:
    r = relevantes(c["titulos"][:12], s)
    return round(sum(r) / len(r), 2)


def traducido(v: dict) -> bool:
    o = yt.titulo_original(v["id"])
    return bool(o) and re.sub(r"\W", "", o.lower())[:18] != re.sub(r"\W", "", v["titulo"].lower())[:18]


def perfil(cid: str, idioma: str) -> dict | None:
    """Canal: edad real de la actividad, visitas del último mes y últimos vídeos."""
    l = seguro(lambda c: yt.videos_canal(f"channel/{c}", False, idioma, 1), cid) or []
    if not l or otro_idioma([v["titulo"] for v in l], idioma):
        return None
    top = max(l, key=lambda v: v["vistas"])
    if traducido(top):                        # canal turco, ruso… que YouTube enseña traducido: no es de este mercado
        return None
    f = seguro(lambda c: yt.ficha(c, idioma), cid, d={}) or {}
    edad = f.get("meses")
    if len(l) < 28:                           # se ven todos sus vídeos: cuenta desde el primero, aunque la cuenta sea vieja
        primero = max(v["dias"] for v in l) / 30.4
        edad = min(edad, primero) if edad is not None else primero
    mes = [v for v in l if v["dias"] <= 31]
    return {"canal_id": cid, "canal": l[0]["canal"], "meses": None if edad is None else round(edad, 1), "subs": f.get("subs"), "pais": f.get("pais"),
            "mediana": l[0]["mediana"], "videos": len(l), "videos_mes": len(mes), "vistas_mes": sum(v["vistas"] for v in mes), "horas": round(horas(l)),
            "minutos": statistics.median([v["min"] for v in l if v.get("min")] or [0]),
            "titulos": [v["titulo"] for v in l],
            "ganadores": [v for v in l if v["x"] >= 2 and v["vistas"] >= 10_000 and v["dias"] <= 120][:6],
            "vids": [[v["min"], v["vistas"]] for v in l if v.get("min") and 7 <= v["dias"] <= 180], "mejores": sorted(l, key=lambda v: -v["vistas"])[:3]}


def triunfa_nuevo(c: dict, idioma: str) -> bool:
    """Canal joven con resultados repetidos; un solo vídeo con visitas enormes y sin suscriptores suele ser publicidad."""
    buenos = sum(v["vistas"] >= EXITO[idioma] / 10 for v in c["mejores"])
    return (c["meses"] is not None and c["meses"] <= NUEVO and c["vistas_mes"] >= EXITO[idioma] and c["videos"] >= 3 and buenos >= 2
            and not (c["subs"] and c["vistas_mes"] > 400 * c["subs"]))


# ----------------------------------------------------------------------------- 1. explorar el mercado inglés

def explorar(a) -> int:
    sem = json.loads(Path(a.semillas).read_text(encoding="utf-8")) if a.semillas else json.loads((AQUI / "semillas.json").read_text(encoding="utf-8"))
    log(f"[explorar] {len(sem)} temáticas en inglés, último mes")
    qs = [(i, q) for i, s in enumerate(sem) for q in s["en"]]
    res = en_paralelo(lambda x: del_mes(x[1], "en"), qs[:6])      # primero unas pocas: sin red, avisa ya
    if any(res):
        res += en_paralelo(lambda x: del_mes(x[1], "en"), qs[6:])
    if not any(res):
        print("YouTube no responde: sin sus datos no hay análisis. Revisa la salida de red.", file=sys.stderr)
        return 2
    grupos = defaultdict(dict)
    for (i, _), r in zip(qs, res):
        grupos[i].update({v["id"]: v for v in r})
    filas, canales = [], {}
    for i, s in enumerate(sem):
        vs = list(grupos[i].values())
        vs = [v for v, ok in zip(vs, relevantes([v["titulo"] for v in vs], s)) if ok]
        top = sorted(vs, key=por_dia, reverse=True)
        filas.append({**s, "videos": len(vs), "vis_dia": statistics.median(map(por_dia, top[:10])) if top else 0, "top": top[:5],
                      "canales": [v["canal_id"] for v in top]})
        for v in vs:
            c = canales.setdefault(v["canal_id"], {"vistas": 0, "nichos": set()})
            c["vistas"] += v["vistas"]
            c["nichos"].add(i)
    # los mejores de cada temática, para que una sola no se lleve todos los turnos
    cola, vistos = [], set()
    for puesto in range(12):
        for f in sorted(filas, key=lambda f: -f["vis_dia"]):
            if puesto < len(f["canales"]) and f["canales"][puesto] not in vistos:
                vistos.add(f["canales"][puesto]); cola.append(f["canales"][puesto])
    log(f"[explorar] revisando la edad de {min(len(cola), a.canales)} canales")
    fichas = dict(zip(cola[:a.canales], en_paralelo(lambda c: seguro(lambda x: yt.ficha(x, "en"), c, d={}) or {}, cola[:a.canales], 6)))
    # jóvenes, más los de pocos suscriptores (cuentas viejas que empiezan de cero)
    cand = [c for c, f in fichas.items() if (f.get("meses") or 99) <= NUEVO or (f.get("subs") or 1e9) <= 30_000]
    nuevos = [p for p in en_paralelo(lambda c: perfil(c, "en"), cand[:110]) if p and triunfa_nuevo(p, "en")]
    for p in nuevos:
        p["nichos"] = [sem[i]["nicho"] for i in canales[p["canal_id"]]["nichos"] if foco(p, sem[i]) >= .4]
    nuevos = [p for p in nuevos if p["nichos"]]
    nuevos.sort(key=lambda p: -p["vistas_mes"] / (p["meses"] + 1) ** .5)
    mx = math.log1p(max(f["vis_dia"] for f in filas))
    for f in filas:
        f["nuevos"] = sum(f["nicho"] in p["nichos"] for p in nuevos)
        f["calor"] = round(50 * math.log1p(f["vis_dia"]) / mx + 50 * min(1, f["nuevos"] / 3))
        del f["canales"]
    filas.sort(key=lambda f: -f["calor"])
    SALIDA.mkdir(exist_ok=True)
    fecha = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    (SALIDA / "exploracion.json").write_text(json.dumps({"fecha": fecha, "nichos": filas, "nuevos": nuevos}, ensure_ascii=False, indent=1), encoding="utf-8")
    L = [f"# Mercado inglés ahora · {fecha}", "", f"{len(sem)} temáticas, {sum(f['videos'] for f in filas)} vídeos del último mes y {len(fichas)} canales revisados.", "",
         f"## Canales de menos de {NUEVO} meses que lo están petando", "La mejor pista: si uno nuevo entra, el nicho está abierto.", ""]
    for p in nuevos[:40]:
        L += [f"- **[{p['canal']}](https://www.youtube.com/channel/{p['canal_id']})** · {p['meses']} meses · {n(p['vistas_mes'])} visitas/mes con {p['videos_mes']} vídeos"
              + (f" · {n(p['subs'])} subs" if p["subs"] else "") + f" · {', '.join(p['nichos'])}"]
        L += [f"  - {ganancias(p, next(f['cat'] for f in filas if f['nicho'] == p['nichos'][0]), .35, None)}"]
        L += [f"  - {n(v['vistas'])} · [{v['titulo']}](https://youtu.be/{v['id']})" for v in p["mejores"]]
    L += ["", "## Temáticas por calor", "", "| Temática | Calor | Visitas/día del top | Canales nuevos con éxito |", "|---|---|---|---|"]
    L += [f"| {f['nicho']} | {f['calor']} | {n(f['vis_dia'])} | {f['nuevos']} |" for f in filas]
    L += ["", "## Lo más visto de cada temática", ""]
    for f in filas[:25]:
        L += [f"**{f['nicho']}**"] + [f"- {n(por_dia(v))}/día · [{v['titulo']}](https://youtu.be/{v['id']}) ({v['canal']})" for v in f["top"][:4]] + [""]
    (SALIDA / "EXPLORACION.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{len(nuevos)} canales nuevos con éxito · temáticas más calientes: {', '.join(f['nicho'] for f in filas[:6])}\n→ {SALIDA / 'EXPLORACION.md'}")
    return 0


# ----------------------------------------------------------------------------- 1b. descubrir nichos fuera de la lista

# Formas de titular, no temas: así sale lo que no se nos ha ocurrido buscar
MOLDES = """the truth about|nobody talks about this|why nobody|the real reason|what happens when|what happened to|the rise and fall of|how it works|
how it's made|explained in 20 minutes|explained in 1 hour|full documentary|documentary 2026|documentary 2027|things you didn't know|you've been doing it wrong|mistakes beginners make|
before you buy|never do this|stop doing this|the dark side of|the secret behind|hidden features|the weirdest|the strangest|the most dangerous|the most expensive|
the cheapest|the forgotten|abandoned|lost for years|banned|every type of|every level of|ranked worst to best|tier list explained|iceberg explained|a day in the life of|
what it's like to be|i tried|i spent 30 days|i built|from scratch|restoration|timelapse|satisfying|comparison|size comparison|vs which is better|
the history of|the science of|the psychology of|the economics of|the engineering of|the insane logistics of|how the world|how ancient people|why old|why modern|
why rich people|why countries|what if|what would happen|could you survive|how to survive|animated story|animated documentary|ai documentary|stickman explained|simply explained|for sleep|
to fall asleep|compilation stories|true stories|caught on camera|confessions of|interview with|old man explains|grandma teaches|expert reacts|reacts to|the end of|
is dying|is changing|just collapsed|nobody wants anymore|signs you|habits of|rules for|lessons from|hacks that work|the best way to|step by step for beginners|hobby nobody knows|
strange jobs|small town|family secrets|village life|tiny house|night shift|underground|world record""".replace("\n", "").split("|")


def descubrir(a) -> int:
    sem = json.loads((AQUI / "semillas.json").read_text(encoding="utf-8"))
    log(f"[descubrir] {len(MOLDES)} formas de titular, sin tema, último mes")
    res = en_paralelo(lambda q: del_mes(q, "en"), MOLDES[:6])
    if any(res):
        res += en_paralelo(lambda q: del_mes(q, "en"), MOLDES[6:])
    if not any(res):
        print("YouTube no responde: sin sus datos no hay análisis. Revisa la salida de red.", file=sys.stderr)
        return 2
    vs = {v["id"]: v for r in res for v in r if v["vistas"] >= 5000}
    cids = list(dict.fromkeys(v["canal_id"] for v in sorted(vs.values(), key=por_dia, reverse=True)))[:a.canales]
    log(f"[descubrir] {len(vs)} vídeos; revisando la edad de {len(cids)} canales")
    fichas = dict(zip(cids, en_paralelo(lambda c: seguro(lambda x: yt.ficha(x, "en"), c, d={}) or {}, cids, 6)))
    cand = [c for c in cids if (fichas[c].get("meses") or 99) <= NUEVO or (fichas[c].get("subs") or 1e9) <= 30_000]
    nuevos = [p for p in en_paralelo(lambda c: perfil(c, "en"), cand[:130]) if p and triunfa_nuevo(p, "en")]
    for p in nuevos:
        f, s = max(((foco(p, s), s["nicho"]) for s in sem), key=lambda x: x[0])
        p["cerca"], p["parecido"] = s, f
    nuevos.sort(key=lambda p: -p["vistas_mes"] / (p["meses"] + 1) ** .5)
    fuera, dentro = [p for p in nuevos if p["parecido"] < .4], [p for p in nuevos if p["parecido"] >= .4]
    SALIDA.mkdir(exist_ok=True)
    fecha = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    (SALIDA / "descubierto.json").write_text(json.dumps({"fecha": fecha, "fuera": fuera, "dentro": dentro}, ensure_ascii=False, indent=1), encoding="utf-8")
    L = [f"# Descubierto fuera de la lista · {fecha}", "", f"{len(MOLDES)} búsquedas sin tema, {len(vs)} vídeos y {len(cids)} canales revisados.", "",
         "## Nichos que no teníamos", "Canales nuevos con éxito que no encajan en ninguna temática conocida. Ponles nombre y mídelos con `comparar`.", ""]
    for p in fuera:
        L += [f"- **[{p['canal']}](https://www.youtube.com/channel/{p['canal_id']})** · {p['meses']} meses · {n(p['vistas_mes'])} visitas/mes con {p['videos_mes']} vídeos"
              + (f" · {n(p['subs'])} subs" if p["subs"] else "") + f" · {p['minutos']:.0f} min"]
        L += [f"  - {n(v['vistas'])} · [{v['titulo']}](https://youtu.be/{v['id']})" for v in p["mejores"]]
    L += [] if fuera else ["Ninguno hoy."]
    L += ["", "## Canales nuevos de temáticas ya conocidas", ""]
    L += [f"- [{p['canal']}](https://www.youtube.com/channel/{p['canal_id']}) · {p['meses']} meses · {n(p['vistas_mes'])} visitas/mes · {p['cerca']}" for p in dentro]
    (SALIDA / "DESCUBIERTO.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{len(fuera)} canales nuevos con éxito fuera de la lista y {len(dentro)} dentro\n→ {SALIDA / 'DESCUBIERTO.md'}")
    return 0


# ----------------------------------------------------------------------------- 2. comparar inglés y español

def medir(s: dict, idioma: str) -> dict:
    vs = {v["id"]: v for r in en_paralelo(lambda q: del_mes(q, idioma), s[idioma], 2) for v in r}
    vs = [v for v, ok in zip(vs.values(), relevantes([v["titulo"] for v in vs.values()], s)) if ok]
    vs.sort(key=por_dia, reverse=True)
    doblados = []
    if idioma == "es":                         # fuera los extranjeros traducidos; se cuentan aparte porque también compiten
        doblados = [v for v, t in zip(vs, en_paralelo(traducido, vs[:24], 6)) if t]
        ids = {v["id"] for v in doblados}
        vs = [v for v in vs[:24] if v["id"] not in ids]
    cids = list(dict.fromkeys(v["canal_id"] for v in vs))[:10]
    cs = []
    for c in en_paralelo(lambda c: perfil(c, idioma), cids, 4):
        if c:
            cs.append({**{k: x for k, x in c.items() if k != "titulos"}, "foco": foco(c, s), "nuevo": triunfa_nuevo(c, idioma)})
    return {"videos": len(vs), "vis_dia": statistics.median(map(por_dia, vs[:10])) if vs else 0, "top": vs[:5], "todos": [{"id": v["id"], "titulo": v["titulo"]} for v in vs[:24]], "canales": cs,
            "doblados": [{k: v[k] for k in ("id", "titulo", "canal", "vistas")} for v in doblados[:5]], "n_doblados": len(doblados)}


def rpm(cat: str, parte_es: float) -> tuple[float, float]:
    lo, hi = DINERO.get(cat, DINERO["otro"])["us"]
    (el, eh), (ll, lh) = DINERO["_paises"]["ES"], DINERO["_paises"]["LATAM"]
    return lo * (parte_es * el + (1 - parte_es) * ll), hi * (parte_es * eh + (1 - parte_es) * lh)


def juzgar(d: dict, parte_es: float, minimo: float, escala: float) -> dict:
    en, es = d["en_m"], d["es_m"]
    nv_en, nv_es = ([c for c in m["canales"] if c["nuevo"] and c["foco"] >= .4] for m in (en, es))
    esp = [c for c in es["canales"] if c["foco"] >= .4 and c["vistas_mes"] >= 10_000]
    # quien toca el tema a medias también compite: cuenta en proporción
    roza = [c for c in es["canales"] if c["foco"] >= .1 and c["vistas_mes"] >= 10_000]
    fuertes = [c for c in roza if c["foco"] >= .25 and c["vistas_mes"] >= 150_000]
    presion = sum(min(1, c["foco"] / .5) * (2.5 if c["vistas_mes"] >= 150_000 else 1) for c in roza)
    demanda = es["vis_dia"] >= 400 or bool(nv_es)
    exito = 50 * min(1, math.log1p(en["vis_dia"] / 300) / math.log1p(100)) + 50 * min(1, len(nv_en) / 2)
    hueco = 100 * (1 - min(1, presion / 15)) * (1 if demanda else .6)
    lo, hi = rpm(d["cat"], parte_es)
    if len(esp) >= 2:
        base, de = statistics.median(c["vistas_mes"] for c in esp), f"lo que hace un canal español del nicho (mediana de {len(esp)})"
    else:
        ref = [c["vistas_mes"] for c in en["canales"] if c["foco"] >= .4]
        base, de = (statistics.median(ref) * escala if ref else 0), "lo que hace uno inglés, rebajado al tamaño del mercado español"
    ing = (base * lo / 1000, base * hi / 1000)
    dinero = 100 * min(1, math.log1p(ing[1] + ing[0]) / math.log1p(3000))
    rentable = (ing[0] + ing[1]) / 2 >= minimo
    # rapidez: canales jóvenes, triunfen o no; si no hay en español, los ingleses rebajados al tamaño de aquí
    jov = lambda m: [c for c in m["canales"] if c["meses"] is not None and c["meses"] <= NUEVO and c["videos"] >= 3]  # noqa: E731
    je, ji = jov(es), jov(en)
    ms, ref_r = [m for m in map(meses_meta, je) if m], "españoles"
    if len(ms) < 3:
        ms, ref_r = ms + [m for m in (meses_meta(c, escala) for c in ji) if m], "españoles e ingleses, estos rebajados a tamaño español"
    meses = max(1, statistics.median(ms)) if len(ms) >= 3 else None      # con 1 o 2 canales sale cualquier cosa
    rapidez = 25 if meses is None else 100 * min(1, max(0, 1 - math.log(max(meses, 1)) / math.log(18)))
    # confianza: con pocos vídeos o canales, la nota vale menos
    conf = min(1, en["videos"] / 15) * .35 + min(1, len([c for c in en["canales"] if c["foco"] >= .4]) / 5) * .35 + min(1, es["videos"] / 8) * .15 + (.15 if ms else 0)
    nota = (.5 + .5 * conf) * (max(exito, 1) * max(hueco, 1) * max(dinero, 1) * max(rapidez, 5)) ** (1 / 4)
    if en["videos"] < 4 or exito < 30:
        v = "DESCARTAR: no destaca ahora en inglés"
    elif not rentable:
        v = "DESCARTAR: no sale rentable"
    elif len(fuertes) >= 4 and len(nv_es) < 2:
        v = "DESCARTAR: ya está ocupado en español"
    elif not demanda:
        v = "PROBAR: hay hueco, pero nadie ha demostrado que interese en español"
    elif len(fuertes) >= 4:
        v = "PROBAR: muy competido, aunque siguen entrando canales nuevos"
    elif exito >= 50 and hueco >= 50 and meses and meses > 18:
        v = "PROBAR: hay hueco, pero se tarda mucho en monetizar"
    elif exito >= 50 and hueco >= 50:
        v = "ENTRAR"
    else:
        v = "PROBAR: señales mixtas"
    return {"nota": round(nota), "exito_en": round(exito), "hueco": round(hueco), "dinero": round(dinero), "rapidez": round(rapidez), "confianza": "baja" if d.get("caidas") else "alta" if conf >= .8 else "media" if conf >= .5 else "baja",
            "meses_meta": meses, "base_rapidez": f"{len(ms)} canales jóvenes {ref_r}", "rpm": [round(lo, 2), round(hi, 2)],
            "ingreso_mes": [round(ing[0]), round(ing[1])], "base_ingreso": de, "vistas_base": round(base), "especialistas": len(esp), "fuertes": len(fuertes),
            "nuevos_en": len(nv_en), "nuevos_es": len(nv_es), "demanda_es": demanda, "veredicto": v}


def tiempo(h: dict) -> str:
    m = h["meses_meta"]
    return "sin dato" if m is None else "más de 24" if m > 24 else f"{m:.0f}"


def ideas(en: dict, es: dict, s: dict) -> list[dict]:
    """Vídeos ingleses que han superado al menos el doble de lo normal en su canal. Pesan más los de canal pequeño: ahí manda la idea, no la fama."""
    c_ok = [c for c in en["canales"] if c["foco"] >= .4]
    vs = {v["id"]: {**{k: v[k] for k in ("id", "titulo", "canal", "vistas", "x", "dias", "min")}, "subs": c["subs"]} for c in c_ok for v in c["ganadores"]}
    vs = [v for v, ok in zip(vs.values(), relevantes([v["titulo"] for v in vs.values()], s)) if ok]
    for v in vs:
        v["fuerza"] = round(math.log2(min(v["x"], 30)) * (1.3 if (v["subs"] or 1e9) < 100_000 else 1) * math.log10(v["vistas"]) * .5 ** (v["dias"] / 90), 2)
    vs = sorted(vs, key=lambda v: -v["fuerza"])[:8]
    hechos = [(v["titulo"], v["id"]) for v in es["todos"]]
    A, B = (vect([v["titulo"] for v in vs]), vect([t for t, _ in hechos])) if vs and hechos else (None, None)
    for i, v in enumerate(vs):
        v["es"] = None
        if A is not None and B is not None:
            sim = B @ A[i]
            j = int(sim.argmax())
            v["es"] = {"titulo": hechos[j][0], "id": hechos[j][1], "parecido": round(float(sim[j]), 2)} if sim[j] >= .6 else None
    return vs


TRAMOS = [(0, 8, "menos de 8 min"), (8, 20, "8-20 min"), (20, 60, "20-60 min"), (60, 1e9, "más de 1 hora")]


def duraciones(cs: list[dict]) -> list[dict]:
    """Visitas y horas por vídeo según duración. Primero la mediana de cada canal, para que uno enorme no decida por todos."""
    out = []
    for a, b, nom in TRAMOS:
        por = [[x for x in c.get("vids", []) if a <= x[0] < b] for c in cs]
        por = [p for p in por if len(p) >= 2]
        if por:
            vis = [statistics.median(x[1] for x in p) for p in por]
            hs = [statistics.median(x[1] * x[0] ** .6 / 60 for x in p) for p in por]
            out.append({"tramo": nom, "canales": len(por), "videos": sum(map(len, por)), "visitas": round(statistics.median(vis)), "horas": round(statistics.median(hs))})
    return out


def mismo_canal(cs: list[dict]) -> list[dict]:
    """Cada canal contra sí mismo: quita el efecto de que los canales grandes hagan vídeos más largos."""
    out = []
    for i in range(len(TRAMOS) - 1):
        r = []
        for c in cs:
            x, y = ([v[1] for v in c.get("vids", []) if t[0] <= v[0] < t[1]] for t in (TRAMOS[i], TRAMOS[i + 1]))
            if len(x) >= 3 and len(y) >= 3:
                r.append(statistics.median(y) / max(1, statistics.median(x)))
        if len(r) >= 10:
            out.append({"de": TRAMOS[i][2], "a": TRAMOS[i + 1][2], "canales": len(r), "veces": round(statistics.median(r), 2), "gana": round(sum(v > 1 for v in r) / len(r), 2)})
    return out


def mejor_duracion(d: list[dict]) -> str | None:
    ok = [x for x in d if x["canales"] >= 3]
    return max(ok, key=lambda x: x["horas"])["tramo"] if len(ok) >= 2 else None


def tabla_duracion(d: list[dict]) -> list[str]:
    return ["| Duración | Canales | Vídeos | Visitas por vídeo | Horas vistas por vídeo (estimadas) |", "|---|---|---|---|---|"] + [
        f"| {x['tramo']} | {x['canales']} | {x['videos']} | {n(x['visitas'])} | {n(x['horas'])} |" for x in d]


def dolares(vistas: float, r: tuple) -> str:
    return f"{n(vistas * r[0] / 1000)}-{n(vistas * r[1] / 1000)} $"


def ganancias(c: dict, cat: str, parte_es: float, escala: float | None) -> str:
    """Lo que daría un canal inglés allí, aquí con las mismas visitas y aquí con las visitas que caben."""
    us, aqui = DINERO[cat]["us"], rpm(cat, parte_es)
    t = f"anuncios/mes estimados: {dolares(c['vistas_mes'], us)} con público de EE. UU.; {dolares(c['vistas_mes'], aqui)} con público hispano y las mismas visitas"
    return t + (f"; **{dolares(c['vistas_mes'] * escala, aqui)} con las visitas que caben aquí** ({n(c['vistas_mes'] * escala)})" if escala else "")


def formato(h: dict) -> dict:
    """Qué tipo de vídeo hacer y cómo con IA. Se puede fijar uno propio en el .json del nicho con la clave «formato»."""
    return h.get("formato") or FORMATOS.get(h["nicho"]) or FORMATOS.get(h["cat"]) or FORMATOS["otro"]


def fila_canal(c: dict) -> str:
    return (f"[{c['canal']}](https://www.youtube.com/channel/{c['canal_id']}) · {c['meses'] if c['meses'] is not None else '?'} meses · {n(c['vistas_mes'])} visitas/mes · "
            f"{c['videos_mes']} vídeos/mes de {c['minutos']:.0f} min" + (" · NUEVO CON ÉXITO" if c["nuevo"] else ""))


def comparar(a) -> int:
    if a.archivo:
        lista = json.loads(Path(a.archivo).read_text(encoding="utf-8"))
    else:
        f = SALIDA / "exploracion.json"
        if not f.is_file():
            print("Ejecuta antes «explorar» o pasa un nichos.json", file=sys.stderr)
            return 2
        lista = json.loads(f.read_text(encoding="utf-8"))["nichos"][a.desde:a.desde + a.top]
    for s in lista:
        if not all(s.get(k) for k in ("nicho", "cat", "en", "es")) or s["cat"] not in DINERO:
            print(f"Nicho mal escrito: {s.get('nicho')}. Necesita nicho, cat ({', '.join(k for k in DINERO if k[0] != '_')}), en y es", file=sys.stderr)
            return 2
    yt.PAIS["es"] = a.pais.upper()
    hechos = []
    for i, s in enumerate(lista, 1):
        log(f"[comparar] {i}/{len(lista)} {s['nicho']}")
        h = {**{k: s[k] for k in ("nicho", "cat", "en", "es")}, "formato": s.get("formato"), "en_m": medir(s, "en"), "es_m": medir(s, "es")}
        caidas = [q for q in s["en"] + s["es"] if q in FALLIDAS]
        if len([q for q in s["en"] if q in caidas]) == len(s["en"]) or len([q for q in s["es"] if q in caidas]) == len(s["es"]):
            log(f"[comparar] {s['nicho']}: YouTube no ha respondido; se deja fuera en vez de inventar")
            continue
        h["caidas"] = caidas
        hechos.append(h)
    if not hechos:
        print("YouTube no responde: sin sus datos no hay análisis", file=sys.stderr)
        return 2
    if not any(h["en_m"]["videos"] for h in hechos):
        print("YouTube no responde: sin sus datos no hay análisis", file=sys.stderr)
        return 2
    f = SALIDA / "nichos.json"
    previos = json.loads(f.read_text(encoding="utf-8"))["nichos"] if f.is_file() and a.sumar else []
    todos = {h["nicho"]: h for h in previos + hechos}
    pares = [(h["en_m"]["vis_dia"], h["es_m"]["vis_dia"]) for h in todos.values() if h["en_m"]["vis_dia"] and h["es_m"]["vis_dia"]]
    escala = min(.5, statistics.median(e / i for i, e in pares)) if len(pares) >= 3 else .1
    for h in todos.values():
        h.update(juzgar(h, a.publico_espana, a.minimo, escala))
    orden = {"E": 0, "P": 1, "D": 2}
    r = sorted(todos.values(), key=lambda h: (orden[h["veredicto"][0]], -h["nota"]))
    rel = spearman(np.array([p[0] for p in pares]), np.array([p[1] for p in pares])) if len(pares) >= 10 else None
    SALIDA.mkdir(exist_ok=True)
    fecha = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    L = [f"# Nichos con hueco en español · {fecha}", "", "| # | Nicho | Veredicto | Nota | Éxito en inglés | Hueco en español | Meses hasta monetizar | Ingreso orientativo/mes |", "|---|---|---|---|---|---|---|---|"]
    L += [f"| {i} | {h['nicho']} | {h['veredicto']} | {h['nota']} | {h['exito_en']} | {h['hueco']} | {tiempo(h)} | {n(h['ingreso_mes'][0])}-{n(h['ingreso_mes'][1])} $ |" for i, h in enumerate(r, 1)]
    L += ["", f"Ingreso: solo anuncios en vídeos largos, con un {a.publico_espana:.0%} de público de España y el resto de Latinoamérica. Es una estimación, no una previsión.", ""]
    for h in r:
        en, es = h["en_m"], h["es_m"]
        L += [f"## {h['nicho']} · {h['veredicto']}", "",
              f"- **Inglés**: {n(en['vis_dia'])} visitas/día en lo mejor del mes; {h['nuevos_en']} canales nuevos con éxito.",
              f"- **Español**: {n(es['vis_dia'])} visitas/día; {h['especialistas']} canales dedicados activos, {h['fuertes']} fuertes (más de 150.000 visitas/mes), {h['nuevos_es']} nuevos con éxito, {es['n_doblados']} vídeos extranjeros traducidos o doblados.",
              f"- **Dinero**: RPM estimado {h['rpm'][0]}-{h['rpm'][1]} $ · base: {h['base_ingreso']}, {n(h['vistas_base'])} visitas/mes. Dato de RPM: {DINERO[h['cat']]['base']}."]
        L += [f"- **Confianza del dato**: {h['confianza']}.", f"- **Rapidez**: {tiempo(h)} meses hasta {META_SUBS:,} suscriptores y {META_HORAS:,} horas, según {h['base_rapidez']}.".replace(",000", ".000").replace("sin dato meses hasta", "sin dato de meses hasta")]
        d = duraciones([c for m in (en, es) for c in m["canales"] if c["foco"] >= .4])
        h["duraciones"], h["mejor_duracion"] = d, mejor_duracion(d)
        L += [f"- **Duración**: " + (f"lo que más horas junta por vídeo es {h['mejor_duracion']}." if h["mejor_duracion"] else "muestra insuficiente para recomendar una.")]
        fm = formato(h)
        L += [f"- **Qué vídeo hacer**: {fm['tipo']}. Facilidad con IA: {fm['ia']}.", f"  - Cómo: {fm['como']}", f"  - Evita: {fm['evita']}"]
        if DINERO[h["cat"]]["riesgo"]:
            L += [f"- **Cuidado**: {RIESGO[DINERO[h['cat']]['riesgo']]}"]
        if h["veredicto"][0] != "D":
            L += [""] + tabla_duracion(d) if d else []
            L += ["", "En inglés:"] + [x for c in sorted(en["canales"], key=lambda c: (-c["nuevo"] * (c["foco"] >= .4), -c["foco"] * c["vistas_mes"]))[:5]
                                     for x in (f"- {fila_canal(c)}", f"  - {ganancias(c, h['cat'], a.publico_espana, escala)}")]
            L += [f"- {n(v['vistas'])} visitas · [{v['titulo']}](https://youtu.be/{v['id']})" for v in en["top"][:4]]
            h["ideas"] = ideas(en, es, h)
            if h["ideas"]:
                L += ["", "Ideas que ya han funcionado en inglés (× = veces lo normal de su canal):"]
                L += [f"- ×{v['x']:.0f} · {n(v['vistas'])} visitas · [{v['titulo']}](https://youtu.be/{v['id']}) ({v['canal']}) · "
                      + (f"parecido en español: [{v['es']['titulo']}](https://youtu.be/{v['es']['id']})" if v["es"] else "sin equivalente en la muestra española") for v in h["ideas"]]
            L += ["", "En español:"] + ([f"- {fila_canal(c)} · {c['foco']:.0%} del canal va de esto" for c in sorted(es["canales"], key=lambda c: -c["vistas_mes"] * c["foco"])[:6]] or ["- nadie"])
            L += [f"- {n(v['vistas'])} visitas · [{v['titulo']}](https://youtu.be/{v['id']})" for v in es["top"][:3]]
        L += [""]
    vistos = {c["canal_id"]: c for h in todos.values() for m in (h["en_m"], h["es_m"]) for c in m["canales"] if c["foco"] >= .4}
    L += ["## ¿Largos o extralargos?", "", f"Todos los nichos juntos, {len(vistos)} canales:", ""] + tabla_duracion(duraciones(list(vistos.values()))) + [
        "", "Cada canal comparado consigo mismo:"] + [f"- De {x['de']} a {x['a']}: el largo tiene más visitas en el {x['gana']:.0%} de {x['canales']} canales (×{x['veces']} de mediana)." for x in mismo_canal(list(vistos.values()))] + [
        "", "Son canales que ya salen en las búsquedas: sirve para comparar duraciones, no para predecir visitas.", ""]
    L += ["## Cuánto fiarse", "- Visitas, fechas y canales son datos públicos de YouTube de hoy. Solo se miran los resultados de estas búsquedas: puede haber canales que no aparezcan.",
          "- El RPM no lo publica YouTube: son rangos de terceros, casi todos sin medir, ajustados a España y Latinoamérica. Cámbialos en `dinero.json` por los tuyos de YouTube Studio.",
          "- Los meses hasta monetizar salen de canales jóvenes que ya asoman en las búsquedas: los que fracasaron no se ven, así que lo normal es tardar más. Las horas son estimadas (YouTube no publica la retención).",
          "- Lo que gana cada canal es una estimación (visitas del mes × RPM del tema). YouTube no publica ingresos, y un canal muy nuevo puede no estar monetizado aún. No incluye patrocinios ni afiliados.",
          f"- «Visitas que caben aquí»: en estos nichos, lo mejor en español hace un {escala:.0%} de las visitas de lo mejor en inglés.",
          "- «ENTRAR» = merece probar con 10-15 vídeos. No garantiza nada." + (f"\n- Relación entre lo que funciona en inglés y en español en esta muestra de {len(pares)} nichos: {rel:+.2f} (0 ninguna, 1 total)." if rel is not None else "")]
    f.write_text(json.dumps({"fecha": fecha, "nichos": r}, ensure_ascii=False, indent=1), encoding="utf-8")
    (SALIDA / "NICHOS.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    panel(fecha, r, a.publico_espana)
    for h in r:
        print(f"{h['nota']:>3} · {h['nicho']} · {h['veredicto']}")
    print(f"→ {SALIDA / 'NICHOS.md'} y PANEL.html")
    return 0


def panel(fecha: str, r: list[dict], parte_es: float) -> None:
    """Página única con todo, lista para abrir o publicar como artefacto."""
    def canal(c):
        return {k: c[k] for k in ("canal", "canal_id", "meses", "subs", "vistas_mes", "videos_mes", "minutos", "nuevo")}
    d = [{**{k: h.get(k) for k in ("nicho", "veredicto", "nota", "exito_en", "hueco", "dinero", "rapidez", "confianza", "meses_meta", "rpm", "ingreso_mes",
                                   "vistas_base", "especialistas", "fuertes", "nuevos_en", "nuevos_es", "mejor_duracion", "duraciones")},
          "formato": formato(h), "ideas": h.get("ideas") or [], "rpm_us": DINERO[h["cat"]]["us"], "base_rpm": DINERO[h["cat"]]["base"], "riesgo": RIESGO[DINERO[h["cat"]]["riesgo"]],
          "dia_en": round(h["en_m"]["vis_dia"]), "dia_es": round(h["es_m"]["vis_dia"]),
          "en": [canal(c) for c in sorted(h["en_m"]["canales"], key=lambda c: (-c["nuevo"], -c["vistas_mes"])) if c["foco"] >= .4][:5],
          "es": [canal(c) for c in sorted(h["es_m"]["canales"], key=lambda c: -c["vistas_mes"]) if c["foco"] >= .4][:5]} for h in r]
    todos = {c["canal_id"]: c for h in r for m in (h["en_m"], h["es_m"]) for c in m["canales"] if c["foco"] >= .4}
    es = [h["dia_es"] / h["dia_en"] for h in d if h["dia_en"] and h["dia_es"]]
    datos = json.dumps({"fecha": fecha, "escala": min(.5, statistics.median(es)) if len(es) >= 3 else .1, "publico": parte_es, "paises": {k: DINERO["_paises"][k] for k in ("ES", "LATAM")}, "largos": mismo_canal(list(todos.values())), "nichos": d}, ensure_ascii=False)
    html = (AQUI / "panel.html").read_text(encoding="utf-8").replace("/*DATOS*/null", datos.replace("<", "\\u003c"))
    (SALIDA / "PANEL.html").write_text(html, encoding="utf-8")


def idea(a) -> int:
    """Antes de grabar: busca ese tema en español y mira si está hecho y qué tal fue."""
    yt.PAIS["es"] = a.pais.upper()
    for t in a.titulos:
        vs = {v["id"]: v for v in (seguro(lambda q: yt.buscar(q, "es"), t, d=None) or [])}
        if not vs:
            print(f"SIN DATOS · {t}: YouTube no responde")
            continue
        vs, E = list(vs.values()), vect([t] + [v["titulo"] for v in vs.values()])
        sim = [float(x) for x in E[1:] @ E[0]] if E is not None else [len(contenido(t) & contenido(v["titulo"])) / max(1, len(contenido(t))) for v in vs]
        cerca = sorted(((s, v) for s, v in zip(sim, vs) if s >= .62), key=lambda x: -x[1]["vistas"])
        rec = [v for _, v in cerca if (v["dias"] or 999) <= 120 and v["vistas"] >= 20_000]
        mx = max((v["vistas"] for _, v in cerca), default=0)
        v = ("LIBRE: no aparece nada parecido" if not cerca else "RECIÉN HECHA: otro ángulo o espera" if len(rec) >= 2 else
             "PROBADA: ya funcionó en español, hazla mejor" if mx >= 50_000 else "FLOJA: se ha hecho y casi nadie la vio")
        print(f"{v} · {t}")
        for s, x in cerca[:3]:
            print(f"   {n(x['vistas'])} visitas · hace {x['dias'] or '?'} días · {x['titulo']} · https://youtu.be/{x['id']}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    e = sp.add_parser("explorar")
    e.add_argument("--semillas", help="otro .json con temáticas")
    e.add_argument("--canales", type=int, default=260, help="cuántos canales revisar")
    de = sp.add_parser("descubrir")
    de.add_argument("--canales", type=int, default=260, help="cuántos canales revisar")
    c = sp.add_parser("comparar")
    c.add_argument("archivo", nargs="?")
    c.add_argument("--top", type=int, default=10)
    c.add_argument("--desde", type=int, default=0)
    c.add_argument("--sumar", action="store_true", help="añade a los ya comparados en vez de empezar de cero")
    c.add_argument("--pais", default="ES")
    c.add_argument("--publico-espana", type=float, default=.35, help="parte del público en España (0-1)")
    c.add_argument("--minimo", type=float, default=150, help="dólares al mes para considerarlo rentable")
    i = sp.add_parser("idea")
    i.add_argument("titulos", nargs="+")
    i.add_argument("--pais", default="ES")
    a = ap.parse_args()
    yt.limpiar()
    return {"explorar": explorar, "descubrir": descubrir, "comparar": comparar, "idea": idea}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
