"""Recorta hojas de personaje con fondo magenta: quita el fondo (con limpieza del borde rosa)
y separa cada figura en su PNG con transparencia.
uso: python titeres/recortar.py hoja.jpg salida_dir [prefijo]"""
import sys, os
import numpy as np
from PIL import Image

def alfa_magenta(rgb):
    """Separa cada píxel en (color del dibujo, alfa) suponiendo mezcla lineal con magenta #FF00FF."""
    p = rgb.astype(np.float32)
    r, g, b = p[..., 0], p[..., 1], p[..., 2]
    m = np.minimum(r, b) - g                       # cantidad de magenta mezclada
    a = np.clip(1 - (m - 18) / 215, 0, 1)
    a[a < 0.08] = 0
    K = np.array([255, 0, 255], np.float32)
    c = (p - (1 - a)[..., None] * K) / np.maximum(a, 1e-3)[..., None]
    return np.dstack([c.clip(0, 255), a * 255]).astype(np.uint8)

def tramos(mask1d, minimo, hueco):
    """tramos ocupados de un perfil 1D, uniendo huecos pequeños"""
    idx = np.where(mask1d)[0]
    if not len(idx): return []
    res, ini, prev = [], idx[0], idx[0]
    for i in idx[1:]:
        if i - prev > hueco:
            res.append((ini, prev + 1)); ini = i
        prev = i
    res.append((ini, prev + 1))
    return [t for t in res if t[1] - t[0] >= minimo]

def recortar(ruta, salida, prefijo=None):
    os.makedirs(salida, exist_ok=True)
    prefijo = prefijo or os.path.splitext(os.path.basename(ruta))[0]
    rgba = alfa_magenta(np.asarray(Image.open(ruta).convert("RGB")))
    op = rgba[..., 3] > 128
    piezas = []
    for fi, (y0, y1) in enumerate(tramos(op.any(1), 80, 25)):
        fila = op[y0:y1]
        for ci, (x0, x1) in enumerate(tramos(fila.any(0), 60, 12)):
            sub = op[y0:y1, x0:x1]
            ys = np.where(sub.any(1))[0]
            a, b = y0 + ys[0], y0 + ys[-1] + 1
            p = 6
            box = (max(0, x0 - p), max(0, a - p), min(rgba.shape[1], x1 + p), min(rgba.shape[0], b + p))
            img = Image.fromarray(rgba[box[1]:box[3], box[0]:box[2]])
            n = f"{prefijo}_{fi}_{ci}.png"
            img.save(os.path.join(salida, n)); piezas.append((n, box))
    return piezas

if __name__ == "__main__":
    for n, b in recortar(*sys.argv[1:]): print(n, b)
