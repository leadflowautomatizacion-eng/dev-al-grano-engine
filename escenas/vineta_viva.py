"""Viñeta viva: anima una ilustración fija como un títere (estilo Live2D sobre una imagen).
- Parpadeo: genera texturas de ojo medio cerrado y cerrado (relleno de piel + línea de pestañas).
- Deformación por malla: «asas» con caída gaussiana que desplazan zonas (respiración, pelo, brazos, piernas, cabeza).
"""
import math
import numpy as np, cv2, skia

def texturas_parpadeo(ruta, ojos, grosor=7):
    """ojos: [(cx, cy, rx, ry)]. Devuelve [abierto, medio, cerrado] como skia.Image (RGBA)."""
    bgr = cv2.imread(ruta, cv2.IMREAD_UNCHANGED)
    if bgr.shape[2] == 3: bgr = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
    res = [bgr]
    for fase in ("medio", "cerrado"):
        im = bgr.copy()
        m = _mascara(im.shape, ojos, fase).astype(np.float32) / 255
        m = cv2.GaussianBlur(m, (0, 0), 2.2)[..., None]
        relleno = im[..., :3].astype(np.float32).copy()
        for cx, cy, rx, ry in ojos:                        # piel: mediana de un anillo alrededor del ojo
            yy, xx = np.ogrid[:im.shape[0], :im.shape[1]]
            d = ((xx - cx) / (rx * 1.6)) ** 2 + ((yy - cy) / (ry * 2.0)) ** 2
            ring = (d > .75) & (d < 1.0)
            px = im[..., :3][ring].astype(np.float32)
            lum = px.mean(1); px = px[lum > np.percentile(lum, 50)]
            piel = np.median(px, 0)
            x0, x1 = int(cx - rx * 1.3), int(cx + rx * 1.3); y0, y1 = int(cy - ry * 1.5), int(cy + ry * 1.5)
            g = np.linspace(.95, 1.02, y1 - y0)[:, None, None]          # párpado algo más oscuro arriba
            relleno[y0:y1, x0:x1] = piel * g
        im[..., :3] = (im[..., :3] * (1 - m) + relleno * m).astype(np.uint8)
        for cx, cy, rx, ry in ojos:
            yl = cy + (ry * .15 if fase == "cerrado" else -ry * .05)
            curva = 1 if fase == "cerrado" else -1            # cerrado: arco hacia abajo; medio: párpado pesado
            pts = np.array([(cx + rx * u, yl + curva * ry * .35 * (1 - u * u)) for u in np.linspace(-1, 1, 24)], np.int32)
            g = max(2, int(grosor * rx / 85))
            cv2.polylines(im, [pts], False, (25, 18, 20, 255), g, cv2.LINE_AA)
            cv2.line(im, tuple(pts[-1]), (int(cx + rx * 1.12), int(yl - ry * .22)), (25, 18, 20, 255), max(1, g - 1), cv2.LINE_AA)
        res.append(im)
    return [skia.Image.fromarray(cv2.cvtColor(i, cv2.COLOR_BGRA2RGBA), colorType=skia.kRGBA_8888_ColorType) for i in res]

def _mascara(shape, ojos, fase):
    m = np.zeros(shape[:2], np.uint8)
    for cx, cy, rx, ry in ojos:
        cv2.ellipse(m, (int(cx), int(cy)), (int(rx * 1.08), int(ry * 1.12)), 0, 0, 360, 255, -1)
        if fase == "medio": m[int(cy):, int(cx - rx - 2):int(cx + rx + 2)] = 0
    return m

def nivel_parpadeo(t, semilla=0, periodo=3.2):
    """0 abierto, 1 medio, 2 cerrado"""
    rnd = np.random.default_rng(semilla); tt = 0.0
    while tt < t + 1:
        tt += periodo * rnd.uniform(.55, 1.35)
        d = t - tt
        if 0 <= d < .05 or .17 <= d < .24: return 1
        if .05 <= d < .17: return 2
    return 0

class Vineta:
    def __init__(self, texturas, nx=56, ny=32):
        self.tex = texturas; w, h = texturas[0].width(), texturas[0].height(); self.w, self.h = w, h
        xs, ys = np.meshgrid(np.linspace(0, w, nx + 1), np.linspace(0, h, ny + 1))
        self.gx, self.gy = xs.ravel(), ys.ravel()
        self.uv = [skia.Point(float(x), float(y)) for x, y in zip(self.gx, self.gy)]
        idx = []
        for j in range(ny):
            for i in range(nx):
                a = j * (nx + 1) + i; b = a + 1; c = a + nx + 1; d = c + 1
                idx += [a, b, c, b, d, c]
        self.idx = idx
        self.shaders = [t.makeShader(skia.TileMode.kClamp, skia.TileMode.kClamp, skia.SamplingOptions(skia.FilterMode.kLinear)) for t in texturas]

    def profundidad(self, npy):
        """mapa de profundidad (0 lejos .. 1 cerca) muestreado en los vértices: cámara 2.5D"""
        d = np.load(npy).astype(np.float32)
        xi = np.clip(self.gx.astype(int), 0, d.shape[1] - 1); yi = np.clip(self.gy.astype(int), 0, d.shape[0] - 1)
        self.prof = d[yi, xi]
        return self

    def dibujar(self, c, asas, t, zoom, cx, cy, dx=0, dy=0, rot=0, W=1920, H=1080, parpadeo=0, alpha=255, cam3d=None):
        """asas: [(x, y, radio, fn(t)->(ddx, ddy) | ('rot', ang_fn))] en píxeles de la imagen.
        cam3d=(px, py, dolly): lo cercano se desplaza px/py más que lo lejano y se acerca más con el dolly."""
        X, Y = self.gx.copy(), self.gy.copy()
        if cam3d is not None and hasattr(self, "prof"):
            px, py, dol = cam3d; d = self.prof - .35
            X = X + d * px; Y = Y + d * py
            X = cx + (X - cx) * (1 + dol * np.maximum(d, -.2)); Y = cy + (Y - cy) * (1 + dol * np.maximum(d, -.2))
        for hx, hy, r, fn in asas:
            wgt = np.exp(-((self.gx - hx) ** 2 + (self.gy - hy) ** 2) / (2 * r * r))
            v = fn(t)
            if v[0] == "rot":                              # giro alrededor del asa (brazos, cabeza)
                a = v[1]; ox, oy = v[2], v[3]
                px, py = self.gx - ox, self.gy - oy
                X += wgt * (px * math.cos(a) - py * math.sin(a) - px); Y += wgt * (px * math.sin(a) + py * math.cos(a) - py)
            else:
                X += wgt * v[0]; Y += wgt * v[1]
        s = W / self.w * zoom
        hw, hh = W / 2 / s, H / 2 / s
        cx = min(max(cx, hw), self.w - hw); cy = min(max(cy, hh), self.h - hh)
        pts = [skia.Point(float(x), float(y)) for x, y in zip(X, Y)]
        vt = skia.Vertices(skia.Vertices.kTriangles_VertexMode, pts, self.uv, None, self.idx)
        p = skia.Paint(Shader=self.shaders[parpadeo], AntiAlias=True); p.setAlpha(alpha)
        c.save(); c.translate(W / 2 + dx, H / 2 + dy); c.rotate(rot); c.scale(s, s); c.translate(-cx, -cy)
        c.drawVertices(vt, p); c.restore()
