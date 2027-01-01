"""Qué grabar después: temas que están funcionando ahora en los canales de tu competencia."""
from __future__ import annotations

import math
import statistics
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import yt
from .modelo import Incrustador, spearman
from .texto import GENERICAS, VACIAS, contenido, log, palabras, parecido, plano, raiz

BUENO = 1.8                      # veces la mediana de su canal para decir que un vídeo «peta»


def _peso(v: dict) -> float:
    """Lo reciente pesa más: la mitad cada 90 días. En Shorts YouTube no da fecha: cuenta el orden de subida."""
    d = v.get("dias")
    return .5 ** (d / 90) if d is not None else .5 ** (v.get("orden", 24) / 20)


def _vectores(ts: list[str]) -> np.ndarray | None:
    E = Incrustador("texto")(ts) if ts else None
    if E is None:
        return None
    E = E / (np.linalg.norm(E, axis=1, keepdims=True) + 1e-9)
    E = E - E.mean(0)            # lo común a todo el nicho no distingue temas
    return E / (np.linalg.norm(E, axis=1, keepdims=True) + 1e-9)


def agrupar(S: np.ndarray, corte: float) -> list[list[int]]:
    """Aglomerativo por media: une los dos grupos más parecidos mientras superen el corte."""
    g = [[i] for i in range(len(S))]
    M = S.astype(float).copy()
    np.fill_diagonal(M, -9)
    while len(g) > 1:
        i, j = np.unravel_index(M.argmax(), M.shape)
        if M[i, j] < corte:
            break
        i, j = min(i, j), max(i, j)
        a, b = len(g[i]), len(g[j])
        M[i] = (a * M[i] + b * M[j]) / (a + b)
        M[:, i] = M[i]
        M[i, i] = -9
        M = np.delete(np.delete(M, j, 0), j, 1)
        g[i] += g.pop(j)
    return g


def acierto(vs: list[dict], S: np.ndarray, corte: float) -> tuple[float, int]:
    """¿Repetir un tema que funcionó en OTROS canales ayuda? Solo mira vídeos anteriores de otros canales."""
    y = np.array([math.log2(max(v["x"], .02)) for v in vs])
    can = np.array([v["canal_id"] for v in vs])
    dia = np.array([v["dias"] if v.get("dias") is not None else np.nan for v in vs])
    pred, real = [], []
    for i in range(len(vs)):
        ok = (can != can[i]) & (S[i] >= corte)
        if not np.isnan(dia[i]):
            ok &= dia > dia[i]
        if ok.sum() >= 2:
            pred.append(y[ok].mean()); real.append(y[i])
    return (spearman(np.array(pred), np.array(real)) if len(pred) >= 30 else 0.0), len(pred)


def etiqueta(ts: list[str], fondo: Counter, n: int) -> str:
    """Palabras que distinguen al grupo del resto del nicho, con sus tildes."""
    import re
    c = Counter(w for t in ts for w in contenido(t) if w not in GENERICAS and not w.isdigit() and len(w) > 2)
    top = sorted(c, key=lambda w: -(c[w] / len(ts)) * math.log((n + 1) / (fondo[w] + .5)))
    top = [w for w in top if c[w] >= min(2, len(ts))][:3]
    formas = Counter(w.lower() for t in ts for w in re.findall(r"\w+", t))
    out = []
    for w in top:
        f = [x for x in formas if palabras(x) and raiz(palabras(x)[0]) == w and x not in VACIAS]
        out.append(max(f, key=lambda x: formas[x]) if f else w)
    return " · ".join(out)


def huecos(frases: list[str], idioma: str, pat) -> list[dict]:
    """Búsquedas del tema que tu vídeo no cubre: cuánto rinden y cuántos títulos responden justo a eso."""
    def medir(f):
        try:
            top = [v for v in yt.quitar(yt.buscar(f, idioma), pat) if v["dias"]][:10]
        except Exception as e:  # noqa: BLE001
            log(f"[youtube] «{f}»: {str(e)[:60]}")
            return None
        if len(top) < 4:
            return None
        c = contenido(f)
        return {"frase": f, "visitas_dia": round(statistics.median(v["vistas"] / max(v["dias"], 1) for v in top), 1),
                "la_llevan": round(sum(c <= contenido(v["titulo"]) for v in top) / len(top), 2),
                "ejemplo": max(top, key=lambda v: v["vistas"] / max(v["dias"], 1))["titulo"]}
    with ThreadPoolExecutor(4) as ex:
        r = [x for x in ex.map(medir, frases) if x]
    return sorted(r, key=lambda x: -math.log1p(x["visitas_dia"]) * (1.3 - x["la_llevan"]))


def temas(inv: dict, mes: list[dict], texto_video: str) -> dict:
    """Agrupa lo que peta en la competencia y ordena los temas por fuerza, actualidad y canales que lo confirman."""
    todos = {v["id"]: v for v in mes + inv.get("nuevos", []) + inv["corpus"] if v.get("x")}
    vs = list(todos.values())
    if len(vs) < 40:
        return {"temas": [], "r": 0.0, "n": 0, "motivo": "muy pocos vídeos de la competencia"}
    mio = [inv["tema"] + ". " + texto_video[:300]] + inv["semillas"]
    prop = inv.get("propio", [])
    E = _vectores([v["titulo"] for v in vs] + mio + [v["titulo"] for v in prop])
    if E is None:
        return {"temas": [], "r": 0.0, "n": 0, "motivo": "no se pudo cargar el modelo de significado"}
    V, Mi, Pr = E[:len(vs)], E[len(vs):len(vs) + len(mio)], E[len(vs) + len(mio):]
    S = V @ V.T
    corte = .42
    r, n = acierto(vs, S, corte)
    cal = [i for i, v in enumerate(vs) if v["x"] >= BUENO and v["vistas"] >= 1000 and (v.get("dias") or 0) <= 400]
    cal = sorted(cal, key=lambda i: -math.log2(vs[i]["x"]) * _peso(vs[i]))[:160]
    fondo = Counter(w for v in vs for w in contenido(v["titulo"]))
    out = []
    for g in agrupar(S[np.ix_(cal, cal)], corte) if cal else []:
        ids = [cal[k] for k in g]
        cen = V[ids].mean(0)
        cen /= np.linalg.norm(cen) + 1e-9
        sim = V @ cen
        cerca = [i for i in range(len(vs)) if sim[i] >= .5 or i in ids]
        canales = {vs[i]["canal_id"] for i in ids}
        rec = [i for i in cerca if vs[i].get("dias") is not None and vs[i]["dias"] <= 60]
        tasa = sum(vs[i]["x"] >= BUENO for i in cerca) / len(cerca)
        mejor = sorted(ids, key=lambda i: -min(vs[i]["x"], 15) * _peso(vs[i]))
        fuerza = statistics.mean(sorted((min(math.log2(vs[i]["x"]), 4) * _peso(vs[i]) for i in ids), reverse=True)[:3])
        nota = fuerza * (1 + .6 * math.log2(len(canales))) * (.5 + tasa)
        cm = float((Mi @ cen).max())
        out.append({"tema": etiqueta([vs[i]["titulo"] for i in ids], fondo, len(vs)) if len(ids) > 1 else vs[ids[0]]["titulo"], "nota": nota, "canales": len(canales),
                    "petan": len(ids), "intentos": len(cerca), "tasa": round(tasa, 2), "recientes": len(rec),
                    "cercania": round(cm, 2), "ya_hecho": [prop[k]["titulo"] for k in np.argsort(-(Pr @ cen))[:2] if Pr[k] @ cen >= .5] if len(Pr) else [],
                    "videos": [{k: vs[i].get(k) for k in ("id", "titulo", "canal", "vistas", "dias", "x", "short")} for i in mejor[:5]]})
    if out:
        top = max(t["nota"] for t in out)
        for t in out:
            t["nota"] = round(100 * t["nota"] / top)
            t["confianza"] = "confirmado" if t["canales"] >= 3 else "prometedor" if t["canales"] == 2 else "apuesta"
            t["relacion"] = "mismo tema que tu vídeo" if t["cercania"] >= .6 else "parecido a tu vídeo" if t["cercania"] >= .35 else "otro tema de tu nicho"
    out.sort(key=lambda t: -t["nota"])
    return {"temas": out, "r": round(r, 2), "n": n, "motivo": None}


def del_mes(consultas: list[str], inv: dict, idioma: str, corto: bool) -> list[dict]:
    """Lo más visto del último mes en tu nicho, también de canales que no estaban en la muestra."""
    if corto:
        return []                                            # el buscador no da fecha ni canal de los Shorts
    def una(q):
        try:
            return yt.buscar(q, idioma, filtro=yt.ESTE_MES)
        except Exception as e:  # noqa: BLE001
            log(f"[youtube] mes «{q}»: {str(e)[:60]}")
            return []
    with ThreadPoolExecutor(3) as ex:
        vistos = {v["id"]: v for r in ex.map(una, consultas) for v in r if v["dias"] is not None and v["dias"] <= 45 and v["vistas"] >= 1000}
    med = {r["canal_id"]: r["mediana"] for r in inv["canales_todos"]}
    falta = [c for c, _ in Counter({v["canal_id"]: v["vistas"] for v in vistos.values() if v["canal_id"] not in med}).most_common(24)]
    def canal(c):
        try:
            l = yt.videos_canal(f"channel/{c}", False, idioma)
            return l if l and yt._idioma_ok([v["titulo"] for v in l], idioma) else []
        except Exception:  # noqa: BLE001
            return []
    with ThreadPoolExecutor(4) as ex:
        for l in ex.map(canal, falta):
            if l:
                med[l[0]["canal_id"]] = l[0]["mediana"]
    pat = yt.de_fuera(inv.get("pais"), inv.get("excluir", []))
    return [{**v, "mediana": med[v["canal_id"]], "x": round(v["vistas"] / max(med[v["canal_id"]], 1), 2)}
            for v in vistos.values() if med.get(v["canal_id"], 0) >= 100
            and not (pat and pat.search(plano(v["titulo"]))) and not yt.RARO.search(v["titulo"].lower())]


def analizar(inv: dict, texto: str, idioma: str, corto: bool) -> dict:
    mes = del_mes(list(dict.fromkeys(inv["nicho"] + inv["semillas"]))[:8], inv, idioma, corto)
    d = temas(inv, mes, texto)
    pat = yt.de_fuera(inv.get("pais"), inv.get("excluir", []))
    d["mes"] = sorted(mes, key=lambda v: -v["x"])[:12]
    d["huecos"] = huecos([f["frase"] for f in inv["no_cubiertas"] if not (pat and pat.search(plano(f["frase"])))][:10], idioma, pat)[:8]
    return d


def unicos(ts: list[dict], n: int) -> list[dict]:
    """Los n mejores sin repetir el mismo ejemplo con otro nombre."""
    out: list[dict] = []
    for t in ts:
        if all(parecido(t["videos"][0]["titulo"], o["videos"][0]["titulo"]) < .6 for o in out):
            out.append(t)
    return out[:n]
