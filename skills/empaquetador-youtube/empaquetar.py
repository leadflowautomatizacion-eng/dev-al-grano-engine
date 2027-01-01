#!/usr/bin/env python3
"""Empaquetador de YouTube: le das el vídeo terminado y te da título, miniatura, descripción y tags.

  1. ver         ve y escucha el vídeo (en local): transcripción y mejores fotogramas
  2. investigar  qué busca la gente, quién compite contigo y qué vídeos han triunfado sobre el tema
  3. final       puntúa los candidatos, dibuja las miniaturas, pasa el control de calidad y elige
  auto           los tres seguidos, sin candidatos escritos (usa Ollama si lo tienes abierto)

  python empaquetar.py ver video.mp4 --canal arte-del-trasfondo [--subs video.srt]
  python empaquetar.py investigar <id> --tema "Las Meninas" --busquedas "velázquez; familia de felipe iv"
  python empaquetar.py final <id>                          # lee paquetes/<id>/candidatos.json
  python empaquetar.py auto video.mp4 --canal nick-towers --tema "Theranos"

Todo queda en paquetes/<id>/. Sin API de pago. Salida 0 = QA: OK · 1 = QA: FAIL · 2 = falta algo.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from motor import minis, modelo, ver, yt
from motor.texto import (EMOJI, GENERICAS, NUM_PAL, VACIAS, cifras, contenido, log, palabras, parecido, plano, raiz,
                         simbolos)

AQUI = Path(__file__).resolve().parent
SALIDA = Path.cwd() / "paquetes"


def leer(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def guardar(p: Path, d) -> None:
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def canal(c: str | None) -> tuple[str, dict]:
    cs = leer(AQUI / "canales.json")
    if c not in cs:
        raise SystemExit(f"Indica --canal. Disponibles: {', '.join(cs)}. Se añaden en canales.json")
    return c, cs[c]


def mmss(t: float) -> str:
    h, m, s = int(t // 3600), int(t % 3600 // 60), int(t % 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


# ----------------------------------------------------------------------------- 1. ver

def cmd_ver(a) -> str:
    v = Path(a.video).resolve()
    if not v.is_file():
        raise SystemExit(f"No existe {v}")
    k, conf = canal(a.canal)
    pid = a.id or re.sub(r"[^a-z0-9]+", "_", plano(v.stem)).strip("_")[:60] or "video"
    sal = SALIDA / pid
    sal.mkdir(parents=True, exist_ok=True)
    info = ver.sonda(v)
    if a.formato:
        info["formato"] = a.formato
    with ThreadPoolExecutor(1) as ex:                        # mira y escucha a la vez
        ojos = ex.submit(ver.elegir_fotogramas, v, info, sal)
        if a.subs:
            segs = ver.leer_subs(Path(a.subs))
        elif info["audio"]:
            segs = ver.transcribir(v, info["duracion"], conf["idioma"])
        else:
            segs = []
        fotos = ojos.result()
    guardar(sal / "video.json", {"id": pid, "video": str(v), "canal": k, **info, "transcripcion": segs, "fotogramas": fotos})
    (sal / "transcripcion.txt").write_text("\n".join(f"[{mmss(s['ini'])}] {s['texto']}" for s in segs), encoding="utf-8")
    vert = info["alto"] > info["ancho"]
    ver.hoja([(Image.open(sal / f["archivo"]), f"nº {f['n']} · {mmss(f['t'])}" + (" · cara" if f["caras"] else "")) for f in fotos],
             sal / "hoja_fotogramas.jpg", 7 if vert else 4, 190 if vert else 360)
    print(f"id: {pid}\nformato: {info['formato']} · {mmss(info['duracion'])} · {info['ancho']}x{info['alto']}\n"
          f"transcripción: {sum(len(s['texto'].split()) for s in segs)} palabras → {sal / 'transcripcion.txt'}\n"
          f"fotogramas: {len(fotos)} → {sal / 'hoja_fotogramas.jpg'}")
    if not segs:
        print("AVISO: el vídeo no tiene voz reconocible; pasa --subs o escribe tú el tema y las búsquedas")
    return pid


# ----------------------------------------------------------------------------- 2. investigar

def tema_auto(segs: list[dict]) -> str:
    """Nombre propio más repetido; si no hay, la palabra larga más repetida."""
    t = " ".join(s["texto"] for s in segs)
    props = re.findall(r"(?<=[a-záéíóúñ,] )((?:[A-ZÁÉÍÓÚÑ][\wáéíóúñ]{2,})(?: (?:de |del |la |los )?[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)*)", t)
    if props and (c := Counter(props).most_common(1)[0])[1] >= 2:
        return c[0]
    c = Counter(w for w in palabras(t) if len(w) > 5 and w not in VACIAS).most_common(1)
    if not c:
        raise SystemExit("No sé de qué va el vídeo: pasa --tema")
    return c[0][0]


def cmd_investigar(a, pid: str) -> None:
    sal = SALIDA / pid
    V = leer(sal / "video.json")
    _, conf = canal(V["canal"])
    corto, idioma = V["formato"] == "short", conf["idioma"]
    tema = a.tema or tema_auto(V["transcripcion"])
    extra = [x.strip() for x in (a.busquedas or "").split(";") if x.strip()]
    semillas = [tema] + extra
    texto = " ".join(s["texto"] for s in V["transcripcion"])
    vocab = {raiz(w) for w in palabras(texto + " " + " ".join(semillas))}
    log(f"[investigar] «{tema}» · {V['formato']} · {idioma}")
    try:
        frases, res, fuera = yt.busquedas(semillas, vocab, idioma, corto)
        comp = yt.competencia(conf, res, idioma, corto)
    except Exception as e:  # noqa: BLE001
        log(f"[investigar] YouTube no responde: {e}")
        frases, res, fuera, comp = [], [], [], {"corpus": [], "rivales": [], "propio": []}
    gan = yt.ganadores(semillas, res, comp["corpus"], corto)
    d = {"tema": tema, "semillas": semillas, "busquedas": frases, "no_cubiertas": fuera, "rivales": comp["rivales"][:10],
         "ganadores": gan, "propio": comp["propio"], "corpus": comp["corpus"], "canales": len(comp["rivales"])}
    m, _ = modelos(d, False)
    d["efectos"] = modelo.efectos(d["corpus"], m)
    d["r_titulos"] = round(m.r, 2)
    guardar(sal / "investigacion.json", d)
    pares = [(im, f"{g['vistas']:,}".replace(",", ".") + (f" · x{g['x']}" if g["x"] else "") + f" · {g['titulo']}")
             for g in gan if (im := yt.miniatura(g))]
    ver.hoja(pares, sal / "ganadoras.jpg", 6 if corto else 4, 210 if corto else 330, 3)
    L = [f"# Investigación — {tema}", "", "## Lo que la gente busca (y tu vídeo cubre)",
         "Estimación con señales públicas: YouTube no publica volúmenes de búsqueda.", "",
         "| Búsqueda | Nota | Visitas/día de lo que sale | Ya la llevan en el título |", "|---|---|---|---|"]
    L += [f"| {f['frase']} | {f['nota']} | {f['visitas_dia']} | {f['la_llevan']:.0%} |" for f in frases] or ["| (sin datos) | | | |"]
    if fuera:
        L += ["", "**También se busca, pero tu vídeo no lo cubre** (ideas; no usar en título ni tags): " + " · ".join(f["frase"] for f in fuera)]
    L += ["", "## Vídeos que han triunfado sobre el tema", "Mira `ganadoras.jpg`.", ""]
    L += [f"- {g['vistas']:,} visitas".replace(",", ".") + (f" · x{g['x']} su canal" if g["x"] else "") + f" · {g['titulo']} ({g['canal'] or 'Short'})" for g in gan] or ["- ninguno"]
    L += ["", "## Tus competidores", ""]
    for r in d["rivales"]:
        L += [f"- **{r['canal']}**{' (fijado por ti)' if r['fijo'] else ''} · mediana {r['mediana']:,} visitas".replace(",", ".")]
        L += [f"  - x{v['x']} · {v['titulo']}" for v in r["mejores"]]
    if d["propio"]:
        L += ["", "## Lo que mejor ha ido en tu canal", ""] + [f"- x{v['x']} · {v['titulo']}" for v in d["propio"][:5]]
    L += ["", "## Rasgos del título en tu nicho", f"{len(d['corpus'])} vídeos de {d['canales']} canales, cada uno contra la mediana de su canal.", "",
          "| Rasgo | Visitas frente a sin él | Margen 95 % | ¿Claro? |", "|---|---|---|---|"]
    L += [f"| {e['rasgo']} | {e['efecto_pct']:+d} % | {e['min_pct']:+d} a {e['max_pct']:+d} % | {'sí' if e['claro'] else 'no'} |" for e in d["efectos"]]
    (sal / "INVESTIGACION.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{len(frases)} búsquedas · {len(gan)} ganadores · {d['canales']} competidores · {len(d['corpus'])} vídeos comparados\n"
          f"→ {sal / 'INVESTIGACION.md'}\n→ {sal / 'ganadoras.jpg'}")


def modelos(inv: dict, con_imagen: bool) -> tuple[modelo.Modelo, modelo.Modelo]:
    C = inv["corpus"]
    mt = modelo.Modelo(modelo.titulos_x([v["titulo"] for v in C]) if C else None, C)
    if not con_imagen or not C:
        return mt, modelo.Modelo(None, [])
    with ThreadPoolExecutor(8) as ex:
        ims = list(ex.map(yt.miniatura, C))
    ok = [(v, i) for v, i in zip(C, ims) if i]
    if not ok:
        return mt, modelo.Modelo(None, [])
    F, I = zip(*ok)
    return mt, modelo.Modelo(modelo.imagenes_x(list(I), [v["id"] for v in F]), list(F))


# ----------------------------------------------------------------------------- 3. final

def motivo_titulo(t: str, permitidas: set[str], conf: dict) -> str | None:
    if not 10 <= len(t) <= 100:
        return f"longitud {len(t)} (10-100)"
    if f := cifras(t) - permitidas:
        return f"cifra que no sale en el vídeo: {', '.join(sorted(f))}"
    if "$" in t and "€" in t:
        return "mezcla $ y €"
    if EMOJI.search(t) and not conf.get("emoji_titulo"):
        return "este canal no lleva emojis en el título"
    if re.search(r"[<>]", t):
        return "YouTube no admite < >"
    return None


def reglas_titulo(t: str, inv: dict, conf: dict) -> tuple[int, dict]:
    """Cada criterio suma; la nota se reparte sobre el máximo posible en ese canal."""
    p, top = {}, {}
    c, nombra = contenido(t), conf.get("nombrar_tema", True)
    mejor, frase = 0.0, None
    maxn = max((f["nota"] for f in inv["busquedas"]), default=1)
    for f in inv["busquedas"]:
        k = contenido(f["frase"])
        v = (len(k & c) / len(k)) ** 2 * f["nota"] / maxn
        if v > mejor:
            mejor, frase = v, f["frase"]
    w = 35 if nombra else 10
    if inv["busquedas"]:
        p["búsqueda"], top["búsqueda"] = round(w * mejor), w
    if nombra:
        pos = min((plano(t).find(x[:5]) for x in contenido(inv["tema"]) if x[:5] in plano(t)), default=-1)
        p["tema al principio"], top["tema al principio"] = 10 if 0 <= pos <= 30 else 5 if pos > 0 else 0, 10
    p["cabe en móvil"], top["cabe en móvil"] = 20 if len(t) <= 55 else 12 if len(t) <= 65 else 0, 20
    p["gancho"], top["gancho"] = min(25, 13 * len({x.group(0).lower() for x in modelo.TENSION.finditer(t)})), 25
    igual = max((parecido(t, g["titulo"]) for g in inv["ganadores"]), default=0)
    p["se distingue de los rivales"], top["se distingue de los rivales"] = 0 if igual > .7 else 8 if igual > .5 else 15, 15
    total = 100 * sum(p.values()) / sum(top.values())
    if len(re.findall(r"\b[A-ZÁÉÍÓÚÑ]{5,}\b", t)) > 2 or re.search(r"[!?]{2,}", t):
        total -= 20
    return max(0, round(total)), {**p, "frase_buscada": frase if frase and contenido(frase) <= c else None}


def candidatos_auto(V: dict, inv: dict, conf: dict) -> dict:
    """Sin nadie que escriba: Ollama si está abierto; si no, frases del propio vídeo."""
    texto = " ".join(s["texto"] for s in V["transcripcion"])
    host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
    host = host if host.startswith("http") else "http://" + host
    nf = len(V["fotogramas"])
    try:
        with urllib.request.urlopen(host + "/api/tags", timeout=2) as r:
            mod = os.environ.get("OLLAMA_MODEL") or json.load(r)["models"][0]["name"]
        pr = (f"Canal: {conf['nombre']}. Estilo: {conf['estilo']}\nTema: {inv['tema']}\nTRANSCRIPCIÓN:\n{texto[:9000]}\n\n"
              "La gente busca: " + "; ".join(f["frase"] for f in inv["busquedas"][:8]) + "\nHan triunfado: " +
              "; ".join(g["titulo"] for g in inv["ganadores"][:8]) +
              "\nDevuelve JSON {\"titulos\":[10 títulos de menos de 55 caracteres, distintos de los que han triunfado],"
              "\"textos_miniatura\":[6 textos de máximo 3 palabras que no repitan el título],\"descripcion\":\"2 párrafos; "
              "la búsqueda principal en la primera frase\"}. Solo datos y cifras de la transcripción.")
        q = urllib.request.Request(host + "/api/generate", json.dumps({"model": mod, "prompt": pr, "stream": False, "format": "json"}).encode(),
                                   {"Content-Type": "application/json"})
        with urllib.request.urlopen(q, timeout=600) as r:
            d = json.loads(json.load(r)["response"])
        log(f"[final] candidatos de Ollama ({mod})")
        return {"titulos": [t for t in d.get("titulos", []) if isinstance(t, str)], "descripcion": str(d.get("descripcion") or ""),
                "miniaturas": [{"plantilla": "marco" if i % 2 else "foto", "fotograma": i % nf + 1, "texto": t}
                               for i, t in enumerate(x for x in d.get("textos_miniatura", []) if isinstance(x, str)) if nf]}
    except Exception as e:  # noqa: BLE001
        log(f"[final] sin candidatos escritos ni Ollama ({str(e)[:50]}): uso frases del vídeo; la calidad será menor")
    T, ts, ms = inv["tema"], [], []
    for f in re.split(r"(?<=[.!?])\s+", simbolos(texto)):
        for c in [f] + re.split(r"[,;:]\s+", f):
            c = c.strip(" .,:;")
            if 15 <= len(c) <= 62 and modelo.TENSION.search(c):
                ts.append(c[:1].upper() + c[1:] if contenido(T) & contenido(c) else f"{T}: {c[:1].lower() + c[1:]}")
            if 2 <= len(c.split()) <= 4 and len(c) <= 24 and contenido(c):
                ms.append(c[:1].upper() + c[1:])
    ts += [f"¿Qué esconde {T}?", f"{T}: la verdad, explicada", f"Por qué {T} importa más de lo que crees"]
    ms += ["La verdad", "¿Por qué?", "Mira bien", "Nadie lo cuenta"]
    return {"titulos": ts, "miniaturas": [{"plantilla": "marco" if i % 2 else "foto", "fotograma": i % nf + 1, "texto": t}
                                          for i, t in enumerate(dict.fromkeys(ms)) if nf][:8]}


def hacer_tags(inv: dict, extra: list[str], conf: dict) -> list[str]:
    T = inv["tema"]
    partido = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", T)
    base = [T] + [f["frase"] for f in inv["busquedas"][:9]] + extra + inv["semillas"][1:] + [plano(T), partido, conf["nombre"]]
    out, total = [], 0
    for t in base:
        t = re.sub(r"[<>,\"#]", "", t).strip()
        coste = len(t) + (2 if " " in t else 0) + 1          # YouTube cuenta comillas y comas: máximo 500
        if t and t.lower() not in {x.lower() for x in out} and total + coste <= 480 and len(out) < 15:
            out.append(t); total += coste
    return out


def capitulos(cs: list[dict], dur: float) -> tuple[list[str], str | None]:
    """Reglas de YouTube: el primero en 0:00, mínimo tres y de al menos 10 segundos."""
    if not cs:
        return [], None
    def seg(x):
        r = 0.0
        for p in str(x).split(":"):
            r = r * 60 + float(p)
        return r
    ts = [seg(c["t"]) for c in cs]
    if len(ts) < 3 or ts[0] != 0 or any(b - a < 10 for a, b in zip(ts, ts[1:] + [dur])):
        return [], "capítulos: el primero en 0:00, mínimo 3 y de 10 s o más"
    return [f"{mmss(t)} {c['titulo']}" for t, c in zip(ts, cs)], None


def describir(C: dict, V: dict, inv: dict, conf: dict, tags: list[str], caps: list[str]) -> str:
    d = (C.get("descripcion") or "").strip()
    if not d:
        for s in re.split(r"(?<=[.!?])\s+", " ".join(x["texto"] for x in V["transcripcion"])):
            if d and len(d) + len(s) > 300:
                break
            d = f"{d} {s}".strip()
        if not contenido(inv["tema"]) <= contenido(d[:150]):
            d = f"{inv['tema']}: {d}"
    p = [d] + (["CAPÍTULOS\n" + "\n".join(caps)] if caps else []) + (["ENLACES\n" + "\n".join(C["enlaces"])] if C.get("enlaces") else [])
    p += [conf["pie"]] if conf.get("pie") else []
    hs = [re.sub(r"[^\w]", "", h) for h in C.get("hashtags", [])] or [re.sub(r"\W", "", x.title()) for x in [inv["tema"], *tags[1:]] if len(x.split()) <= 3]
    return "\n\n".join(p + [" ".join("#" + h for h in dict.fromkeys(hs) if h)[:200] if C.get("hashtags") else " ".join("#" + h for h in list(dict.fromkeys(hs))[:3])])


def cmd_final(a, pid: str) -> int:
    sal = SALIDA / pid
    V, inv = leer(sal / "video.json"), leer(sal / "investigacion.json")
    _, conf = canal(V["canal"])
    fc = sal / "candidatos.json"
    C = leer(fc) if fc.is_file() else candidatos_auto(V, inv, conf)
    texto = " ".join(s["texto"] for s in V["transcripcion"])
    permitidas = cifras(simbolos(texto)) | {NUM_PAL[w] for w in palabras(texto) if w in NUM_PAL} | cifras(" ".join(map(str, C.get("datos_verificados", []))))
    permitidas |= {"0"} if re.search(r"\bgratis\b|\bcero\b", texto, re.I) else set()
    corto = V["formato"] == "short"
    with ThreadPoolExecutor(1) as ex:
        fm = ex.submit(modelos, inv, not corto)               # la portada de un Short es un fotograma: no enseña diseño

        fuera, ts = [], []
        for t in C.get("titulos", []):
            t = simbolos(t).strip(" .")
            if t in ts:
                continue
            m = motivo_titulo(t, permitidas, conf)
            fuera.append((t, m)) if m else ts.append(t)
        specs = []
        for s in C.get("miniaturas", []):
            s = {**s, "texto": simbolos(s.get("texto") or "")}
            m = minis.motivo(s, permitidas, sal, len(V["fotogramas"]))
            fuera.append((f"miniatura «{s['texto']}»", m)) if m else specs.append(s)
        pint = minis.render(specs[:16], V["formato"], V["fotogramas"], sal, sal, conf.get("colores")) if specs else []
        mt, mi = fm.result()
    log(f"[final] acierto en canales no vistos · títulos {mt.r:.2f} · miniaturas {mi.r:.2f}")

    Xt = modelo.titulos_x(ts, guardar=False) if ts else None
    dt = mt.comparar(Xt)
    tit = []
    for i, t in enumerate(ts):
        r, det = reglas_titulo(t, inv, conf)
        tit.append({"titulo": t, "reglas": r, "datos": None if dt is None else round(float(dt[i])), "detalle": det,
                    "nota": round(r if dt is None else (1 - mt.peso) * r + mt.peso * float(dt[i]), 1)})
    tit.sort(key=lambda x: -x["nota"])
    buenas = [p for p in pint if not p["fallos"]]
    for p in pint:
        if p["fallos"]:
            fuera.append((f"miniatura «{p['texto']}» {p['plantilla']}/{p['tono']}", "; ".join(p["fallos"])))
    di = mi.comparar(modelo.imagenes_x([p["lienzo"] for p in buenas], [f"_{i}" for i in range(len(buenas))], guardar=False)) if buenas and mi.ok else None
    for i, p in enumerate(buenas):
        p["datos"] = None if di is None else round(float(di[i]))
        n = p["reglas"] if di is None else (1 - mi.peso) * p["reglas"] + mi.peso * float(di[i])
        # foto real > color plano: lo que se ve en los ganadores; el gancho del texto también cuenta
        p["nota"] = round(.75 * n + (15 if p["plantilla"] in ("foto", "marco") else 0) + (10 if modelo.TENSION.search(p["texto"]) else 0), 1)

    top3: list[dict] = []
    for x in tit:
        if len(top3) < 3 and all(parecido(x["titulo"], y["titulo"]) <= .7 for y in top3):
            top3.append(x)
    eleg: list[dict] = []
    if top3 and buenas:                                      # se eligen juntos: miniatura y título se complementan
        choca = lambda t, p: minis.repite(p["texto"], t["titulo"], VACIAS)  # noqa: E731
        bt, bp = max(((t, p) for t in top3 for p in buenas), key=lambda c: c[0]["nota"] + c[1]["nota"] - choca(*c))
        top3 = [bt] + [t for t in top3 if t is not bt]
        eleg = [bp]
        resto = sorted((p for p in buenas if p is not bp), key=lambda p: choca(bt, p) - p["nota"])
        def foto(p):
            return p.get("imagen") or p.get("fotograma") or p["plantilla"]
        for reg in (lambda p, e: plano(p["texto"]) != plano(e["texto"]) and foto(p) != foto(e),
                    lambda p, e: plano(p["texto"]) != plano(e["texto"]), lambda p, e: p["tono"] != e["tono"]):
            for p in resto:
                if len(eleg) < 3 and not any(p is e for e in eleg) and all(reg(p, e) for e in eleg):
                    eleg.append(p)
    for x in sal.glob("miniatura_*"):
        x.unlink()
    for l, p in zip("ABC", eleg):
        p["archivo"] = f"miniatura_{l}.jpg"
        p["lienzo"].save(sal / p["archivo"], quality=93, subsampling=0)
    titulo = top3[0]["titulo"] if top3 else ""

    # prueba de estantería: las tuyas entre las que han triunfado, a tamaño de móvil
    riv = [(im, g["titulo"]) for g in inv["ganadores"][:6] if (im := yt.miniatura(g))]
    est = []
    for l, p in zip("ABC", eleg):
        est += [(p["lienzo"], f"TUYA {l} · {titulo}")] + riv[:2]
        riv = riv[2:]
    ver.hoja(est, sal / "estanteria.jpg", 3, 250 if corto else 336, 2)

    for t in top3:                                           # contra qué se mide: los títulos reales más parecidos
        pool = {v["titulo"]: v for v in inv["corpus"] + [g for g in inv["ganadores"] if g["x"]]}
        E = modelo.Incrustador("texto")
        A, B = E([t["titulo"]], guardar=False), E(list(pool), guardar=False) if pool else None
        if A is not None and B is not None:
            s = B @ A[0] / (np.linalg.norm(B, axis=1) * np.linalg.norm(A[0]) + 1e-9)
            t["parecidos"] = [{"titulo": list(pool)[i], "x": list(pool.values())[i]["x"]} for i in np.argsort(-s)[:3]]

    tags = hacer_tags(inv, C.get("tags", []), conf)
    caps, pc = capitulos(C.get("capitulos", []), V["duracion"])
    desc = describir(C, V, inv, conf, tags, caps)
    prob = [pc] if pc else []
    if len(top3) < 3:
        prob.append(f"solo {len(top3)} títulos válidos y distintos (hacen falta 3)")
    if len(eleg) < 3:
        prob.append(f"solo {len(eleg)} miniaturas pasan el control (hacen falta 3)")
    prob += [f"{p['archivo']} pesa más de 2 MB" for p in eleg if (sal / p["archivo"]).stat().st_size > 2_000_000]
    if len(desc) > 5000 or re.search("[<>]", desc):
        prob.append("descripción: más de 5000 caracteres o lleva < >")
    if inv["busquedas"] and not any(len(contenido(f["frase"]) & contenido(desc[:160])) >= .6 * len(contenido(f["frase"])) for f in inv["busquedas"][:6]):
        prob.append("descripción: los primeros 160 caracteres no llevan ninguna de las 6 búsquedas principales")
    if f := cifras(C.get("descripcion", "")) - permitidas - cifras(" ".join(C.get("enlaces", []))):
        prob.append(f"descripción: cifras que no salen en el vídeo ({', '.join(sorted(f))}); si son ciertas, ponlas en datos_verificados")
    avisos = [] if inv["corpus"] else ["YouTube no ha dado datos: esto va solo con reglas"]
    if not fc.is_file():
        avisos.append("sin candidatos.json: textos automáticos, de calidad limitada")

    L = [f"# {titulo}", "", f"**QA: {'FAIL' if prob else 'OK'}** · {conf['nombre']} · {V['formato']} · {mmss(V['duracion'])}"]
    L += [f"- {x}" for x in prob + avisos]
    L += ["", "## Título", "```text", titulo, "```", "Para «Probar y comparar»:"]
    for l, t in zip("ABC", top3):
        L += [f"- **{l}. {t['titulo']}** · nota {t['nota']}" + (f" · apunta a «{t['detalle']['frase_buscada']}»" if t["detalle"]["frase_buscada"] else "")]
        L += [f"  - parecido a: {q['titulo']} (x{q['x']} su canal)" for q in t.get("parecidos", [])]
    L += ["", "## Miniatura"] + [f"- {p['archivo']}: «{p['texto']}» · {p['plantilla']}" + (f", fotograma {p['fotograma']}" if p.get("fotograma") else "")
                                 + f" · nota {p['nota']} · contraste {p['contraste']}" for p in eleg]
    if corto:
        L += ["", "En Shorts la portada se elige entre los fotogramas: mete la miniatura A dentro del vídeo."]
    L += ["", "## Descripción", "```text", desc, "```", "", "## Tags", "```text", ", ".join(tags), "```"]
    if C.get("comentario"):
        L += ["", "## Comentario fijado", "```text", C["comentario"], "```"]
    L += ["", "## Cuánto fiarse", f"- {len(inv['corpus'])} vídeos de {inv['canales']} competidores y {len(inv['busquedas'])} búsquedas medidas.",
          f"- Los datos pesan un {mt.peso:.0%} en los títulos y un {mi.peso:.0%} en las miniaturas, según lo que aciertan en canales no vistos "
          f"(correlación {mt.r:.2f} y {mi.r:.2f}). El resto son búsqueda, claridad y legibilidad.",
          "- Ninguna nota garantiza visitas: la prueba definitiva es «Probar y comparar» en YouTube Studio."]
    if fuera:
        L += ["", "## Descartados"] + [f"- {x}: {m}" for x, m in fuera]
    (sal / "PAQUETE.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    guardar(sal / "paquete.json", {"id": pid, "canal": V["canal"], "ok": not prob, "problemas": prob, "avisos": avisos, "titulo": titulo, "titulos": top3,
                                   "descripcion": desc, "tags": tags, "capitulos": caps, "comentario": C.get("comentario"),
                                   "miniaturas": [{k: v for k, v in p.items() if k not in ("lienzo", "fallos")} for p in eleg],
                                   "todos_los_titulos": tit, "descartados": fuera})
    print(f"Título: {titulo}\nMiniatura: {sal / 'miniatura_A.jpg'}\nTodo: {sal / 'PAQUETE.md'}\nQA: {'FAIL' if prob else 'OK'}")
    for x in prob + avisos:
        print("  -", x)
    return 1 if prob else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for c in ("ver", "investigar", "final", "auto"):
        q = sp.add_parser(c)
        q.add_argument("video" if c in ("ver", "auto") else "id")
        if c in ("ver", "auto"):
            q.add_argument("--canal", required=True)
            q.add_argument("--id")
            q.add_argument("--subs", help=".srt, .vtt o .txt si ya lo tienes (ahorra la transcripción)")
            q.add_argument("--formato", choices=["short", "largo"])
        if c in ("investigar", "auto"):
            q.add_argument("--tema", help="cómo lo buscaría la gente, en pocas palabras")
            q.add_argument("--busquedas", help="otras búsquedas relacionadas, separadas por ;")
    a = ap.parse_args()
    pid = cmd_ver(a) if a.cmd in ("ver", "auto") else a.id
    if not (SALIDA / pid / "video.json").is_file():
        print(f"No existe {SALIDA / pid}: ejecuta antes «ver»", file=sys.stderr)
        return 2
    if a.cmd in ("investigar", "auto"):
        cmd_investigar(a, pid)
    if a.cmd in ("final", "auto"):
        if not (SALIDA / pid / "investigacion.json").is_file():
            print("Ejecuta antes «investigar»", file=sys.stderr)
            return 2
        return cmd_final(a, pid)
    return 0


if __name__ == "__main__":
    sys.exit(main())
