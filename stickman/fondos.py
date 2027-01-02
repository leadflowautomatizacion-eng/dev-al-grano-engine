"""Fondos pintados por código (capas con desenfoque de profundidad, luz cálida contra azul frío)."""
from __future__ import annotations

import math
import random

import skia

from motor import P, col, linear, radial


def _img(w, h, fn):
    s = skia.Surface(w, h)
    c = s.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    fn(c)
    return s.makeImageSnapshot()


def _blur(img, sigma):
    if sigma <= 0:
        return img
    s = skia.Surface(img.width(), img.height())
    c = s.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    p = skia.Paint(ImageFilter=skia.ImageFilters.Blur(sigma, sigma))
    c.drawImage(img, 0, 0, skia.SamplingOptions(), p)
    return s.makeImageSnapshot()


def _edificios(c, rng, w, y_base, hmin, hmax, colr, ventana, prob, ancho=(70, 170), luz_vent=True, antenas=True):
    x = -40
    while x < w + 40:
        bw = rng.uniform(*ancho)
        bh = rng.uniform(hmin, hmax)
        top = y_base - bh
        c.drawRect(skia.Rect(x, top, x + bw, y_base + 400), P(colr))
        r = rng.random()
        if r < .18:  # remate escalonado tipo art déco
            c.drawRect(skia.Rect(x + bw * .2, top - bh * .12, x + bw * .8, top + 2), P(colr))
            c.drawRect(skia.Rect(x + bw * .38, top - bh * .22, x + bw * .62, top + 2), P(colr))
            if antenas:
                c.drawLine(x + bw / 2, top - bh * .22, x + bw / 2, top - bh * .34, P(colr, stroke=3))
        elif r < .3 and antenas:
            c.drawRect(skia.Rect(x + bw * .6, top - 24, x + bw * .82, top + 2), P(colr))  # depósito de agua
        if luz_vent:
            cols = max(2, int(bw / 18))
            for yy in range(int(top + 14), int(y_base), 22):
                for k in range(cols):
                    if rng.random() < prob:
                        vx = x + 7 + k * (bw - 14) / cols
                        cc = rng.choice(ventana)
                        c.drawRect(skia.Rect(vx, yy, vx + 7, yy + 10), P(cc, rng.randint(150, 255)))
        x += bw + rng.uniform(-10, 14)


class AzoteaAtardecer:
    """Azotea del piso 82 sobre Manhattan al anochecer. Capas en paralaje; la Luna late cada 5 s."""

    def __init__(self, w=2400, h=1350, seed=82):
        self.w, self.h = w, h
        rng = random.Random(seed)
        self.cielo = _img(w, h, self._cielo)
        self.capas = []
        specs = [  # (y_base, hmin, hmax, color, prob ventana, blur, paralaje)
            (880, 160, 420, "#2e2a4e", .12, 6, .25),
            (960, 220, 520, "#241f3d", .2, 3.5, .45),
            (1060, 260, 640, "#1a162c", .28, 1.5, .7),
        ]
        for yb, a, b, colr, pr, bl, par in specs:
            img = _img(w, h, lambda c, yb=yb, a=a, b=b, colr=colr, pr=pr:
                       _edificios(c, rng, w, yb, a, b, colr, ["#ffcf7a", "#ffb35c", "#fff0c4", "#9fc4ff"], pr))
            self.capas.append((_blur(img, bl), par))
        self.niebla = _img(w, h, self._niebla)

    def _cielo(self, c):
        w, h = self.w, self.h
        c.drawRect(skia.Rect(0, 0, w, h), P(shader=linear((0, 0), (0, h * .8),
                                                          [col("#1c2350"), col("#4a3a78"), col("#c9607a"), col("#ffb06a")],
                                                          [0, .42, .78, 1])))
        rng = random.Random(5)
        for _ in range(140):
            x, y = rng.uniform(0, w), rng.uniform(0, h * .45)
            c.drawCircle(x, y, rng.uniform(.6, 1.6), P("#ffffff", rng.randint(40, 160)))

    def _niebla(self, c):
        w, h = self.w, self.h
        for yy, a in ((830, 70), (930, 60), (1040, 50)):
            c.drawRect(skia.Rect(0, yy - 90, w, yy + 90), P(shader=linear((0, yy - 90), (0, yy + 90),
                                                                          [col("#f7a6a0", 0), col("#f7a6a0", a), col("#f7a6a0", 0)])))

    def luna(self, c, t, x, y, r=90):
        k = .5 + .5 * math.cos(2 * math.pi * (t % 5.0) / 5.0)  # latido cada 5 s
        pulso = max(0.0, 1 - (t % 5.0) / .6)
        c.drawCircle(x, y, r * (3.2 + .6 * pulso), P(shader=radial(x, y, r * (3.2 + .6 * pulso),
                                                                   [col("#ffe9c9", int(70 + 60 * pulso)), col("#ffe9c9", 0)]),
                                                     blend=skia.BlendMode.kScreen))
        c.drawCircle(x, y, r, P(shader=radial(x - r * .3, y - r * .3, r * 1.3, [col("#fff8ea"), col("#f1d9b8")])))
        for dx, dy, rr in ((-.3, -.1, .18), (.25, .2, .12), (.1, -.38, .09), (-.05, .38, .1)):
            c.drawCircle(x + dx * r, y + dy * r, rr * r, P("#e3c49d", 150))

    def draw(self, c, t, cam_x=0.0):
        c.drawImage(self.cielo, 0, 0)
        self.luna(c, t, 1560 - cam_x * .1, 440, r=64)
        for img, par in self.capas:
            c.drawImage(img, -cam_x * par, 0)
        c.drawImage(self.niebla, 0, 0)

    def suelo(self, c, t, y=1010, w=2400):
        """Azotea: suelo de hormigón con nieve en el pretil y luz cálida del taller."""
        c.drawRect(skia.Rect(-100, y, w, y + 500), P(shader=linear((0, y), (0, y + 330),
                                                                    [col("#3b3550"), col("#1f1b2c")])))
        c.drawRect(skia.Rect(-100, y - 12, w, y + 6), P("#d9dcef"))
        c.drawRect(skia.Rect(-100, y + 6, w, y + 14), P("#8f8aa8"))
        c.drawOval(skia.Rect(150, y + 30, 1500, y + 220), P("#ffb35c", 70, blur=60))

    def taller(self, c, t, x=120, y=1010):
        """Fachada del taller de Tomás con ventana cálida y el paño naranja ondeando."""
        c.drawRect(skia.Rect(x - 400, y - 560, x + 330, y), P("#2a2238"))
        c.drawRect(skia.Rect(x - 400, y - 580, x + 350, y - 548), P("#1c1727"))
        win = skia.Rect(x - 300, y - 440, x + 180, y - 170)
        c.drawRect(win, P(shader=linear((0, win.top()), (0, win.bottom()), [col("#ffe2a6"), col("#ff9e4f")])))
        for k in range(1, 3):
            xx = win.left() + k * win.width() / 3
            c.drawLine(xx, win.top(), xx, win.bottom(), P("#2a2238", stroke=9))
        c.drawLine(win.left(), win.centerY(), win.right(), win.centerY(), P("#2a2238", stroke=9))
        c.drawRect(skia.Rect(win.left() - 30, win.top() - 30, win.right() + 60, win.bottom() + 90),
                   P("#ffb35c", 60, blur=40))
        # paño naranja atado a un poste, ondeando
        px = x + 300
        c.drawLine(px, y, px, y - 330, P("#15121d", stroke=8))
        pth = skia.Path()
        pth.moveTo(px, y - 325)
        n = 12
        for i in range(n + 1):
            u = i / n
            xx = px + u * 150
            pth.lineTo(xx, y - 325 + math.sin(u * 6 - t * 5) * 10 * u)
        for i in range(n, -1, -1):
            u = i / n
            xx = px + u * 150
            pth.lineTo(xx, y - 240 + math.sin(u * 6 - t * 5 + .6) * 14 * u)
        pth.close()
        c.drawPath(pth, P("#ff7a2e"))


class Nieve:
    def __init__(self, n=160, w=2400, h=1350, seed=9):
        rng = random.Random(seed)
        self.p = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(.4, 1.4), rng.uniform(0, 6)) for _ in range(n)]
        self.w, self.h = w, h

    def draw(self, c, t):
        for x, y, z, ph in self.p:
            yy = (y + t * 40 * z) % self.h
            xx = (x + math.sin(t * .8 + ph) * 18 * z + t * 12 * z) % self.w
            c.drawCircle(xx, yy, 1.6 * z + .4, P("#ffffff", int(90 + 110 * z / 1.4)))
