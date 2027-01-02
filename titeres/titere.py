"""Títere recortable (cutout) a partir de una hoja de piezas con fondo magenta.
Cada pieza: región en la hoja + punto de pivote. El esqueleto se anima por código."""
import math, json
import numpy as np, skia
from PIL import Image
from recortar import alfa_magenta

SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)

class Hoja:
    def __init__(self, ruta):
        rgba = alfa_magenta(np.asarray(Image.open(ruta).convert("RGB")))
        self.img = skia.Image.fromarray(np.ascontiguousarray(rgba), colorType=skia.kRGBA_8888_ColorType,
                                        alphaType=skia.kUnpremul_AlphaType).withDefaultMipmaps()

    def pieza(self, c, reg, piv, x=0, y=0, rot=0, s=1.0, sx=1.0, sy=1.0, alpha=255):
        """dibuja la región `reg` con su pivote `piv` en (x,y) del lienzo actual"""
        x0, y0, x1, y1 = reg; ax, ay = piv
        c.save(); c.translate(x, y); c.rotate(rot); c.scale(s * sx, s * sy)
        p = skia.Paint(AntiAlias=True)
        if alpha < 255: p.setAlphaf(alpha / 255)
        c.drawImageRect(self.img, skia.Rect(x0, y0, x1, y1), skia.Rect(x0 - ax, y0 - ay, x1 - ax, y1 - ay), SAMP, p)
        c.restore()

class Titere:
    """Rig frontal: torso (raíz) → cabeza (cara: ojos, pupilas, cejas, boca) y antebrazos → manos."""
    def __init__(self, hoja, rig):
        self.h = Hoja(hoja); self.r = rig

    def _c(self, k):
        r = self.r[k]; x0, y0, x1, y1 = r["reg"]
        return r["reg"], r.get("piv", ((x0 + x1) / 2, (y0 + y1) / 2))

    def _brazo(self, c, lado, ang, mano, s):
        """ang: dirección del antebrazo en grados (90 = colgando hacia abajo)"""
        R = self.r
        codo = R["torso"]["codo_" + lado]
        fa = R["antebrazo_" + lado]
        (ex, ey), (wx, wy) = fa["codo"], fa["muneca"]
        L = math.hypot(wx - ex, wy - ey)
        self.h.pieza(c, fa["reg"], (ex, ey - fa.get("dentro", 0)), codo[0], codo[1], ang - 90)
        L += fa.get("dentro", 0)
        L2 = L - fa.get("solape", 22)
        mx = codo[0] + L2 * math.cos(math.radians(ang)); my = codo[1] + L2 * math.sin(math.radians(ang))
        m = R["manos"][mano]
        self.h.pieza(c, m["reg"], m["muneca"], mx, my, ang - m["dir"], s=m.get("s", 1))

    def dibujar(self, c, x, y, esc, st):
        """st: dict con cabeza_rot, cabeza_dx/dy, resp (0..1), ojos (0 abiertos..1 cerrados),
        mirar (-1..1, -1..1), cejas (-1..1), boca (clave), brazo_izq/der (ang), mano_izq/der (clave)"""
        R = self.r; T = R["torso"]
        c.save(); c.translate(x, y); c.scale(esc, esc)
        nx, ny = T["cuello"]
        c.translate(-nx, -ny)                                  # origen en la base del cuello
        resp = st.get("resp", 0)
        # brazos detrás del torso (el puño de la manga los tapa)
        self._brazo(c, "izq", st.get("brazo_izq", 95), st.get("mano_izq", "abierta_izq_baja"), 1)
        self._brazo(c, "der", st.get("brazo_der", 85), st.get("mano_der", "abierta_der_baja"), 1)
        tx0, ty0, tx1, ty1 = T["reg"]
        # torso: respira escalando un poco desde la cintura
        self.h.pieza(c, T["reg"], ((tx0 + tx1) / 2, ty1), (tx0 + tx1) / 2, ty1, st.get("torso_rot", 0),
                     sx=1 + .006 * resp, sy=1 + .012 * resp)
        # cabeza
        H = R["cabeza"]; hx, hy = H["piv"]
        c.save()
        c.translate(nx + st.get("cabeza_dx", 0), ny - 14 * resp + st.get("cabeza_dy", 0))
        c.rotate(max(-2.5, min(2.5, st.get("cabeza_rot", 0))))
        c.translate(-hx, -hy)
        self.h.pieza(c, H["reg"], (hx, hy), hx, hy)
        giro = 0  # sin pseudo-giro: deformaba la cara                          # pseudo-giro: la cara se desplaza
        F = R["cara"]; fs = F["esc"]
        for k in ("cicatriz",):
            if k in R: self.h.pieza(c, R[k]["reg"], self._c(k)[1], R[k]["pos"][0] + giro * .8, R[k]["pos"][1], s=R[k]["s"])
        mx, my = st.get("mirar", (0, 0))
        oj = st.get("ojos", 0)
        for lado in ("izq", "der"):
            ox, oy = F["ojo_" + lado]; ox += giro
            if oj < .5:
                sy = 1 - 1.6 * oj
                self.h.pieza(c, *self._c("ojo_" + lado), ox, oy, s=fs, sy=max(.15, sy))
                if sy > .35:
                    self.h.pieza(c, *self._c("pupila_" + lado), ox + mx * 14 * fs * 2, oy + my * 10 * fs * 2 + 4,
                                 s=fs, sy=min(1, sy * 1.1))
            else:
                self.h.pieza(c, *self._c("cerrado_" + lado), ox, oy + 6, s=fs)
            bx, by = F["ceja_" + lado]
            self.h.pieza(c, *self._c("ceja_" + lado), bx + giro, by - 14 * st.get("cejas", 0),
                         rot=(1 if lado == "izq" else -1) * (8 * st.get("ceno", 0) - F.get("ceja_base", 0)), s=fs)
        # nariz: trazo simple como en el dibujo original
        nx2, ny2 = F["nariz"]; nx2 += giro * 1.2
        pth = skia.Path(); pth.moveTo(nx2 - 2, ny2 - 26); pth.cubicTo(nx2 - 10, ny2 - 8, nx2 - 14, ny2 + 4, nx2 + 4, ny2 + 6)
        c.drawPath(pth, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=5, StrokeCap=skia.Paint.kRound_Cap, Color=skia.ColorSetRGB(25, 20, 20)))
        bx, by = F["boca"]
        b = st.get("boca", "cerrada")
        self.h.pieza(c, *self._c("boca_" + b), bx + giro, by, s=fs * R["bocas_esc"].get(b, 1))
        if "tubo" in R:
            tb = R["tubo"]; self.h.pieza(c, tb["reg"], self._c("tubo")[1], tb["pos"][0] + giro * .6, tb["pos"][1], s=tb["s"], sx=tb.get("sx", 1), sy=tb.get("sy", 1))
        pe = R["pelo"]; self.h.pieza(c, pe["reg"], self._c("pelo")[1], pe["pos"][0] + giro * .3, pe["pos"][1], s=pe.get("s", 1))
        c.restore()
        c.restore()
