"""Aprende qué títulos y miniaturas superan a la mediana de su canal, y se valida con canales no vistos."""
from __future__ import annotations

import re
import time

import os

import numpy as np
from PIL import Image

from .texto import log
from .yt import CACHE

RASGOS_TITULO = {
    "cifra": r"\d", "dinero": r"[$€]|\b(dólares|euros|dinero|precio|cuesta|pagar|factura|millones|sueldo|salario)\b",
    "gratis": r"\b(gratis|gratuit\w+|free|sin pagar)\b", "pregunta": r"[¿?]", "exclamación": r"[¡!]",
    "aviso o pérdida": r"\b(no|nunca|deja|dejes|error(es)?|trampa|peligro|cuidado|adiós|fin|muerte|muere|mentira|problema|"
                       r"nadie|peor|prohibid\w+|ocult\w+|secreto\w*|verdad|oscur\w+|never|stop|secret|hidden|dark)\b",
    "cómo / tutorial": r"\b(cómo|tutorial|curso|guía|paso a paso|aprende|how to)\b",
    "por qué": r"\b(por qué|why)\b", "experiencia propia": r"\b(he|probé|hice|mi|mis|me|i|my)\b",
    "habla al espectador": r"\b(tu|tus|te|ti|tienes|puedes|necesitas|deberías|your?)\b",
    "comparativa": r"\bvs\.?\b|\bcontra\b|\bmejor que\b|\balternativa",
    "novedad": r"\b(nuev[oa]s?|acaba\w*|ya|ahora|202[5-9]|por fin|new)\b",
    "superlativo": r"\b(mejor(es)?|top|más|increíble|brutal|definitiv\w+|best|most)\b",
    "dos partes (: | –)": r"[:|–—]|\s-\s", "MAYÚSCULAS": None, "corto (≤45)": None, "largo (>65)": None,
    "emoji": r"[\U0001F000-\U0001FAFF☀-➿]"}
TENSION = re.compile("|".join(RASGOS_TITULO[k] for k in ("aviso o pérdida", "dinero", "cifra", "pregunta", "gratis", "por qué")), re.I)


def rasgos(t: str) -> np.ndarray:
    f = {k: float(bool(re.search(p, t, re.I))) for k, p in RASGOS_TITULO.items() if p}
    f["MAYÚSCULAS"] = float(bool(re.search(r"\b[A-ZÁÉÍÓÚÑ]{5,}\b", t)))
    f["corto (≤45)"], f["largo (>65)"] = float(len(t) <= 45), float(len(t) > 65)
    return np.array([f[k] for k in RASGOS_TITULO])


class Incrustador:
    """Embeddings en CPU, con caché. Si no se puede bajar el modelo, devuelve None y se usan solo rasgos."""
    _vivos: dict = {}

    def __init__(self, tipo: str):
        self.tipo = tipo
        self.f = CACHE / f"vec_{tipo}.npz"
        self.mem, self.ultimo = {}, 0.0
        if self.f.is_file():
            try:
                with np.load(self.f, allow_pickle=False) as z:
                    self.mem = dict(zip(z["k"].tolist(), z["v"]))
            except Exception:  # noqa: BLE001
                log("[modelo] caché dañada: se rehace")

    def _modelo(self):
        if self.tipo not in self._vivos:
            try:
                from fastembed import ImageEmbedding, TextEmbedding
                self._vivos[self.tipo] = (TextEmbedding("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
                                          if self.tipo == "texto" else ImageEmbedding("Qdrant/clip-ViT-B-32-vision"))
            except Exception as e:  # noqa: BLE001
                log(f"[modelo] sin modelo de {self.tipo} ({str(e)[:70]}): se usan solo reglas y rasgos")
                self._vivos[self.tipo] = None
        return self._vivos[self.tipo]

    def __call__(self, claves: list[str], cosas: list | None = None, guardar: bool = True) -> np.ndarray | None:
        cosas = cosas if cosas is not None else claves
        falta = [i for i, k in enumerate(claves) if k not in self.mem]
        if falta:
            m = self._modelo()
            if m is None:
                return None
            for i, v in zip(falta, m.embed([cosas[i] for i in falta], batch_size=32)):
                self.mem[claves[i]] = np.asarray(v, dtype=np.float32)
            if guardar and time.time() - self.ultimo > 15:            # el archivo entero pesa: no reescribirlo en cada llamada
                self.ultimo = time.time()
                CACHE.mkdir(parents=True, exist_ok=True)
                tmp = self.f.with_name(f"{self.f.stem}_{os.getpid()}.npz")      # si se corta a medias, no estropea lo guardado
                np.savez(tmp, k=np.array(list(self.mem)), v=np.stack(list(self.mem.values())))
                tmp.replace(self.f)
        return np.stack([self.mem[k] for k in claves])


def _rangos(x):
    _, inv, n = np.unique(x, return_inverse=True, return_counts=True)
    return (np.cumsum(n) - (n - 1) / 2)[inv]


def spearman(a, b) -> float:
    a, b = _rangos(np.asarray(a)), _rangos(np.asarray(b))
    return 0.0 if a.std() == 0 or b.std() == 0 else float(np.corrcoef(a, b)[0, 1])


class Modelo:
    LAM = 3000.0

    def __init__(self, X: np.ndarray | None, filas: list[dict]):
        self.ok, self.r, self.error = False, 0.0, 0.0
        g = np.array([f["canal_id"] for f in filas])
        if X is None or len(filas) < 150 or len(set(g)) < 8:
            return
        y = np.clip(np.log2([max(f["x"], 1e-3) for f in filas]), -3, 4)
        edad = np.log1p(np.array([f["dias"] or 0 for f in filas], dtype=float))[:, None]
        self.g = g
        X, y, edad = self._dentro(X.astype(float)), self._dentro(y[:, None])[:, 0], self._dentro(edad)
        if (edad ** 2).sum() > 1e-6:                        # un vídeo viejo acumula más: se descuenta
            y = y - edad[:, 0] * (edad[:, 0] @ y) / (edad ** 2).sum()
        self.y = y
        self.sd = X.std(0) + 1e-6 if X.shape[1] < 60 else np.full(X.shape[1], X.std() + 1e-9)
        X = X / self.sd
        cs, rs = np.array(sorted(set(g))), []
        for s in range(2):
            p = np.random.default_rng(s).permutation(cs)
            for k in range(5):
                te = np.isin(g, p[k::5])
                q = X[te] @ self._w(X[~te], y[~te])
                rs += [spearman(q[g[te] == c], y[te][g[te] == c]) for c in p[k::5]]
        self.r, self.error = float(np.mean(rs)), float(np.std(rs) / len(cs) ** .5)
        self.w = self._w(X, y)
        self.escala = float((X @ self.w).std()) or 1.0
        self.ok = True

    def _dentro(self, X):
        X = X.copy()
        for k in set(self.g):
            X[self.g == k] -= X[self.g == k].mean(0)
        return X

    def _w(self, X, y):
        return np.linalg.solve(X.T @ X + self.LAM * np.eye(X.shape[1]), X.T @ y)

    @property
    def peso(self) -> float:
        """Cuánto manda en la nota: 0 si no se distingue del azar; 50 % como máximo, con correlación ≥ 0.25."""
        return round(.5 * min(self.r / .25, 1), 2) if self.ok and self.r > self.error else 0.0

    def comparar(self, X: np.ndarray | None) -> np.ndarray | None:
        """0-100 entre los candidatos de ESTE vídeo (50 = la media de todos ellos)."""
        if not self.ok or X is None or not len(X):
            return None
        p = X / self.sd @ self.w
        return 50 + 50 * np.tanh((p - p.mean()) / self.escala / 1.5)


def efectos(filas: list[dict], m: Modelo) -> list[dict]:
    if not m.ok:
        return []
    F, out = np.array([rasgos(f["titulo"]) for f in filas]), []
    for j, k in enumerate(RASGOS_TITULO):
        con, sin = m.y[F[:, j] > .5], m.y[F[:, j] <= .5]
        if min(len(con), len(sin)) < 25:
            continue
        d, e = con.mean() - sin.mean(), (con.var() / len(con) + sin.var() / len(sin)) ** .5
        out.append({"rasgo": k, "efecto_pct": round(100 * (2 ** d - 1)), "min_pct": round(100 * (2 ** (d - 1.96 * e) - 1)),
                    "max_pct": round(100 * (2 ** (d + 1.96 * e) - 1)), "n": int(len(con)),
                    "claro": bool(abs(d) > 3 * e)})         # 3 errores: con 18 rasgos, alguno pasaría el 95 % por azar
    return sorted(out, key=lambda r: -r["efecto_pct"])


def titulos_x(ts: list[str], guardar: bool = True) -> np.ndarray:
    R = np.array([rasgos(t) for t in ts])
    E = Incrustador("texto")(ts, guardar=guardar)
    return R if E is None else np.hstack([R / 2.2, E / .05])    # escalas comparables: rasgos 0/1 y embedding ~0,05


def imagenes_x(ims: list[Image.Image], claves: list[str], guardar: bool = True) -> np.ndarray | None:
    return Incrustador("imagen")(claves, [i.convert("RGB").resize((320, int(320 * i.height / i.width))) for i in ims], guardar)
