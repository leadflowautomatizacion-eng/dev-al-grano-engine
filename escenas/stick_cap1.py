"""Cap. 1 en stickman con movimiento de cuerpo entero: Leo camina por la galería bajo Park Avenue,
la gravedad falla, un paso lo lanza contra el techo, flota agitando brazos y piernas; el polvo se congela,
la barra de Morales cae a cámara lenta y el charco suelta burbujas.
uso: python escenas/stick_cap1.py <carpeta con leo_p1_n1.wav y leo_p1_n2.wav> salida.mp4"""
import math, os, random, subprocess, sys
import numpy as np, skia
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "stickman"))
from motor import (P, col, Post, Subs, mezclar, noise, W, H, Pose, Camara, Polvo, walk, stand, shoulder_of,
                   blink_at, clamp, ease_io, linear, radial)
from plano import Figura, Diseno

FPS = 30
SUELO, TECHO = 960, 400
T_N2, PASO, LANZA, CHOQUE, FIN = 9.2, 13.7, 15.6, 16.35, 20.2
LEO = Diseno(nombre="leo", cabeza="carbon", piel="#15131a", ojo="#FFE9C2", ropa="#3a4656", ropa2="#27303c",
             pantalon="#24324f", prenda="chaqueta", pelo="despeinado", escala=1.0)
MOR = Diseno(nombre="morales", cabeza="carbon", piel="#15131a", ojo="#FFE9C2", ropa="#c9702c", ropa2="#8f4c1c",
             pantalon="#2d2a26", prenda="chaqueta", escala=1.05)
S_ = math.sin

class Galeria:
    """Galería de obra vista de lado, dibujada por código."""
    def __init__(self):
        rnd = random.Random(2)
        self.costillas = list(range(-400, 4600, 300))
        self.lamparas = list(range(300, 4600, 720))
        self.charcos = [(rnd.uniform(0, 4400), rnd.uniform(60, 180)) for _ in range(9)] + [(2460, 160)]
        self.manchas = [(rnd.uniform(0, 4400), rnd.uniform(420, 900), rnd.uniform(40, 160)) for _ in range(40)]

    def luz(self, x, t, k):
        return .8 + .2 * noise(t * 5 + k * 2.3, k) - (.5 if int(t * 13 + k * 5) % 61 == 0 else 0)

    def draw(self, c, t, parpadeo=0.0):
        c.drawRect(skia.Rect(-600, -200, 5200, 1400), P(shader=linear((0, 300), (0, 1000), [col("#2f2a23"), col("#1a1713")])))
        for x, y, r in self.manchas:
            c.drawCircle(x, y, r, P("#000000", 35, blur=r * .5))
        c.drawRect(skia.Rect(-600, -200, 5200, TECHO), P("#0f0d0b"))          # techo de la galería
        c.drawRect(skia.Rect(-600, TECHO - 14, 5200, TECHO + 6), P("#4a3b2c"))
        for x in self.costillas:                                                # costillas metálicas
            c.drawRect(skia.Rect(x, TECHO, x + 26, SUELO), P("#3b2e22"))
            c.drawRect(skia.Rect(x + 4, TECHO, x + 9, SUELO), P("#5a4532"))
            for yy in range(TECHO + 30, SUELO, 90): c.drawCircle(x + 13, yy, 3.2, P("#1c150f"))
        for y, g in ((560, 16), (600, 11), (640, 8)):                          # tuberías y cables
            c.drawRect(skia.Rect(-600, y, 5200, y + g), P("#5b3a26"))
            c.drawRect(skia.Rect(-600, y, 5200, y + 3), P("#8a5a3a"))
        for k, x in enumerate(self.lamparas):
            f = self.luz(x, t, k) * (1 - parpadeo * (.5 + .5 * S_(t * 40 + k)))
            c.drawCircle(x, 470, 260, P("#ffae4a", int(60 * f), blur=90))
            c.drawRect(skia.Rect(x - 14, 448, x + 14, 490), P("#2a1f16"))
            c.drawRoundRect(skia.Rect(x - 10, 452, x + 10, 486), 6, 6, P("#ffd28a", int(255 * min(1, f + .2))))
        c.drawRect(skia.Rect(-600, SUELO, 5200, 1400), P(shader=linear((0, SUELO), (0, 1100), [col("#3a3128"), col("#1d1914")])))
        c.drawRect(skia.Rect(-600, SUELO, 5200, SUELO + 5), P("#5c4a38"))
        for x, w in self.charcos:
            c.drawOval(skia.Rect(x - w, SUELO + 14, x + w, SUELO + 34), P("#0d1418", 200))
            c.drawOval(skia.Rect(x - w * .7, SUELO + 17, x + w * .2, SUELO + 24), P("#ffb35c", 40))

    def manometro(self, c, x, y, t, caida):
        c.drawCircle(x, y, 46, P("#1a1511")); c.drawCircle(x, y, 40, P("#d8ccb4"))
        for i in range(9):
            a = math.radians(-220 + i * 32.5)
            c.drawLine(x + 30 * math.cos(a), y + 30 * math.sin(a), x + 36 * math.cos(a), y + 36 * math.sin(a), P("#2a2420", stroke=2))
        a = math.radians(-90 - 100 * caida + 3 * noise(t * 20, 9) * caida)
        c.drawLine(x, y, x + 32 * math.cos(a), y + 32 * math.sin(a), P("#b0281c", stroke=3.5)); c.drawCircle(x, y, 5, P("#1a1511"))

    def maquina(self, c, x, t):
        c.drawRoundRect(skia.Rect(x, 640, x + 360, SUELO), 14, 14, P("#c79a2a"))
        c.drawRect(skia.Rect(x + 20, 660, x + 340, 700), P("#8a6a1c"))
        for i in range(7):
            c.drawLine(x + 20 + i * 53, 700, x + 20 + i * 53, SUELO, P("#3a2e12", stroke=7))
        c.drawCircle(x + 180, 820, 60, P("#2a241c")); c.drawCircle(x + 180, 820, 18, P("#6a5a3a"))

def casco(c, j, R):
    hx, hy = j["head"]; c.save(); c.translate(hx, hy); c.rotate(math.degrees(j["ha"]))
    path = skia.Path(); path.addArc(skia.Rect(-R * 1.05, -R * 1.2, R * 1.05, R * .9), 180, 180); path.close()
    c.drawPath(path, P("#f2c230")); c.drawRect(skia.Rect(-R * 1.25, -R * .2, R * 1.25, -R * .05), P("#d9a81c"))
    c.drawRect(skia.Rect(-R * .12, -R * 1.18, R * .12, -R * .2), P("#ffd95a")); c.restore()

def leo_pose(fig, t):
    rig = fig.rig; p = Pose(turn=.6)
    if t < 9.5:                                                  # camina
        walk(rig, p, SUELO, t, 0.0, 900, 118, 1)
        p.look = (.3, .05 * S_(t)); sh = shoulder_of(rig, p)
    elif t < PASO:                                               # se detiene y escucha
        p.x = 900 + 118 * 9.5; p.facing = 1; stand(rig, p, SUELO, t, seed=1)
        k = clamp((t - 9.5) / .6)
        p.look = (.3 - 1.0 * ease_io(clamp((t - 10.2) / .5)) + .9 * ease_io(clamp((t - 11.4) / .5)), -.5 * k)
        p.head = -.15 * k; p.brow, p.brow_up = .6 * k, .4 * k
    else:                                                        # un paso... y despega
        x0 = 900 + 118 * 9.5
        if t < LANZA:
            walk(rig, p, SUELO, t, PASO, x0, 60, 1); p.brow = .5
        else:
            walk(rig, p, SUELO, LANZA, PASO, x0, 60, 1)
            d = t - LANZA
            base_y = p.y
            # baja gravedad: sube rápido, choca con el techo y rebota despacio
            if t < CHOQUE:
                u = d / (CHOQUE - LANZA); alt = 150 * (1 - (1 - u) ** 2)
            else:
                e = t - CHOQUE; alt = 150 - 14 * e - 9 * e * e + 6 * math.exp(-e * 3) * S_(e * 12)
            p.y = base_y - alt; p.x += 38 * d
            p.lean = .12 * S_(d * 1.6) - .05
            sh = shoulder_of(rig, p); la = rig.L(rig.UA + rig.FA) * .92
            a1, a2 = 2.2 + .9 * S_(d * 4.2), 2.0 + .9 * S_(d * 3.6 + 1.5)      # brazos agitándose
            p.rh = (sh[0] + la * S_(a1), sh[1] - la * math.cos(a1) * .9)
            p.lh = (sh[0] - la * S_(a2) * .8, sh[1] - la * math.cos(a2) * .9)
            hip = (p.x, p.y); ll = rig.L(rig.TH + rig.SH) * .9                  # piernas pedaleando
            b1, b2 = .35 * S_(d * 3.3), .35 * S_(d * 3.3 + math.pi)
            p.rf = (hip[0] + ll * S_(b1 + .15), hip[1] + ll * math.cos(b1) * .92)
            p.lf = (hip[0] + ll * S_(b2 - .1), hip[1] + ll * math.cos(b2) * .92)
            p.knee = 1
            p.look = (.2 * S_(d * 2), -.7 if t < CHOQUE + .4 else .3)
            p.brow, p.brow_up = 1.0, .8; p.mouth = .8 if t < CHOQUE + 1.2 else .45; p.mouth_w = .45
            p.head = .12 * S_(d * 2.2) - (.25 * math.exp(-(t - CHOQUE) * 4) if t > CHOQUE else 0)
    p.blink = blink_at(t, 3)
    return p

def morales_pose(fig, t):
    rig = fig.rig; p = Pose(x=2520, facing=-1, turn=.55)
    stand(rig, p, SUELO, t, seed=4)
    sh = shoulder_of(rig, p)
    if t < LANZA:                                                # trabaja con la barra
        k = S_(t * 2.2)
        p.rh = (sh[0] - 70, sh[1] + 120 + 30 * k); p.lh = (sh[0] - 40, sh[1] + 150 + 30 * k)
        p.look = (-.4, .4)
    else:
        d = t - LANZA
        lift = 40 * (1 - math.exp(-d * 1.2)) + 6 * S_(d * 2)
        p.y -= lift; p.lf = (p.lf[0], p.lf[1] - lift * .9); p.rf = (p.rf[0] + 10, p.rf[1] - lift)
        sh = shoulder_of(rig, p)
        p.lh = (2660, 700); p.rh = (sh[0] - 90, sh[1] - 60 - 20 * S_(d * 3))        # se agarra a la jaula
        p.look = (-.7, -.5); p.brow, p.brow_up = 1, .8; p.mouth = .7
    p.blink = blink_at(t, 7)
    return p

def main(d, salida):
    L, M = Figura(LEO), Figura(MOR); gal = Galeria(); post = Post(); polvo = Polvo(260, (0, TECHO, 4200, SUELO), seed=5)
    rnd = random.Random(8); burbujas = [(2460 + rnd.uniform(-120, 120), rnd.uniform(.5, 2.5), rnd.uniform(5, 14)) for _ in range(14)]
    subs = Subs()
    subs.add(.5, 8.6, "Era un martes de finales de otoño, y yo estaba cincuenta metros bajo Park Avenue, pensando en qué cenaría Vera aquella noche.")
    subs.add(T_N2 + .25, T_N2 + 1.9, "No hubo terremoto.")
    subs.add(T_N2 + 2.3, T_N2 + 4.2, "Tampoco un trueno.")
    subs.add(T_N2 + 4.45, T_N2 + 8.4, "Hubo un segundo en el que mi propio paso me levantó medio metro del suelo.")
    wav = os.path.join(os.path.dirname(os.path.abspath(salida)), "mix_stick.wav")
    mezclar(wav, [(os.path.join(d, "leo_p1_n1.wav"), .5), (os.path.join(d, "leo_p1_n2.wav"), T_N2)], FIN, ambiente="tunel",
            golpes=[(12.0, "rumor"), (LANZA - .15, "silbido"), (CHOQUE, "metal"), (CHOQUE + .02, "golpe"), (18.5, "metal")])
    buf = np.zeros((H, W, 4), np.uint8); surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType); c = surf.getCanvas()
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-i", wav, "-c:a", "aac", "-b:a", "192k", "-shortest", "-c:v", "libx264", "-crf", "18",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", salida], stdin=subprocess.PIPE)
    camx = 1100
    for f in range(int(FIN * FPS)):
        t = f / FPS
        pl = leo_pose(L, t); pm = morales_pose(M, t)
        objetivo = pl.x + 160 if t < LANZA else (pl.x + 2520) / 2 - 40
        camx += (objetivo - camx) * .06
        zoom = 1.18 + .18 * ease_io(clamp((t - LANZA) / 1.2)) - .06 * ease_io(clamp((t - 17.6) / 2))
        sh = 22 * math.exp(-(t - CHOQUE) * 3.5) if t > CHOQUE else (3 if LANZA < t < CHOQUE else 0)
        cam = Camara(x=camx, y=700 - 40 * ease_io(clamp((t - LANZA) / 1.2)), zoom=zoom, shake=sh)
        c.clear(col("#000000")); c.save(); cam.aplicar(c, t)
        gal.draw(c, t, parpadeo=clamp((t - 11.4) / .3) * (1 - clamp((t - 12.8) / .3)))
        gal.manometro(c, 2150, 500, t, ease_io(clamp((t - LANZA) / 1.5)))
        gal.maquina(c, 2600, t)
        M.draw(c, pm, luz=(-.8, -.6), sombra_suelo=SUELO); casco(c, M.rig.joints(pm), M.rig.L(M.rig.R))
        # barra de hierro que cae a cámara lenta
        if t >= LANZA:
            dd = t - LANZA; by = min(SUELO + 10, 760 + 12 * dd + 24 * dd * dd); ang = 20 + 25 * dd
            c.save(); c.translate(2440, by); c.rotate(ang); c.drawRoundRect(skia.Rect(-90, -6, 90, 6), 5, 5, P("#6b6f76")); c.restore()
            if by >= SUELO + 10:                                        # burbujas gruesas que suben despacio
                t_imp = LANZA + (-12 + math.sqrt(144 + 96 * (SUELO + 10 - 760))) / 48
                for x, v, r in burbujas:
                    e = t - t_imp - (v - .5) * .3
                    if e > 0:
                        y = SUELO + 20 - e * 45 * v
                        c.drawCircle(x + 6 * S_(e * 2 + r), y, r, P("#bfe3ff", 90, stroke=2.2))
                        c.drawCircle(x + 6 * S_(e * 2 + r) - r * .35, y - r * .35, r * .25, P("#ffffff", 190))
        else:
            k = S_(t * 2.2); c.save(); c.translate(2440, 760 + 30 * k); c.rotate(20); c.drawRoundRect(skia.Rect(-90, -6, 90, 6), 5, 5, P("#6b6f76")); c.restore()
        L.draw(c, pl, luz=(-.8, -.6), sombra_suelo=SUELO); casco(c, L.rig.joints(pl), L.rig.L(L.rig.R))
        if CHOQUE <= t < CHOQUE + .35:                                  # chispa del golpe en el techo
            j = L.rig.joints(pl); a = 1 - (t - CHOQUE) / .35
            for i in range(10):
                an = math.radians(200 + i * 14); r0, r1 = 20, 20 + 90 * (1 - a * .5)
                c.drawLine(j["head"][0] + r0 * math.cos(an), TECHO + 8, j["head"][0] + r1 * math.cos(an), TECHO + 8 - r1 * math.sin(an) * .6,
                           P("#ffe7a8", int(230 * a), stroke=3))
        polvo.draw(c, t, freeze_t=LANZA)
        c.restore()
        if LANZA <= t < LANZA + .25: c.drawRect(skia.Rect(0, 0, W, H), P("#ffffff", int(150 * (1 - (t - LANZA) / .25))))
        c.drawRect(skia.Rect(0, 0, W, H), P("#000000", int(255 * max(1 - t / .6, clamp((t - (FIN - .8)) / .8)))))
        post.aplicar(c, t, grain=.05); subs.draw(c, t)
        enc.stdin.write(buf.tobytes())
    enc.stdin.close(); enc.wait()

if __name__ == "__main__":
    main(*sys.argv[1:3])
