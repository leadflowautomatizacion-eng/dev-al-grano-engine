"""Estilo «plano con borde de luz» (vector moderno, como el vídeo de referencia) sobre el rig de motor.py.

Cada personaje = Personaje (esqueleto e IK) + Diseno (cabeza, ropa, colores).
Se dibuja en su propia capa para añadir: borde de luz cálida en el lado iluminado y sombra suave.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import skia

from motor import (H, W, P, Personaje, Pose, clamp, col, lerp, lerp2, linear, noise, radial)

CREMA = "#FFE2B0"


@dataclass
class Diseno:
    nombre: str
    cabeza: str = "carbon"      # carbon | pompa | farol | saco | espiga | taco
    piel: str = "#141216"
    ojo: str = "#FFE9C2"
    pupila: str = "#141216"
    ropa: str = "#D9482B"       # sudadera / chaqueta
    ropa2: str = "#A8321C"      # sombra de la ropa
    pantalon: str = "#141216"
    mano: str = "#141216"
    prenda: str = "sudadera"    # sudadera | chaqueta | anorak | gabardina
    pelo: str = ""              # "" | despeinado | coleta | canoso
    extras: tuple = ()          # tubo, mochila, arnes, cicatriz, maletin
    escala: float = 1.0
    manga: float = 27           # grosor de brazo
    pierna: float = 17


class Figura:
    def __init__(self, d: Diseno):
        self.d = d
        s = d.escala
        self.rig = Personaje(d.nombre, s)
        if d.cabeza == "espiga":
            self.rig.TORSO, self.rig.TH, self.rig.SH, self.rig.UA, self.rig.FA, self.rig.R = 160, 112, 112, 86, 80, 44
        elif d.cabeza == "saco":
            self.rig.TORSO, self.rig.TH, self.rig.SH, self.rig.UA, self.rig.FA, self.rig.R = 120, 70, 70, 62, 58, 80
        elif d.cabeza in ("pompa", "farol", "taco"):
            self.rig.R = 70
        else:
            self.rig.R = 72
        self.rig.NECK = 4 if d.cabeza != "espiga" else 14
        if d.nombre == "vera":
            self.rig.TH, self.rig.SH, self.rig.TORSO = self.rig.TH * .78, self.rig.SH * .78, self.rig.TORSO * .92
            self.rig.R *= 1.12

    # ───────── dibujo ─────────
    def draw(self, c: skia.Canvas, p: Pose, luz=(1.0, -0.6), borde=CREMA, borde_px=4.0, sombra_suelo=None):
        """Dibuja con borde de luz (silueta desplazada en color crema) y la figura encima."""
        d, s = self.d, self.d.escala
        j = self.rig.joints(p)
        if sombra_suelo is not None:
            gx, gy = (j["lf"][0] + j["rf"][0]) / 2, sombra_suelo
            alt = max(0.0, gy - max(j["lf"][1], j["rf"][1]))
            k = clamp(1 - alt / 400)
            c.drawOval(skia.Rect(gx - 80 * s * k, gy - 10 * s * k, gx + 80 * s * k, gy + 10 * s * k),
                       P("#000000", int(110 * k), blur=10))
        ox, oy = luz[0] * borde_px * s, luz[1] * borde_px * s
        # pasada 1: silueta en color de borde (desplazada hacia la luz)
        c.save()
        c.translate(ox, oy)
        self._todo(c, j, p, plano=borde)
        c.restore()
        # pasada 2: figura
        self._todo(c, j, p, plano=None)
        return j

    def _todo(self, c, j, p, plano=None):
        d, s = self.d, self.d.escala
        F = lambda colr: plano or colr
        f = p.facing
        # pierna y brazo lejanos
        self._pierna(c, j["hip"], j["lk"], j["lf"], p, F(self._osc(d.pantalon, .75)), plano)
        self._brazo(c, j["sh"], j["le"], j["lh"], F(d.ropa2), F(self._osc(d.mano, .8)), lejos=True, plano=plano)
        if "mochila" in d.extras:
            self._mochila(c, j, p, plano)
        if d.cabeza != "saco":
            self._capucha(c, j, p, plano)
        self._torso(c, j, p, plano)
        self._pierna(c, j["hip"], j["rk"], j["rf"], p, F(d.pantalon), plano)
        if "maletin" in d.extras:
            self._maletin(c, j["rh"], plano)
        self._brazo(c, j["sh"], j["re"], j["rh"], F(d.ropa), F(d.mano), lejos=False, plano=plano)
        self._cabeza(c, j, p, plano)

    @staticmethod
    def _osc(h, k):
        h = h.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        return "#%02x%02x%02x" % (int(r * k), int(g * k), int(b * k))

    def _tubo(self, c, a, b, e, w, colr):
        pth = skia.Path()
        pth.moveTo(*a)
        # codo/rodilla redondeados: curva que pasa por b
        m1, m2 = lerp2(a, b, .78), lerp2(b, e, .22)
        pth.lineTo(*m1)
        pth.quadTo(*b, *m2)
        pth.lineTo(*e)
        c.drawPath(pth, P(colr, stroke=w))

    def _brazo(self, c, sh, el, hd, colr, mano, lejos, plano):
        d, s = self.d, self.d.escala
        k = .88 if lejos else 1
        self._tubo(c, sh, el, lerp2(el, hd, .8), d.manga * s * k, colr)
        if not plano:
            # pliegue/línea interior del brazo (como en la referencia)
            ang = math.atan2(hd[1] - el[1], hd[0] - el[0])
            nx, ny = -math.sin(ang), math.cos(ang)
            off = d.manga * s * .28
            pth = skia.Path()
            pth.moveTo(el[0] + nx * off, el[1] + ny * off)
            pth.lineTo(*lerp2((el[0] + nx * off, el[1] + ny * off), (hd[0] + nx * off, hd[1] + ny * off), .72))
            c.drawPath(pth, P("#141216", 150, stroke=2.6 * s))
        self._mano(c, el, hd, mano, s * (0.95 if lejos else 1))

    def _mano(self, c, el, hd, colr, s):
        ang = math.atan2(hd[1] - el[1], hd[0] - el[0])
        c.save()
        c.translate(*hd)
        c.rotate(math.degrees(ang))
        c.drawRoundRect(skia.Rect(-6 * s, -14 * s, 22 * s, 14 * s), 13 * s, 13 * s, P(colr))
        c.drawRoundRect(skia.Rect(-2 * s, -21 * s, 12 * s, -6 * s), 7 * s, 7 * s, P(colr))
        c.restore()

    def _pierna(self, c, hip, kn, ft, p, colr, plano):
        d, s = self.d, self.d.escala
        self._tubo(c, hip, kn, ft, d.pierna * s, colr)
        f = p.facing
        ang = 0 if p.foot_ground else math.atan2(ft[1] - kn[1], ft[0] - kn[0]) - math.pi / 2
        c.save()
        c.translate(*ft)
        c.rotate(math.degrees(ang))
        rr = skia.Rect(-10 * s, -9 * s, 30 * s, 9 * s) if f > 0 else skia.Rect(-30 * s, -9 * s, 10 * s, 9 * s)
        c.drawRoundRect(rr, 9 * s, 9 * s, P(plano or self._osc(d.pantalon, .8) if plano else "#0d0c0f"))
        c.restore()

    def _frame_torso(self, j):
        a, b = j["sh"], j["hip"]
        ang = math.atan2(b[1] - a[1], b[0] - a[0]) - math.pi / 2
        ca, sa = math.cos(ang), math.sin(ang)
        return (lambda x, y: (a[0] + x * ca - y * sa, a[1] + x * sa + y * ca)), math.hypot(b[0] - a[0], b[1] - a[1])

    def _torso(self, c, j, p, plano):
        d, s = self.d, self.d.escala
        tf, ln = self._frame_torso(j)
        f = p.facing
        if d.cabeza == "saco":
            return self._torso_saco(c, j, p, plano)
        larga = d.prenda == "gabardina"
        w0, w1 = 40 * s, (50 if not larga else 58) * s
        L = ln + (18 * s if d.prenda in ("sudadera", "anorak") else 8 * s) + (self.rig.L(self.rig.TH) * .8 if larga else 0)
        if larga:
            sw = (j["rf"][0] - j["lf"][0]) * .1
        else:
            sw = 0
        pth = skia.Path()
        pth.moveTo(*tf(-w0 + 6 * s, -10 * s))
        pth.quadTo(*tf(-w0 - 4 * s, -6 * s), *tf(-w0 - 2 * s, 14 * s))
        pth.lineTo(*tf(-w1 + min(0, sw), L))
        pth.quadTo(*tf(0, L + 6 * s), *tf(w1 + max(0, sw), L))
        pth.lineTo(*tf(w0 + 2 * s, 14 * s))
        pth.quadTo(*tf(w0 + 4 * s, -6 * s), *tf(w0 - 6 * s, -10 * s))
        pth.close()
        if plano:
            c.drawPath(pth, P(plano))
            return
        c.drawPath(pth, P(d.ropa))
        # sombra lateral (lado contrario a la luz) para dar volumen
        c.save()
        c.clipPath(pth, doAntiAlias=True)
        sh = skia.Path()
        sh.moveTo(*tf(-f * w1 * 1.2, -20 * s))
        sh.lineTo(*tf(-f * w0 * .35, -20 * s))
        sh.quadTo(*tf(-f * w1 * .55, L * .5), *tf(-f * w1 * .3, L + 10 * s))
        sh.lineTo(*tf(-f * w1 * 1.2, L + 10 * s))
        sh.close()
        c.drawPath(sh, P(d.ropa2, 200))
        if d.prenda == "sudadera":
            for dx in (-9, 9):  # cordones
                x = dx * s + f * 6 * s
                c.drawLine(*tf(x, 8 * s), *tf(x + dx * .2 * s, 52 * s), P("#F4E6D3", stroke=4 * s))
                c.drawCircle(*tf(x + dx * .2 * s, 54 * s), 3.2 * s, P("#F4E6D3"))
            pk = skia.Path()  # bolsillo canguro
            pk.moveTo(*tf(-30 * s, L - 46 * s))
            pk.lineTo(*tf(30 * s, L - 46 * s))
            pk.lineTo(*tf(38 * s, L - 6 * s))
            pk.lineTo(*tf(-38 * s, L - 6 * s))
            pk.close()
            c.drawPath(pk, P(d.ropa2, 160))
            c.drawLine(*tf(-42 * s, L - 4 * s), *tf(42 * s, L - 4 * s), P(d.ropa2, stroke=7 * s))
        elif d.prenda in ("chaqueta", "anorak"):
            c.drawLine(*tf(f * 4 * s, 4 * s), *tf(f * 4 * s, L), P(self._osc(d.ropa, .6), stroke=3.5 * s))
            c.drawLine(*tf(-46 * s, L - 5 * s), *tf(46 * s, L - 5 * s), P(d.ropa2, stroke=8 * s))
            if d.prenda == "anorak":
                for yy in (30, 60, 90):
                    c.drawLine(*tf(-44 * s, yy * s), *tf(44 * s, yy * s), P(d.ropa2, 130, stroke=3 * s))
        elif larga:
            lp = skia.Path()
            lp.moveTo(*tf(-30 * s, -8 * s))
            lp.lineTo(*tf(f * 6 * s, 70 * s))
            lp.lineTo(*tf(30 * s, -8 * s))
            c.drawPath(lp, P(d.ropa2, stroke=6 * s))
            c.drawLine(*tf(-50 * s, ln - 6 * s), *tf(50 * s, ln - 6 * s), P(self._osc(d.ropa, .55), stroke=9 * s))
            c.drawLine(*tf(f * 6 * s, 70 * s), *tf(f * 6 * s, L), P(d.ropa2, stroke=3 * s))
        if "arnes" in d.extras:
            c.drawLine(*tf(-34 * s, -4 * s), *tf(26 * s, ln * .85), P("#2a2a2e", stroke=7 * s))
            c.drawLine(*tf(34 * s, -4 * s), *tf(-26 * s, ln * .85), P("#2a2a2e", stroke=7 * s))
            c.drawRoundRect(skia.Rect(*tf(-9 * s, ln * .42), *[v + 18 * s for v in tf(-9 * s, ln * .42)]), 3, 3,
                            P("#b8bec7"))
        c.restore()

    def _torso_saco(self, c, j, p, plano):
        """Cabeza y cuerpo en una sola pieza (cápsula), con la ropa pintada abajo."""
        d, s = self.d, self.d.escala
        tf, ln = self._frame_torso(j)
        R = self.rig.L(self.rig.R)
        top = -ln * .05
        pth = skia.Path()
        pth.addRRect(skia.RRect.MakeRectXY(skia.Rect(-R, top - R * 1.2, R, ln + 14 * s), R, R))
        c.save()
        a = j["sh"]
        b = j["hip"]
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) - 90
        c.translate(*a)
        c.rotate(ang)
        if plano:
            c.drawPath(pth, P(plano))
            c.restore()
            return
        c.drawPath(pth, P(d.piel))
        c.clipPath(pth, doAntiAlias=True)
        c.drawRect(skia.Rect(-R * 1.1, ln * .32, R * 1.1, ln + 20 * s), P(d.ropa))
        c.drawRect(skia.Rect(-R * 1.1, ln * .32, R * 1.1, ln * .32 + 9 * s), P(d.ropa2))
        f = p.facing
        c.drawRect(skia.Rect(-f * R * 1.1, ln * .32, -f * R * .35, ln + 20 * s), P(d.ropa2, 150))
        c.restore()

    def _capucha(self, c, j, p, plano):
        d, s = self.d, self.d.escala
        if d.prenda not in ("sudadera", "anorak"):
            return
        hx, hy = j["neck"]
        f = p.facing
        rr = skia.Rect(hx - f * 30 * s - 34 * s, hy - 34 * s, hx - f * 30 * s + 34 * s, hy + 20 * s)
        c.drawOval(rr, P(plano or d.ropa2))

    def _mochila(self, c, j, p, plano):
        d, s = self.d, self.d.escala
        tf, ln = self._frame_torso(j)
        f = p.facing
        x = -f * 48 * s
        rr = [tf(x - 24 * s, 6 * s), tf(x + 24 * s, ln * .8)]
        pth = skia.Path()
        pth.addRRect(skia.RRect.MakeRectXY(skia.Rect(min(rr[0][0], rr[1][0]), min(rr[0][1], rr[1][1]),
                                                     max(rr[0][0], rr[1][0]), max(rr[0][1], rr[1][1])), 14 * s, 14 * s))
        c.drawPath(pth, P(plano or "#3E6E8E"))

    def _maletin(self, c, hd, plano):
        s = self.d.escala
        rr = skia.Rect(hd[0] - 34 * s, hd[1] + 14 * s, hd[0] + 34 * s, hd[1] + 62 * s)
        if plano:
            c.drawRoundRect(rr, 7 * s, 7 * s, P(plano))
            return
        c.drawRoundRect(rr, 7 * s, 7 * s, P(shader=linear((0, rr.top()), (0, rr.bottom()), [col("#E3E8EE"), col("#8E98A4")])))
        c.drawLine(rr.left(), rr.centerY(), rr.right(), rr.centerY(), P("#6b7480", stroke=3 * s))
        c.drawRoundRect(skia.Rect(hd[0] - 12 * s, hd[1] + 2 * s, hd[0] + 12 * s, hd[1] + 16 * s), 5 * s, 5 * s,
                        P("#3a3f47", stroke=4 * s))

    # ───────── cabezas ─────────
    def _cabeza(self, c, j, p, plano):
        d, s = self.d, self.d.escala
        R = self.rig.L(self.rig.R)
        hx, hy = j["head"]
        c.save()
        c.translate(hx, hy)
        c.rotate(math.degrees(j["ha"]))
        f = p.facing
        k = d.cabeza
        if d.pelo == "coleta":
            self._coleta(c, R, p, plano)
        if k == "saco":
            # la cabeza es la parte alta de la cápsula: solo la cara
            if not plano:
                self._cara(c, R, p)
                self._rasgos(c, R, p)
            c.restore()
            return
        if plano:
            shape = self._forma(R)
            c.drawPath(shape, P(plano))
            if d.pelo == "despeinado":
                self._pelo(c, R, f, plano)
            c.restore()
            return
        if k == "pompa":
            # burbuja de cristal: interior oscuro translúcido, brillo y reflejos
            c.drawCircle(0, 0, R, P(shader=radial(-.3 * R, -.35 * R, R * 1.3,
                                                  [col("#cfe8ff", 90), col("#5b7fa6", 120), col("#1b2433", 235)], [0, .5, 1])))
            c.drawCircle(0, 0, R, P("#e8f6ff", 200, stroke=3.5 * s))
            c.drawArc(skia.Rect(-.8 * R, -.82 * R, .5 * R, .4 * R), 195, 70, False, P("#ffffff", 210, stroke=.09 * R))
            c.drawCircle(.45 * R, -.5 * R, .07 * R, P("#ffffff", 230))
        elif k == "farol":
            # cabeza que da luz (farolillo): halo y núcleo cálido
            c.drawCircle(0, 0, R * 2.3, P(shader=radial(0, 0, R * 2.3, [col("#ffb347", 110), col("#ffb347", 0)]),
                                          blend=skia.BlendMode.kScreen))
            c.drawCircle(0, 0, R, P(shader=radial(-.15 * R, -.2 * R, R * 1.05,
                                                  [col("#fff6d8"), col("#ffd27a"), col("#f29a2e")], [0, .6, 1])))
            for yy in (-.55, 0, .55):  # varillas del farolillo
                c.drawLine(-math.sqrt(max(0, 1 - yy * yy)) * R, yy * R, math.sqrt(max(0, 1 - yy * yy)) * R, yy * R,
                           P("#d27a1c", 120, stroke=2.2 * s))
        elif k == "taco":
            pth = self._forma(R)
            c.drawPath(pth, P(d.piel))
            c.drawPath(pth, P(self._osc(d.ropa, .7), stroke=4 * s))
        else:  # carbon / espiga
            c.drawPath(self._forma(R), P(d.piel))
        if d.pelo == "despeinado":
            self._pelo(c, R, f, None)
        if d.pelo == "canoso":
            c.drawArc(skia.Rect(-1.02 * R, -1.02 * R, 1.02 * R, 1.02 * R), 200 if f > 0 else 250, 90, False,
                      P("#b9c0c8", stroke=.16 * R))
        self._cara(c, R, p)
        self._rasgos(c, R, p)
        c.restore()

    def _forma(self, R):
        pth = skia.Path()
        if self.d.cabeza == "taco":
            pth.addRRect(skia.RRect.MakeRectXY(skia.Rect(-R, -R * .9, R, R * .9), R * .45, R * .45))
        elif self.d.cabeza == "espiga":
            pth.addOval(skia.Rect(-R * .9, -R * 1.15, R * .9, R * 1.0))
        else:
            pth.addCircle(0, 0, R)
        return pth

    def _cara(self, c, R, p):
        d, s, f = self.d, self.d.escala, p.facing
        k = d.cabeza
        fx = f * p.turn * .3 * R
        y0 = -.05 * R if k != "saco" else -.1 * R
        if k == "saco":
            y0 = -.45 * R
        gap = .27 * R * (1 - .3 * p.turn)
        er = .19 * R if k != "espiga" else .2 * R
        ojo, pup = d.ojo, d.pupila
        if k == "farol":
            ojo, pup = "#3a1e0e", "#fff1cf"
        if k == "pompa":
            ojo, pup = "#ffffff", "#15202e"
        lx, ly = p.look
        for i, ex in enumerate((fx - gap, fx + gap)):
            lejos = (i == 0 and f > 0) or (i == 1 and f < 0)
            rx = er * (.86 if lejos and p.turn > .4 else 1)
            ry = er * p.eye_open * max(.08, 1 - p.blink)
            c.drawOval(skia.Rect(ex - rx, y0 - ry, ex + rx, y0 + ry), P(ojo))
            if p.blink < .55:
                pr = er * .45
                px, py = ex + (lx * .45 + f * .15) * er, y0 + ly * .4 * er
                c.save()
                c.clipPath(skia.Path().addOval(skia.Rect(ex - rx, y0 - ry, ex + rx, y0 + ry)), doAntiAlias=True)
                c.drawCircle(px, py, pr, P(pup))
                c.restore()
            # párpado superior según emoción (enfado/cansancio)
            if p.brow < -.2 and p.blink < .5:
                lid = skia.Path()
                inner = 1 if ex > fx else -1
                lid.moveTo(ex - rx * 1.2, y0 - ry * 1.3)
                lid.lineTo(ex + rx * 1.2, y0 - ry * 1.3)
                lid.lineTo(ex + rx * 1.2 * -inner * -1, y0 - ry * (1 + p.brow))
                lid.close()
            # ceja
            if d.cabeza in ("espiga", "taco", "pompa", "farol") or abs(p.brow) > .15 or p.brow_up > .2:
                by = y0 - er * p.eye_open - .16 * R - p.brow_up * .1 * R
                inner = 1 if ex > fx else -1
                t = p.brow * .1 * R
                bc = ojo if k == "carbon" else ("#2a1d18" if k != "farol" else "#5a2c0e")
                if k == "pompa":
                    bc = "#e8f6ff"
                c.drawLine(ex - inner * .16 * R, by + t, ex + inner * .14 * R, by - t * .25,
                           P(bc, stroke=(.075 if k != "espiga" else .1) * R))
        # boca
        mx, my = fx + f * .03 * R, y0 + .42 * R
        mc = d.ojo if k in ("carbon", "saco") else ("#3a1e0e" if k == "farol" else ("#ffffff" if k == "pompa" else "#2a1d18"))
        if p.mouth < .06:
            w = (.15 + .08 * p.mouth_w) * R
            pth = skia.Path()
            pth.moveTo(mx - w, my - p.smile * .06 * R)
            pth.quadTo(mx, my + p.smile * .14 * R, mx + w, my - p.smile * .06 * R)
            c.drawPath(pth, P(mc, stroke=.065 * R))
        else:
            w = (.08 + .12 * p.mouth_w) * R
            h = (.05 + .22 * p.mouth) * R
            rr = skia.Rect(mx - w, my - h * .4, mx + w, my + h * .6)
            c.drawOval(rr, P("#5a1620" if k not in ("carbon", "saco") else "#2b0d10"))
            c.drawOval(rr, P(mc, stroke=.05 * R))
            if p.mouth > .35:
                c.save()
                c.clipPath(skia.Path().addOval(rr), doAntiAlias=True)
                c.drawOval(skia.Rect(mx - w * .7, my + h * .15, mx + w * .7, my + h), P("#c8505c"))
                c.restore()

    def _rasgos(self, c, R, p):
        d, s, f = self.d, self.d.escala, p.facing
        fx = f * p.turn * .3 * R
        y0 = -.05 * R if d.cabeza != "saco" else -.45 * R
        if "tubo" in d.extras:
            tp = skia.Path()
            tp.moveTo(fx + f * .02 * R, y0 + .24 * R)
            tp.quadTo(fx - f * .15 * R, y0 + .3 * R, -f * .55 * R, y0 + .2 * R)
            c.drawPath(tp, P("#9cc9dc", 220, stroke=2.6 * s))
        if "cicatriz" in d.extras:
            c.drawLine(fx + f * .05 * R, y0 - .6 * R, fx + f * .24 * R, y0 - .46 * R, P("#c0485a", stroke=3.5 * s))

    def _pelo(self, c, R, f, plano):
        pth = skia.Path()
        k = 1.0 if self.d.cabeza != "espiga" else .9
        a0 = 200 if f > 0 else 215
        pts = []
        for i in range(10):
            a = math.radians(a0 + i * 14)
            rr = R * (1.0 if i % 2 else 1.17) * k
            pts.append((math.cos(a) * rr - f * .06 * R, math.sin(a) * rr))
        pth.moveTo(*pts[0])
        for q in pts[1:]:
            pth.lineTo(*q)
        pth.quadTo(f * .1 * R, -.62 * R, *pts[0])
        c.drawPath(pth, P(plano or ("#0b0a0d" if self.d.cabeza != "carbon" else "#2a2530")))

    def _coleta(self, c, R, p, plano):
        f, sw = p.facing, p.hair
        pth = skia.Path()
        x0, y0 = -f * .7 * R, -.55 * R
        pth.moveTo(x0, y0 - .16 * R)
        pth.cubicTo(x0 - f * .7 * R, y0 - .12 * R, x0 - f * (.85 + .2 * sw) * R, y0 + .6 * R,
                    x0 - f * (.5 + .35 * sw) * R, y0 + 1.2 * R)
        pth.cubicTo(x0 - f * (.55 + .1 * sw) * R, y0 + .55 * R, x0 - f * .32 * R, y0 + .22 * R, x0, y0 + .16 * R)
        pth.close()
        c.drawPath(pth, P(plano or "#2a1d18"))
