"""Vuelo de cámara a partir de pocas imágenes reales.

Cada píxel de Blender trae su distancia exacta. Con ella se coloca en 3D y se vuelve a mirar desde la cámara de cada
fotograma. Es geometría, no IA: no puede inventar edificios. Lo que ninguna imagen real vio queda como hueco y se mide."""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from numba import njit


@njit(cache=True, nogil=True, fastmath=True)
def _dibujar(X, Y, Z, W, H, rotura):
    """Malla de la imagen de origen vista desde otra cámara. Devuelve profundidad y de qué píxel sale cada uno."""
    h, w = Z.shape
    zb = np.full((H, W), np.float32(1e9))
    U = np.full((H, W), np.float32(-1))
    V = np.full((H, W), np.float32(-1))
    for j in range(h - 1):
        for i in range(w - 1):
            for k in range(2):
                if k == 0:
                    j0, i0, j1, i1, j2, i2 = j, i, j, i + 1, j + 1, i
                else:
                    j0, i0, j1, i1, j2, i2 = j + 1, i + 1, j + 1, i, j, i + 1
                z0, z1, z2 = Z[j0, i0], Z[j1, i1], Z[j2, i2]
                mn, mx = min(z0, z1, z2), max(z0, z1, z2)
                if mn <= 1e-3:
                    continue
                x0, y0, x1, y1, x2, y2 = X[j0, i0], Y[j0, i0], X[j1, i1], Y[j1, i1], X[j2, i2], Y[j2, i2]
                ax, bx = min(x0, x1, x2), max(x0, x1, x2)
                ay, by = min(y0, y1, y2), max(y0, y1, y2)
                if bx < 0 or by < 0 or ax > W - 1 or ay > H - 1:
                    continue
                if mx > mn * (1 + rotura) and (bx - ax > 1.6 or by - ay > 1.6):   # borde de un objeto: no estirar
                    continue
                d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                if d <= 1e-9:                  # de espaldas o degenerado
                    continue
                for y in range(max(0, int(np.ceil(ay - 1e-3))), min(H - 1, int(np.floor(by + 1e-3))) + 1):
                    for x in range(max(0, int(np.ceil(ax - 1e-3))), min(W - 1, int(np.floor(bx + 1e-3))) + 1):
                        b = ((x - x0) * (y2 - y0) - (x2 - x0) * (y - y0)) / d
                        c = ((x1 - x0) * (y - y0) - (x - x0) * (y1 - y0)) / d
                        a = 1 - b - c
                        if a < -2e-3 or b < -2e-3 or c < -2e-3:
                            continue
                        iz = a / z0 + b / z1 + c / z2
                        z = 1 / iz
                        if z < zb[y, x]:
                            zb[y, x] = z
                            U[y, x] = (a * i0 / z0 + b * i1 / z1 + c * i2 / z2) * z
                            V[y, x] = (a * j0 / z0 + b * j1 / z1 + c * j2 / z2) * z
    return zb, U, V


def mirar(ori: dict, z: np.ndarray, des: dict, tam: tuple[int, int], rotura=.06):
    """La imagen de la cámara «ori», con profundidad z, vista desde «des»."""
    h, w = z.shape
    i, j = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    T = (np.linalg.inv(np.array(des["mundo"])) @ np.array(ori["mundo"])).astype(np.float32)
    x, y = (i + .5 - ori["cx"]) / ori["fx"] * z, -(j + .5 - ori["cy"]) / ori["fy"] * z
    px, py, pz = (T[k, 0] * x + T[k, 1] * y - T[k, 2] * z + T[k, 3] for k in range(3))
    d = -pz
    s = np.maximum(d, 1e-3)
    X = (des["cx"] + des["fx"] * px / s - .5).astype(np.float32)
    Y = (des["cy"] - des["fy"] * py / s - .5).astype(np.float32)
    return _dibujar(X, Y, np.where(d > 1e-3, d, 0).astype(np.float32), *tam, rotura)


def huecos(cam: dict, z: np.ndarray, fuentes: list) -> float:
    """Parte del fotograma que ninguna imagen real vio."""
    h, w = z.shape
    visto = np.zeros((h, w), bool)
    for c, zf in fuentes:
        zb, _, _ = mirar(c, zf, cam, (w, h), .15)
        visto |= np.abs(zb - z) < .08 * z
    return 1 - float(cv2.morphologyEx(visto.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)).mean())


def falta_en(cam: dict, zb: np.ndarray, ok: np.ndarray, otra: dict, zo: np.ndarray) -> np.ndarray:
    """Píxeles que en la otra imagen real no existían: allí se ve más lejos a través de ellos. Es cambio de verdad, no tapado."""
    h, w = zb.shape
    i, j = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    z = np.where(ok, zb, 1).astype(np.float32)
    T = (np.linalg.inv(np.array(otra["mundo"])) @ np.array(cam["mundo"])).astype(np.float32)
    x, y = (i + .5 - cam["cx"]) / cam["fx"] * z, -(j + .5 - cam["cy"]) / cam["fy"] * z
    px, py, pz = (T[k, 0] * x + T[k, 1] * y - T[k, 2] * z + T[k, 3] for k in range(3))
    s = np.maximum(-pz, 1e-3)
    X, Y = otra["cx"] + otra["fx"] * px / s - .5, otra["cy"] - otra["fy"] * py / s - .5
    cerca = cv2.remap(cv2.erode(np.minimum(zo, 1e6).astype(np.float32), np.ones((3, 3))), X.astype(np.float32), Y.astype(np.float32), cv2.INTER_NEAREST, borderValue=0)
    m = (ok & (zb < 1e5) & (cerca > s * 1.012 + .05)).astype(np.uint8)
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0


def alzar(cam: dict, zb: np.ndarray, m: np.ndarray, s: float) -> np.ndarray:
    """Cuánto se ve de lo nuevo en el momento s (0-1). Lo grande sube desde abajo, como una obra; lo pequeño se funde."""
    h, w = zb.shape
    i, j = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    M = np.array(cam["mundo"], np.float32)
    alto = M[2, 0] * (i + .5 - cam["cx"]) / cam["fx"] * zb - M[2, 1] * (j + .5 - cam["cy"]) / cam["fy"] * zb - M[2, 2] * zb + M[2, 3]
    g = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, et, st, _ = cv2.connectedComponentsWithStats(g, connectivity=8)
    v = np.where(m, s * s * (3 - 2 * s), 0).astype(np.float32)
    for k in range(1, n):
        x, y, a, b, area = st[k]
        if area < w * h * 1.5e-4:
            continue
        c = (slice(y, y + b), slice(x, x + a))
        q = (et[c] == k) & m[c]
        if q.sum() < 50:
            continue
        lo, hi = np.percentile(alto[c][q], (1, 99.5))
        borde = max(.04 * (hi - lo), .05)
        v[c][q] = np.clip((lo + (hi - lo + borde) * s - alto[c][q]) / borde, 0, 1)
    return np.where(m, cv2.GaussianBlur(v, (3, 3), .8), cv2.GaussianBlur(v, (3, 3), .8) * .5)


def alisar(z: np.ndarray) -> np.ndarray:
    """En humo, polvo y follaje la distancia salta de un píxel a otro y deja puntos sueltos. Ahí, y solo ahí, manda la mediana."""
    g = (1 / np.maximum(z, 1e-3)).astype(np.float32)
    m = cv2.medianBlur(g, 5)
    raro = np.abs(g - m) > .03 * np.maximum(m, 1e-6)
    iguales = sum(np.abs(np.roll(g, (i, j), (0, 1)) - g) < .02 * g for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j)
    suelto = raro & (iguales < 2)              # un alminar o un mástil de un píxel sí tiene vecinos iguales
    zona = cv2.dilate((cv2.blur(raro.astype(np.float32), (11, 11)) > .14).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    return np.where(zona, 1 / cv2.medianBlur(m, 5), np.where(suelto, 1 / m, z)).astype(np.float32)


def nitidez(im: np.ndarray) -> float:
    return float(cv2.Laplacian(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.CV_32F).var())


def enfocar(im: np.ndarray, meta: float) -> np.ndarray:
    """Recolocar píxeles ablanda. Devuelve la nitidez justa de las imágenes reales: sin esto el vídeo «late» en cada una."""
    x = im.astype(np.float32)
    d = x - cv2.GaussianBlur(x, (0, 0), .8)
    lx, ld = (cv2.Laplacian(cv2.cvtColor(q, cv2.COLOR_BGR2GRAY), cv2.CV_32F) for q in (x, d))
    v, w = float(lx.var()), float(ld.var())
    c = float(((lx - lx.mean()) * (ld - ld.mean())).mean())
    if meta <= v or w <= 1e-6:
        return im
    k = min((-c + (c * c + w * (meta - v)) ** .5) / w, .6)
    return np.clip(x + k * d + .5, 0, 255).astype(np.uint8)


class Vuelo:
    def __init__(self, carpeta: Path):
        self.d = Path(carpeta)
        self.cams = {c["f"]: c for c in json.loads((self.d / "camaras.json").read_text())}
        self.plan = json.loads((self.d / "plan.json").read_text())
        self.claves, self._c = self.plan["claves"], {}

    def clave(self, f):
        if f not in self._c:
            for k in sorted(self._c, key=lambda k: abs(k - f))[3:]:
                del self._c[k]
            self._c[f] = (cv2.imread(str(self.d / f"{f:06d}.png")), alisar(np.load(self.d / f"{f:06d}.npy").astype(np.float32)))
        return self._c[f]

    def fotograma(self, f: int, sin=()) -> tuple[np.ndarray, float]:
        if self.plan.get("todo"):
            return cv2.imread(str(self.d / f"{f:06d}.png")), 0.
        ks = [k for k in self.claves if k not in sin]
        if f in ks:
            return self.clave(f)[0], 0.
        a, b = max([k for k in ks if k < f], default=ks[0]), min([k for k in ks if k > f], default=ks[-1])
        capas = []
        for k in dict.fromkeys((a, b)):
            img, z = self.clave(k)
            h, w = z.shape
            zb, U, V = mirar(self.cams[k], z, self.cams[f], (w, h))
            col = cv2.remap(img, U, V, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            capas.append([col, zb, U >= 0, 1 - abs(k - f) / max(1, b - a), k, None])
        if len(capas) == 2:                   # lo que nace o desaparece entre las dos: que entre poco a poco, no de golpe
            for c, o in (capas, capas[::-1]):
                c[5] = falta_en(self.cams[f], c[1], c[2], self.cams[o[4]], self.clave(o[4])[1])
        nuevo = [c[5] if c[5] is not None else np.zeros(c[1].shape, bool) for c in capas]
        zmin = np.minimum.reduce([np.where(c[2] & ~q, c[1], 1e9) for c, q in zip(capas, nuevo)])
        zmin = np.where(zmin > 1e8, np.minimum.reduce([np.where(c[2], c[1], 1e9) for c in capas]), zmin)
        num, den = np.zeros((*zmin.shape, 3), np.float32), np.zeros(zmin.shape, np.float32)
        if len(capas) == 2:                   # el borde de lo nuevo es de un píxel y se escapa
            for k, o in ((0, 1), (1, 0)):
                cerca = cv2.dilate(nuevo[k].astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
                nuevo[k] |= cerca & capas[k][2] & capas[o][2] & (capas[k][1] < capas[o][1] * .985)
            zmin = np.minimum.reduce([np.where(c[2] & ~q, c[1], 1e9) for c, q in zip(capas, nuevo)])
            zmin = np.where(zmin > 1e8, np.minimum.reduce([np.where(c[2], c[1], 1e9) for c in capas]), zmin)
        solo = [c[2] & ~q for c, q in zip(capas, nuevo)]
        nadie = ~np.logical_or.reduce(solo)
        for (col, zb, ok, p, _, _), v in zip(capas, solo):    # manda lo que está delante; si coinciden, se mezclan según cercanía
            q = np.where((v | (nadie & ok)) & (zb <= zmin * 1.03 + .02), p, 0).astype(np.float32)
            num += col * q[..., None]
            den += q
        for (col, zb, ok, p, _, _), nv in zip(capas, nuevo):
            m = nv & ~nadie & (zb < zmin * .995)
            if m.any():
                s = float(np.clip((p - .1) / .8, 0, 1))
                m = alzar(self.cams[f], zb, m, s)[..., None]
                num = (num / np.maximum(den, 1e-6)[..., None] * (1 - m) + col * m) * den[..., None]
        falta = den <= 0
        out = np.clip(num / np.maximum(den, 1e-6)[..., None], 0, 255).astype(np.uint8)
        if falta.any():                       # grietas de un píxel: se cierran con el vecino
            out = cv2.inpaint(out, falta.astype(np.uint8), 2, cv2.INPAINT_TELEA)
        # contornos dentados: solo en el borde entre objetos, media suave como la que hace Blender
        g = np.where(zmin > 1e8, 0, 1 / zmin)
        borde = (cv2.dilate(g, np.ones((3, 3))) > 1.06 * cv2.erode(g, np.ones((3, 3)))).astype(np.float32)
        borde = (cv2.blur(borde, (3, 3)) * .8)[..., None]
        out = (out * (1 - borde) + cv2.GaussianBlur(out, (3, 3), .8) * borde + .5).astype(np.uint8)
        u = sum(c[3] * nitidez(self.clave(c[4])[0]) for c in capas) / max(1e-6, sum(c[3] for c in capas))
        return enfocar(out, u), float(falta.mean())


def camaras_entre(reales: list[dict], ts: list[float]) -> dict:
    """Cámaras para instantes sin render: curva suave por las reales (posición, giro y lente)."""
    from scipy.interpolate import CubicSpline
    from scipy.spatial.transform import Rotation, RotationSpline
    reales = sorted(reales, key=lambda c: c["f"])
    f, M = np.array([c["f"] for c in reales], float), np.array([c["mundo"] for c in reales])
    if len(f) < 2:
        return {reales[0]["f"]: reales[0]}
    esc = np.linalg.norm(M[:, :3, 0], axis=1)[:, None, None]
    pos, giro = CubicSpline(f, M[:, :3, 3]), RotationSpline(f, Rotation.from_matrix(M[:, :3, :3] / esc))
    lente = CubicSpline(f, np.array([[c[k] for k in ("fx", "fy", "cx", "cy")] for c in reales]))
    sal = {}
    for t in ts:
        t = round(t) if abs(t - round(t)) < 1e-6 else t
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = giro(t).as_matrix(), pos(t)
        sal[t] = {"f": t, "mundo": m.tolist(), **dict(zip(("fx", "fy", "cx", "cy"), map(float, lente(t))))}
    return {**sal, **{c["f"]: c for c in reales}}


def cambio(w: Vuelo, a: int, b: int) -> float:
    """Parte de la imagen que solo existe en una de las dos: cuanto más, más falta hace una real en medio."""
    (_, za), (_, zb) = w.clave(a), w.clave(b)
    ok = np.ones(za.shape, bool)
    return float(falta_en(w.cams[a], za, ok, w.cams[b], zb).mean() + falta_en(w.cams[b], zb, ok, w.cams[a], za).mean())


def peor_zona(a: np.ndarray, b: np.ndarray) -> float:
    """Mayor diferencia (0-255) en una casilla de 1/64 del ancho: delata un objeto que se ha movido aunque el resto sea igual."""
    t = (64, max(1, round(64 * a.shape[0] / a.shape[1])))
    x, y = (cv2.resize(i, t, interpolation=cv2.INTER_AREA).astype(np.float32) for i in (a, b))
    return float(np.abs(x - y).mean(2).max())


def parecido(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """PSNR y SSIM en luminancia."""
    a, b = (cv2.cvtColor(x, cv2.COLOR_BGR2GRAY).astype(np.float32) for x in (a, b))
    g = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)  # noqa: E731
    ma, mb = g(a), g(b)
    va, vb, ab = g(a * a) - ma ** 2, g(b * b) - mb ** 2, g(a * b) - ma * mb
    ss = ((2 * ma * mb + 6.5) * (2 * ab + 58.5)) / ((ma ** 2 + mb ** 2 + 6.5) * (va + vb + 58.5))
    return round(float(10 * np.log10(255 ** 2 / max(1e-6, ((a - b) ** 2).mean()))), 1), round(float(ss.mean()), 3)
