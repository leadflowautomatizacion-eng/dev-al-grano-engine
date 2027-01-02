"""Motor de animación stickman por código (skia + ffmpeg). Sin IA de vídeo, sin coste.

- Esqueleto articulado con cinemática inversa (manos y pies van a un punto; codos y rodillas se calculan).
- Todo depende del tiempo t (determinista): mismo t, mismo fotograma.
- Cara expresiva: ojos con parpadeo y mirada, cejas por emoción, boca sincronizada con la voz.
- Cámara con encuadre, zoom y temblor; luz, partículas, viñeta y grano.
"""
from __future__ import annotations

import math
import random
import subprocess
import wave
from dataclasses import dataclass, field

import numpy as np
import skia

W, H, FPS = 1920, 1080, 60
TF_BOLD = skia.Typeface("Inter", skia.FontStyle.Bold())


# ───────────────────────── utilidades de tiempo ─────────────────────────
def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def seg(t, t0, t1):
    return clamp((t - t0) / (t1 - t0)) if t1 != t0 else float(t >= t1)


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_io(x):
    x = clamp(x)
    return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def back_out(x, s=1.7):
    x = clamp(x) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def lerp(a, b, t):
    return a + (b - a) * t


def lerp2(p, q, t):
    return (lerp(p[0], q[0], t), lerp(p[1], q[1], t))


def noise(t, seed=0.0, oct=3):
    """Ruido suave (suma de senos con fases fijas) en [-1, 1]."""
    v, a, f, tot = 0.0, 1.0, 1.0, 0.0
    for i in range(oct):
        v += a * math.sin(t * f * 1.7 + seed * 12.9898 + i * 4.1) * math.cos(t * f * 0.83 + seed * 3.7 + i * 1.3)
        tot += a
        a *= .5
        f *= 2.13
    return v / tot * 1.6


def spring(t, t0, amp=1.0, freq=3.0, damp=4.0):
    """Rebote amortiguado que arranca en t0 (0 antes)."""
    if t < t0:
        return 0.0
    x = t - t0
    return amp * math.exp(-damp * x) * math.sin(2 * math.pi * freq * x)


def keys(t, kf, fn=ease_io):
    """Interpola una lista [(t, valor)] (valor número o tupla)."""
    if t <= kf[0][0]:
        return kf[0][1]
    for (t0, v0), (t1, v1) in zip(kf, kf[1:]):
        if t <= t1:
            u = fn(seg(t, t0, t1))
            if isinstance(v0, tuple):
                return tuple(lerp(a, b, u) for a, b in zip(v0, v1))
            return lerp(v0, v1, u)
    return kf[-1][1]


def col(h, a=255):
    h = h.lstrip("#")
    return skia.ColorSetARGB(a, int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def P(color="#000000", a=255, stroke=None, cap=True, blur=None, blend=None, shader=None):
    p = skia.Paint(AntiAlias=True, Color=col(color, a) if isinstance(color, str) else color)
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        if cap:
            p.setStrokeCap(skia.Paint.kRound_Cap)
            p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if blend:
        p.setBlendMode(blend)
    if shader:
        p.setShader(shader)
    return p


def radial(cx, cy, r, c0, c1=None, pos=None):
    return skia.GradientShader.MakeRadial(skia.Point(cx, cy), r, [c0, c1] if not isinstance(c0, list) else c0, pos)


def linear(p0, p1, colors, pos=None):
    return skia.GradientShader.MakeLinear([skia.Point(*p0), skia.Point(*p1)], colors, pos)


# ───────────────────────── cinemática inversa ─────────────────────────
def ik(a, tgt, l1, l2, bend):
    """Dos huesos: raíz a, objetivo tgt. bend=+1/-1 elige hacia dónde dobla la articulación."""
    dx, dy = tgt[0] - a[0], tgt[1] - a[1]
    d = math.hypot(dx, dy)
    d = max(abs(l1 - l2) + 1e-3, min(d, l1 + l2 - 1e-3))
    ang = math.atan2(dy, dx)
    cb = clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)
    j = ang - bend * math.acos(cb)
    b = (a[0] + l1 * math.cos(j), a[1] + l1 * math.sin(j))
    e = (a[0] + d * math.cos(ang), a[1] + d * math.sin(ang))
    return b, e


# ───────────────────────── personaje ─────────────────────────
@dataclass
class Pose:
    x: float = 960
    y: float = 800          # cadera
    lean: float = 0.0       # inclinación del tronco (rad, + = cabeza hacia la derecha)
    head: float = 0.0       # giro de cabeza (rad)
    facing: int = 1         # 1 derecha, -1 izquierda
    turn: float = 0.6       # 0 de frente, 1 de perfil (desplaza la cara)
    lh: tuple = (930, 800)  # objetivo mano izquierda (lado lejano)
    rh: tuple = (990, 800)  # mano derecha (lado cercano)
    lf: tuple = (945, 990)  # pie lejano
    rf: tuple = (975, 990)  # pie cercano
    elbow: int = 0          # 0 = automático (hacia atrás)
    knee: int = 0
    # cara
    eye_open: float = 1.0
    blink: float = 0.0
    look: tuple = (0.0, 0.0)
    brow: float = 0.0       # +1 preocupado/miedo, -1 enfadado
    brow_up: float = 0.0
    mouth: float = 0.0      # apertura 0..1
    mouth_w: float = 0.5    # ancho 0..1
    smile: float = 0.0
    breath: float = 0.0
    hair: float = 0.0       # balanceo de pelo/coleta
    foot_ground: bool = True
    extra: dict = field(default_factory=dict)


class Personaje:
    R, NECK, TORSO, UA, FA, TH, SH, LW = 66, 10, 138, 72, 68, 92, 92, 14

    def __init__(self, nombre, escala=1.0, rasgos=(), piel="#FFFFFF"):
        self.nombre, self.s, self.rasgos, self.piel = nombre, escala, set(rasgos), piel

    # longitudes escaladas
    def L(self, v):
        return v * self.s

    def hip_height(self):
        return self.L(self.TH + self.SH) * 0.965

    def joints(self, p: Pose):
        s = self.s
        spine = (math.sin(p.lean), -math.cos(p.lean))
        torso = self.L(self.TORSO) * (1 + 0.012 * p.breath)
        hip = (p.x, p.y)
        neck = (hip[0] + spine[0] * torso, hip[1] + spine[1] * torso)
        sh = (hip[0] + spine[0] * (torso - 8 * s), hip[1] + spine[1] * (torso - 8 * s))
        ha = p.lean + p.head
        hdir = (math.sin(ha), -math.cos(ha))
        head = (neck[0] + hdir[0] * self.L(self.NECK + self.R), neck[1] + hdir[1] * self.L(self.NECK + self.R))
        eb = p.elbow or -p.facing
        kb = p.knee or p.facing
        le, lhd = ik(sh, p.lh, self.L(self.UA), self.L(self.FA), eb)
        re_, rhd = ik(sh, p.rh, self.L(self.UA), self.L(self.FA), eb)
        lk, lft = ik(hip, p.lf, self.L(self.TH), self.L(self.SH), kb)
        rk, rft = ik(hip, p.rf, self.L(self.TH), self.L(self.SH), kb)
        return dict(hip=hip, neck=neck, sh=sh, head=head, ha=ha, le=le, lh=lhd, re=re_, rh=rhd,
                    lk=lk, lf=lft, rk=rk, rf=rft)

    # ── dibujo ──
    def draw(self, c: skia.Canvas, p: Pose, light=(1, -1)):
        j = self.joints(p)
        s, lw = self.s, self.LW * self.s
        far, near = "#1d2230", "#0a0a0c"
        r = self.rasgos
        if "backpack" in r:
            self._backpack(c, j, p)
        if "coat" in r or "anorak" in r:
            self._coat_back(c, j, p)
        # extremidades lejanas
        self._limb(c, j["hip"], j["lk"], j["lf"], lw, far)
        self._foot(c, j["lk"], j["lf"], p, far)
        self._limb(c, j["sh"], j["le"], j["lh"], lw, far, sleeve=self._sleeve())
        self._glove(c, j["le"], j["lh"], s, dark=True)
        # tronco
        c.drawLine(*j["hip"], *j["neck"], P(near, stroke=lw * 1.05))
        if "vest" in r:
            self._vest(c, j, p)
        if "coat" in r or "anorak" in r:
            self._coat_front(c, j, p)
        # extremidades cercanas
        self._limb(c, j["hip"], j["rk"], j["rf"], lw, near)
        self._foot(c, j["rk"], j["rf"], p, near)
        if "briefcase" in r:
            self._briefcase(c, j["rh"], p)
        self._limb(c, j["sh"], j["re"], j["rh"], lw, near, sleeve=self._sleeve())
        self._glove(c, j["re"], j["rh"], s)
        self._head(c, j, p, light)
        return j

    def _sleeve(self):
        if "coat" in self.rasgos:
            return "#7d858f"
        if "anorak" in self.rasgos:
            return "#8f959c"
        return None

    def _limb(self, c, a, b, e, lw, color, sleeve=None):
        path = skia.Path()
        path.moveTo(*a)
        path.lineTo(*b)
        path.lineTo(*e)
        if sleeve:
            # manga: contorno negro + color, hasta casi la muñeca
            k = 0.82
            w = (b[0] + (e[0] - b[0]) * k, b[1] + (e[1] - b[1]) * k)
            sp = skia.Path()
            sp.moveTo(*a)
            sp.lineTo(*b)
            sp.lineTo(*w)
            c.drawPath(path, P(color, stroke=lw))
            c.drawPath(sp, P("#0a0a0c", stroke=lw * 2.15))
            c.drawPath(sp, P(sleeve, stroke=lw * 1.45))
        else:
            c.drawPath(path, P(color, stroke=lw))

    def _glove(self, c, el, hd, s, dark=False):
        ang = math.atan2(hd[1] - el[1], hd[0] - el[0])
        c.save()
        c.translate(*hd)
        c.rotate(math.degrees(ang))
        fill = "#e6e8ee" if dark else "#ffffff"
        ol = P("#0a0a0c", stroke=4.2 * s)
        c.drawRoundRect(skia.Rect(-13 * s, -8 * s, -3 * s, 8 * s), 3 * s, 3 * s, P(fill))
        c.drawRoundRect(skia.Rect(-13 * s, -8 * s, -3 * s, 8 * s), 3 * s, 3 * s, ol)
        c.drawCircle(6 * s, 0, 13 * s, P(fill))
        c.drawCircle(6 * s, 0, 13 * s, ol)
        c.drawCircle(4 * s, -11 * s, 6 * s, P(fill))
        c.drawArc(skia.Rect(-2 * s, -17 * s, 10 * s, -5 * s), 150, 240, False, ol)
        c.restore()

    def _foot(self, c, k, f, p, color):
        s = self.s
        ang = math.atan2(f[1] - k[1], f[0] - k[0]) - math.pi / 2 if not p.foot_ground else 0
        c.save()
        c.translate(*f)
        c.rotate(math.degrees(ang))
        d = p.facing
        rr = skia.Rect(min(-7 * s * d, 27 * s * d), -7 * s, max(-7 * s * d, 27 * s * d), 7 * s)
        c.drawRoundRect(rr, 7 * s, 7 * s, P(color))
        c.restore()

    def _head(self, c, j, p, light):
        s, R = self.s, self.L(self.R)
        hx, hy = j["head"]
        r = self.rasgos
        c.save()
        c.translate(hx, hy)
        c.rotate(math.degrees(j["ha"]))
        f = p.facing
        if "ponytail" in r:
            self._ponytail(c, R, p)
        if "hair_messy" in r and "hardhat" not in r:
            self._hair_messy(c, R, f)
        # cabeza con sombreado suave
        sh = radial(-f * .25 * R + light[0] * 0.3 * R, -0.35 * R, R * 1.55,
                    [col("#ffffff"), col("#f3f5f9"), col("#c9d0dc")], [0, .55, 1])
        c.drawCircle(0, 0, R, P(shader=sh))
        c.drawCircle(0, 0, R, P("#0a0a0c", stroke=6.5 * s))
        if "hair_messy" in r and "hardhat" in r:
            self._hair_tufts(c, R, f)
        if "ponytail" in r:
            self._hair_cap(c, R, f)
        if "slick" in r:
            self._hair_slick(c, R, f)
        if "scar" in r:
            c.drawLine(f * .05 * R, -.62 * R, f * .22 * R, -.5 * R, P("#b8323a", stroke=3.2 * s))
        self._face(c, R, p)
        if "mustache" in r:
            fx = f * p.turn * .3 * R
            pm = skia.Path()
            pm.moveTo(fx - .2 * R, .33 * R)
            pm.quadTo(fx, .2 * R, fx + .2 * R, .33 * R)
            c.drawPath(pm, P("#2b2320", stroke=7 * s))
        if "tube" in r:
            fx = f * p.turn * .3 * R
            tp = skia.Path()
            tp.moveTo(fx - f * .02 * R, .2 * R)
            tp.quadTo(fx - f * .35 * R, .34 * R, -f * .62 * R, .12 * R)
            c.drawPath(tp, P("#0a0a0c", stroke=5.4 * s))
            c.drawPath(tp, P("#bfe6f5", stroke=2.6 * s))
        if "hardhat" in r:
            self._hardhat(c, R, f)
        c.restore()

    def _face(self, c, R, p):
        s, f = self.s, p.facing
        fx = f * p.turn * .3 * R
        gap = .21 * R * (1 - .35 * p.turn)
        lx, ly = p.look
        for i, ex in enumerate((fx - gap, fx + gap)):
            farside = (i == 0 and f > 0) or (i == 1 and f < 0)
            ew = .1 * R * (0.82 if farside and p.turn > .4 else 1)
            eh = .175 * R * p.eye_open * max(.07, 1 - p.blink)
            cx, cy = ex + lx * .07 * R, -.06 * R + ly * .06 * R
            c.drawOval(skia.Rect(cx - ew, cy - eh, cx + ew, cy + eh), P("#0a0a0c"))
            if p.blink < .6:
                c.drawCircle(cx - ew * .32, cy - eh * .42, .038 * R, P("#ffffff"))
            # ceja
            by = -.06 * R - .175 * R * p.eye_open - .1 * R - p.brow_up * .09 * R
            inner = 1 if ex > fx else -1  # hacia el centro de la cara = -inner
            tilt = p.brow * .09 * R
            x0, x1 = ex - inner * .12 * R, ex + inner * .11 * R
            c.drawLine(x0, by + tilt, x1, by - tilt * .2, P("#0a0a0c", stroke=.07 * R))
        # boca
        mx, my = fx + f * .02 * R, .42 * R
        if p.mouth < .06:
            w = (.12 + .1 * p.mouth_w) * R
            pth = skia.Path()
            pth.moveTo(mx - w, my - p.smile * .05 * R)
            pth.quadTo(mx, my + p.smile * .09 * R, mx + w, my - p.smile * .05 * R)
            c.drawPath(pth, P("#0a0a0c", stroke=.055 * R))
        else:
            w = (.07 + .12 * p.mouth_w) * R
            h = (.04 + .2 * p.mouth) * R
            rr = skia.Rect(mx - w, my - h * .45, mx + w, my + h * .55)
            c.drawOval(rr, P("#3a0c12"))
            if p.mouth > .3:
                c.save()
                c.clipPath(skia.Path().addOval(rr), doAntiAlias=True)
                c.drawOval(skia.Rect(mx - w * .7, my + h * .05, mx + w * .7, my + h * .9), P("#d9525e"))
                c.drawRect(skia.Rect(mx - w, my - h * .45, mx + w, my - h * .3), P("#ffffff"))
                c.restore()
            c.drawOval(rr, P("#0a0a0c", stroke=.045 * R))

    def _hardhat(self, c, R, f):
        s = self.s
        pth = skia.Path()
        pth.addArc(skia.Rect(-1.06 * R, -1.18 * R, 1.06 * R, .92 * R), 180, 180)
        pth.close()
        c.save()
        c.translate(-f * .04 * R, -.1 * R)
        c.drawPath(pth, P("#F5C518"))
        c.drawPath(pth, P("#0a0a0c", stroke=5.5 * s))
        c.drawLine(-f * .05 * R, -1.15 * R, -f * .05 * R, -.2 * R, P("#d9a90f", stroke=.09 * R))
        brim = skia.Rect(-1.15 * R + f * .15 * R, -.22 * R, 1.15 * R + f * .28 * R, -.02 * R)
        c.drawRoundRect(brim, .1 * R, .1 * R, P("#F5C518"))
        c.drawRoundRect(brim, .1 * R, .1 * R, P("#0a0a0c", stroke=5 * s))
        c.drawArc(skia.Rect(-.7 * R, -1.0 * R, .3 * R, -.2 * R), 200, 50, False, P("#fff3b0", stroke=.07 * R))
        c.restore()

    def _hair_messy(self, c, R, f):
        pth = skia.Path()
        pts = []
        for i in range(10):
            a = math.radians(170 + i * 20)
            rr = R * (1.02 if i % 2 else 1.32)
            pts.append((math.cos(a) * rr - f * .08 * R, math.sin(a) * rr - .04 * R))
        pth.moveTo(-R, .1 * R)
        for q in pts:
            pth.lineTo(*q)
        pth.lineTo(R * .95, .0)
        pth.close()
        c.drawPath(pth, P("#121212"))

    def _hair_tufts(self, c, R, f):
        for i in range(4):
            a = math.radians((200 if f > 0 else -20) + (-1 if f > 0 else 1) * i * 14 + (f < 0) * 0)
            x, y = -f * R * (.92 - .02 * i), -.05 * R + i * .12 * R
            pth = skia.Path()
            pth.moveTo(x, y - .1 * R)
            pth.lineTo(x - f * .22 * R, y + .02 * R)
            pth.lineTo(x, y + .12 * R)
            c.drawPath(pth, P("#121212"))

    def _hair_slick(self, c, R, f):
        pth = skia.Path()
        pth.addArc(skia.Rect(-1.03 * R, -1.03 * R, 1.03 * R, 1.03 * R), 185 if f > 0 else 235, 120)
        pth.lineTo(f * .25 * R, -.62 * R)
        pth.close()
        c.drawPath(pth, P("#9aa0a8"))
        c.drawPath(pth, P("#0a0a0c", stroke=4 * self.s))

    def _hair_cap(self, c, R, f):
        pth = skia.Path()
        pth.addArc(skia.Rect(-1.04 * R, -1.04 * R, 1.04 * R, 1.04 * R), 190 if f > 0 else 250, 100)
        pth.quadTo(f * .1 * R, -.55 * R, -f * .6 * R, -.45 * R)
        pth.close()
        c.drawPath(pth, P("#2a1d18"))
        c.drawPath(pth, P("#0a0a0c", stroke=3.5 * self.s))

    def _ponytail(self, c, R, p):
        f = p.facing
        sw = p.hair
        pth = skia.Path()
        x0, y0 = -f * .78 * R, -.55 * R
        pth.moveTo(x0, y0 - .12 * R)
        pth.cubicTo(x0 - f * .6 * R, y0 - .1 * R, x0 - f * (.75 + .2 * sw) * R, y0 + .5 * R,
                    x0 - f * (.45 + .35 * sw) * R, y0 + 1.05 * R)
        pth.cubicTo(x0 - f * (.5 + .1 * sw) * R, y0 + .5 * R, x0 - f * .3 * R, y0 + .2 * R, x0, y0 + .14 * R)
        pth.close()
        c.drawPath(pth, P("#2a1d18"))
        c.drawPath(pth, P("#0a0a0c", stroke=3.5 * self.s))
        c.drawCircle(x0 - f * .05 * R, y0, .09 * R, P("#c23b48"))

    def _vest(self, c, j, p):
        s = self.s
        a, b = j["sh"], j["hip"]
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) - 90
        c.save()
        c.translate(*lerp2(a, b, .45))
        c.rotate(ang)
        rr = skia.Rect(-22 * s, -58 * s, 22 * s, 62 * s)
        c.drawRoundRect(rr, 10 * s, 10 * s, P("#F07A1A"))
        c.drawRect(skia.Rect(-22 * s, -10 * s, 22 * s, 0), P("#E8F0F2"))
        c.drawRect(skia.Rect(-22 * s, 22 * s, 22 * s, 32 * s), P("#E8F0F2"))
        c.drawRoundRect(rr, 10 * s, 10 * s, P("#0a0a0c", stroke=4.5 * s))
        c.restore()

    def _coat_shape(self, j, p, long=True):
        s = self.s
        a, b = j["sh"], j["hip"]
        ang = math.atan2(b[1] - a[1], b[0] - a[0]) - math.pi / 2
        ln = (self.L(self.TORSO) + (self.L(self.TH) * .85 if long else 10 * s))
        w0, w1 = 30 * s, (52 if long else 36) * s
        ca, sa = math.cos(ang), math.sin(ang)
        tf = lambda x, y: (a[0] + x * ca - y * sa, a[1] + x * sa + y * ca)
        sw = 0
        if long:  # el faldón se abre con las piernas
            sw = (j["rf"][0] - j["lf"][0]) * .12
        pth = skia.Path()
        pth.moveTo(*tf(-w0, -4 * s))
        pth.lineTo(*tf(w0, -4 * s))
        pth.lineTo(*tf(w1 + max(0, sw), ln))
        pth.lineTo(*tf(-w1 + min(0, sw), ln))
        pth.close()
        return pth, tf, ln

    def _coat_back(self, c, j, p):
        pass

    def _coat_front(self, c, j, p):
        s = self.s
        long = "coat" in self.rasgos
        pth, tf, ln = self._coat_shape(j, p, long)
        colr = "#7d858f" if long else "#8f959c"
        c.drawPath(pth, P(shader=linear(tf(0, 0), tf(0, ln), [col(colr), col("#5d646d" if long else "#6f767e")])))
        c.drawPath(pth, P("#0a0a0c", stroke=5 * s))
        f = p.facing
        lp = skia.Path()
        lp.moveTo(*tf(-26 * s, -2 * s))
        lp.lineTo(*tf(0, 60 * s))
        lp.lineTo(*tf(26 * s, -2 * s))
        c.drawPath(lp, P("#0a0a0c", stroke=4 * s))
        if long:
            c.drawLine(*tf(-34 * s, self.L(self.TORSO) - 20 * s), *tf(34 * s, self.L(self.TORSO) - 20 * s),
                       P("#4b5158", stroke=7 * s))
            c.drawLine(*tf(0, 60 * s), *tf(0, ln - 4 * s), P("#4b5158", stroke=3 * s))
        else:
            c.drawLine(*tf(0, 30 * s), *tf(0, ln), P("#5a6068", stroke=3 * s))
            c.drawLine(*tf(-36 * s, ln - 8 * s), *tf(36 * s, ln - 8 * s), P("#5a6068", stroke=5 * s))

    def _backpack(self, c, j, p):
        s = self.s
        a, b = j["sh"], j["hip"]
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) - 90
        c.save()
        c.translate(*lerp2(a, b, .35))
        c.rotate(ang)
        rr = skia.Rect(-p.facing * 58 * s - 20 * s, -30 * s, -p.facing * 58 * s + 20 * s, 44 * s)
        rr.sort()
        c.drawRoundRect(rr, 12 * s, 12 * s, P("#3e6b8a"))
        c.drawRoundRect(rr, 12 * s, 12 * s, P("#0a0a0c", stroke=4.5 * s))
        c.restore()

    def _briefcase(self, c, hd, p):
        s = self.s
        c.save()
        c.translate(hd[0], hd[1] + 10 * s)
        rr = skia.Rect(-34 * s, 6 * s, 34 * s, 56 * s)
        c.drawRoundRect(rr, 6 * s, 6 * s, P(shader=linear((0, 6 * s), (0, 56 * s), [col("#dfe4ea"), col("#8d97a3")])))
        c.drawRoundRect(rr, 6 * s, 6 * s, P("#0a0a0c", stroke=4.5 * s))
        c.drawLine(-34 * s, 28 * s, 34 * s, 28 * s, P("#6b7480", stroke=3 * s))
        c.drawRoundRect(skia.Rect(-12 * s, -6 * s, 12 * s, 8 * s), 4 * s, 4 * s, P("#0a0a0c", stroke=4 * s))
        c.restore()


# ───────────────────────── comportamientos ─────────────────────────
def hang_hands(ch: Personaje, j_sh, facing, t, seed=0, spread=1.0):
    la = ch.L(ch.UA + ch.FA) * .93
    sw = noise(t * .6, seed) * .06
    l = (j_sh[0] - facing * (14 + 10 * spread) * ch.s + math.sin(sw) * la * .2, j_sh[1] + la * math.cos(sw))
    r = (j_sh[0] + facing * (18 + 12 * spread) * ch.s + math.sin(-sw) * la * .2, j_sh[1] + la * math.cos(sw))
    return l, r


def shoulder_of(ch: Personaje, p: Pose):
    spine = (math.sin(p.lean), -math.cos(p.lean))
    t = ch.L(ch.TORSO) - 8 * ch.s
    return (p.x + spine[0] * t, p.y + spine[1] * t)


def stand(ch: Personaje, p: Pose, ground, t, seed=0, stance=1.0):
    """Postura de pie viva: respiración, peso que se mece, manos colgando."""
    p.breath = math.sin(t * 2 * math.pi / 3.6 + seed)
    p.y = ground - ch.hip_height() + 2 * ch.s * math.sin(t * 2 * math.pi / 3.6 + seed)
    p.x += noise(t * .25, seed) * 3 * ch.s
    p.lean += noise(t * .3, seed + 1) * .018
    w = 26 * ch.s * stance
    p.lf = (p.x - p.facing * w * .2 - w * .5, ground)
    p.rf = (p.x + p.facing * w * .3 + w * .5, ground)
    sh = shoulder_of(ch, p)
    p.lh, p.rh = hang_hands(ch, sh, p.facing, t, seed)
    return p


def walk(ch: Personaje, p: Pose, ground, t, t0, x0, speed, facing=1, step=None, lift=26):
    """Ciclo de andar con pies que no patinan (el pie de apoyo queda fijo en el suelo)."""
    s = ch.s
    S = step or 92 * s
    Tc = 2 * S / speed
    dt = max(0.0, t - t0)
    ph = (dt / Tc) % 1.0
    p.facing = facing
    p.x = x0 + facing * speed * dt
    p.y = ground - ch.hip_height() - 7 * s * math.cos(4 * math.pi * (ph - .25)) + 4 * s
    p.lean = facing * .07
    feet = []
    for off in (0.0, 0.5):
        q = (ph + off) % 1.0
        if q < .5:
            rel = S * (0.5 - 2 * q)
            y = ground
        else:
            u = ease_io((q - .5) / .5)
            rel = S * (-0.5 + u)
            y = ground - math.sin(math.pi * u) * lift * s
        feet.append((p.x + facing * rel, y))
    p.lf, p.rf = feet
    sh = shoulder_of(ch, p)
    la = ch.L(ch.UA + ch.FA) * .9
    hands = []
    for off in (0.0, 0.5):
        a = .42 * math.cos(2 * math.pi * (ph + off))
        hands.append((sh[0] + facing * math.sin(a) * la, sh[1] + math.cos(a) * la))
    p.lh, p.rh = hands[1], hands[0]
    p.breath = math.sin(dt * 5)
    return p


def blink_at(t, seed=0, period=3.4):
    """Parpadeo natural pseudoaleatorio."""
    rnd = random.Random(int(seed * 1000))
    tt = 0.4 + rnd.random()
    while tt < t + 1:
        d = t - tt
        if 0 <= d < .16:
            return math.sin(math.pi * d / .16)
        tt += period * (0.55 + rnd.random() * .9)
    return 0.0


# ───────────────────────── voz y boca ─────────────────────────
class Voz:
    """Carga un .wav y da la apertura de boca por fotograma (energía + sonidos sibilantes)."""

    def __init__(self, path, start):
        self.path, self.start = path, start
        a, sr = leer_wav(path)
        self.dur = len(a) / sr
        hop = sr // FPS
        n = len(a) // hop
        fr = a[: n * hop].reshape(n, hop)
        rms = np.sqrt((fr ** 2).mean(1))
        zc = (np.abs(np.diff(np.sign(fr), axis=1)) > 0).mean(1)
        pk = np.percentile(rms, 95) + 1e-6
        o = np.clip(rms / pk, 0, 1.2)
        o = np.convolve(o, np.ones(3) / 3, "same")
        self.open = np.clip((o - .08) * 1.25, 0, 1)
        self.wide = np.clip(zc * 6, 0, 1)

    def at(self, t):
        i = int((t - self.start) * FPS)
        if i < 0 or i >= len(self.open):
            return 0.0, .5
        return float(self.open[i]), float(self.wide[i])

    @property
    def end(self):
        return self.start + self.dur


def leer_wav(path):
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "48000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, np.int16).astype(np.float32) / 32768, 48000


def dur_audio(path):
    a, sr = leer_wav(path)
    return len(a) / sr


def palabras(path):
    """Tiempos por palabra (faster-whisper) para sincronizar acciones con la voz."""
    from faster_whisper import WhisperModel
    global _ASR
    try:
        _ASR
    except NameError:
        _ASR = WhisperModel("small", compute_type="int8")
    a, _ = leer_wav(path)
    a16 = a[::3]
    segs, _ = _ASR.transcribe(a16, language="es", word_timestamps=True)
    return [(w.word.strip().lower().strip(".,;:¡!¿?"), w.start, w.end) for sg in segs for w in sg.words]


def t_palabra(ws, clave, defecto):
    for w, a, b in ws:
        if w.startswith(clave):
            return a
    return defecto


# ───────────────────────── cámara, post y texto ─────────────────────────
@dataclass
class Camara:
    x: float = 960
    y: float = 540
    zoom: float = 1.0
    rot: float = 0.0
    shake: float = 0.0

    def aplicar(self, c, t):
        sx = noise(t * 9, 1.1) * self.shake
        sy = noise(t * 9, 2.2) * self.shake
        c.translate(W / 2 + sx, H / 2 + sy)
        c.rotate(self.rot + noise(t * 7, 3.3) * self.shake * .05)
        c.scale(self.zoom, self.zoom)
        c.translate(-self.x, -self.y)


class Post:
    def __init__(self, seed=3):
        rng = np.random.default_rng(seed)
        self.grain = []
        for _ in range(6):
            g = rng.normal(128, 38, (H // 2, W // 2)).clip(0, 255).astype(np.uint8)
            rgba = np.dstack([g, g, g, np.full_like(g, 255)])
            self.grain.append(skia.Image.fromarray(rgba, colorType=skia.kRGBA_8888_ColorType))
        self.vig = P(shader=radial(W / 2, H / 2, W * .62, [col("#000000", 0), col("#000000", 0), col("#000000", 170)],
                                   [0, .55, 1]))

    def aplicar(self, c, t, vignette=1.0, grain=.06):
        c.drawPaint(self.vig)
        if grain:
            g = self.grain[int(t * 24) % len(self.grain)]
            pg = skia.Paint(BlendMode=skia.BlendMode.kOverlay, Alphaf=grain)
            c.drawImageRect(g, skia.Rect(0, 0, W, H), skia.SamplingOptions(), pg)


def subtitulo(c, texto, alpha=1.0, y=H - 92, size=40):
    if not texto or alpha <= 0:
        return
    font = skia.Font(TF_BOLD, size)
    lineas, act = [], ""
    for w in texto.split():
        prueba = f"{act} {w}".strip()
        if font.measureText(prueba) > 1320 and act:
            lineas.append(act)
            act = w
        else:
            act = prueba
    lineas.append(act)
    a = int(255 * alpha)
    for i, ln in enumerate(lineas):
        yy = y - (len(lineas) - 1 - i) * size * 1.22
        x = W / 2 - font.measureText(ln) / 2
        blob = skia.TextBlob(ln, font)
        c.drawTextBlob(blob, x, yy, P("#000000", a, stroke=8, cap=True))
        c.drawTextBlob(blob, x, yy, P("#ffffff", a))


class Subs:
    def __init__(self):
        self.items = []

    def add(self, t0, t1, txt):
        self.items.append((t0, t1, txt))

    def draw(self, c, t):
        for t0, t1, txt in self.items:
            if t0 - .15 <= t <= t1 + .2:
                a = min(seg(t, t0 - .15, t0 + .05), 1 - seg(t, t1, t1 + .2))
                subtitulo(c, txt, a)


# ───────────────────────── partículas ─────────────────────────
class Polvo:
    def __init__(self, n, rect, seed=1):
        rng = random.Random(seed)
        self.p = [dict(x=rng.uniform(rect[0], rect[2]), y=rng.uniform(rect[1], rect[3]), z=rng.uniform(.3, 1.3),
                       r=rng.uniform(1.2, 3.6), vx=rng.uniform(-6, 10), vy=rng.uniform(8, 26), ph=rng.uniform(0, 6))
                  for _ in range(n)]
        self.rect = rect

    def draw(self, c, t, freeze_t=None, color="#ffd9a0", glow=None):
        x0, y0, x1, y1 = self.rect
        for q in self.p:
            if freeze_t is None or t < freeze_t:
                tt = t
            else:  # se frena en 0,6 s y se queda flotando
                d = t - freeze_t
                tt = freeze_t + .6 * (1 - math.exp(-d / .6))
            x = x0 + (q["x"] - x0 + q["vx"] * tt) % (x1 - x0)
            y = y0 + (q["y"] - y0 + q["vy"] * tt) % (y1 - y0)
            if freeze_t is not None and t > freeze_t:
                x += math.sin(t * .7 + q["ph"]) * 3 * q["z"]
                y += math.cos(t * .5 + q["ph"]) * 2 * q["z"]
            a = int(clamp(.35 + .5 * q["z"] - .1, 0, 1) * (glow(x, y) if glow else 1) * 255)
            if a > 4:
                c.drawCircle(x, y, q["r"] * q["z"], P(color, a))


# ───────────────────────── sonido ─────────────────────────
def mezclar(salida, voces, dur, ambiente="tunel", golpes=(), musica=None):
    """voces: [(wav, inicio)], golpes: [(t, tipo)]. Devuelve wav 48 kHz a -14 LUFS."""
    ins, fil = [], []
    for i, (wv, st) in enumerate(voces):
        ins += ["-i", wv]
        fil.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,volume=1.0,adelay={int(st * 1000)}:all=1[v{i}]")
    n = len(voces)
    amb = {
        "tunel": "anoisesrc=c=brown:a=0.5:r=48000,lowpass=f=160,volume=0.35",
        "viento": "anoisesrc=c=pink:a=0.4:r=48000,bandpass=f=500:w=900,tremolo=f=0.25:d=0.6,volume=0.25",
        "interior": "anoisesrc=c=brown:a=0.3:r=48000,lowpass=f=240,volume=0.18",
    }[ambiente]
    fil.append(f"{amb},atrim=0:{dur:.2f}[amb]")
    labels = [f"[v{i}]" for i in range(n)] + ["[amb]"]
    for k, (tg, tipo) in enumerate(golpes):
        if tipo == "golpe":
            src = f"aevalsrc='0.9*sin(2*PI*t*(55-30*t))*exp(-3.5*t)':s=48000:d=1.8"
        elif tipo == "metal":
            src = f"aevalsrc='0.5*sin(2*PI*180*t)*exp(-2.2*t)+0.35*sin(2*PI*463*t)*exp(-3*t)':s=48000:d=2"
        elif tipo == "silbido":
            src = "anoisesrc=c=white:a=0.5:r=48000:d=1.2,highpass=f=2500,afade=t=in:d=0.2,afade=t=out:st=0.5:d=0.7"
        else:  # "rumor"
            src = "anoisesrc=c=brown:a=0.9:r=48000:d=3,lowpass=f=90,afade=t=in:d=0.5,afade=t=out:st=1.5:d=1.5"
        fil.append(f"{src},adelay={int(tg * 1000)}:all=1,volume=0.8[g{k}]")
        labels.append(f"[g{k}]")
    fil.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest,atrim=0:{dur:.2f},"
               "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[out]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fil), "-map", "[out]",
                    "-ac", "2", salida], check=True)


# ───────────────────────── render ─────────────────────────
def render(salida_mp4, dur, frame_fn, audio_wav=None, fps=FPS):
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType)
    c = surf.getCanvas()
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps),
           "-i", "-"]
    if audio_wav:
        cmd += ["-i", audio_wav, "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", salida_mp4]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(dur * fps)
    for i in range(n):
        t = i / fps
        c.save()
        frame_fn(c, t)
        c.restore()
        pr.stdin.write(buf.tobytes())
    pr.stdin.close()
    pr.wait()


def fotograma(png, t, frame_fn):
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType)
    c = surf.getCanvas()
    frame_fn(c, t)
    surf.makeImageSnapshot().save(png, skia.kPNG)
