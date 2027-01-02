"""Escena de acción estilo «cómic animado» (cap. 1: la gravedad falla bajo Park Avenue).
Viñetas de Gemini animadas por código: cámara, temblor, parallax del personaje recortado, luces que parpadean,
polvo, gotas suspendidas, destello, líneas de velocidad, voz, subtítulos y sonido.
uso: python escenas/accion_cap1.py <carpeta_recursos> salida.mp4
recursos: caminar.jpg, cara.jpg, tunel_vacio.jpg, leo_flota.png, leo_p1_n1.wav, leo_p1_n2.wav"""
import math, os, random, subprocess, sys
import numpy as np, skia
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "stickman"))
from motor import P, col, Post, Subs, mezclar, noise, W, H
from vineta_viva import Vineta, texturas_parpadeo, nivel_parpadeo
S = math.sin

FPS = 30
T_N2 = 9.2                       # entrada de la segunda frase
CORTE_1, CORTE_2, LEVANTA, FIN = 8.8, 13.5, 15.6, 20.2
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def back(x): x = min(1, max(0, x)); s = 1.6; x -= 1; return x * x * ((s + 1) * x + s) + 1

class Escena:
    def __init__(self, d):
        L = lambda n: skia.Image.open(os.path.join(d, n))
        self.caminar, self.cara, self.tunel, self.leo = L("caminar.jpg"), L("cara.jpg"), L("tunel_vacio.jpg"), L("leo_flota.png")
        J = lambda n: os.path.join(d, n)
        self.v_caminar = Vineta([self.caminar] * 3)
        self.v_cara = Vineta(texturas_parpadeo(J("cara.jpg"), [(843, 418, 90, 54), (1160, 418, 88, 54)]))
        self.v_leo = Vineta(texturas_parpadeo(J("leo_flota.png"), [(933, 189, 17, 13), (996, 189, 15, 13)]), nx=64, ny=36)
        w = 2 * math.pi
        self.asas_caminar = [(655, 830, 45, lambda t: (9 * S(w * .9 * t), 0)), (712, 835, 45, lambda t: (-9 * S(w * .9 * t), 0)),
                             (612, 650, 35, lambda t: (-6 * S(w * .9 * t), 0)), (772, 650, 35, lambda t: (6 * S(w * .9 * t), 0)),
                             (690, 520, 120, lambda t: (0, -3 * abs(S(w * .9 * t))))]
        resp = lambda t: S(w * t / 2.1)
        self.asas_cara = [(1000, 1050, 330, lambda t: (0, -7 * resp(t))),
                          (680, 930, 200, lambda t: (0, -5 * resp(t))), (1320, 930, 200, lambda t: (0, -5 * resp(t))),
                          (1000, 420, 520, lambda t: ("rot", .010 * noise(t * 1.3, 8) + .004 * S(t * 11), 1000, 880)),
                          (690, 180, 160, lambda t: (6 * S(t * 1.7), 2 * S(t * 2.1))), (1320, 200, 160, lambda t: (-5 * S(t * 1.5 + 1), 2 * S(t * 1.9))),
                          (1000, 40, 230, lambda t: (7 * S(t * 1.2 + 2), 0)),
                          (985, 735, 38, lambda t: (0, 4 * (.5 + .5 * resp(t))))]
        self.asas_leo = [(720, 430, 170, lambda t: ("rot", .13 * S(t * 2.3), 880, 330)),
                         (1235, 385, 135, lambda t: ("rot", .11 * S(t * 2.0 + 1), 1100, 335)),
                         (1010, 880, 170, lambda t: ("rot", .08 * S(t * 1.7), 990, 610)),
                         (1245, 830, 165, lambda t: ("rot", .11 * S(t * 1.9 + 2), 1090, 610)),
                         (945, 140, 70, lambda t: (5 * S(t * 3.1), -3 + 2 * S(t * 2.7))),
                         (865, 430, 85, lambda t: (3 * S(t * 4.1), -6 * S(t * 3.3))), (1110, 490, 70, lambda t: (-3 * S(t * 3.7), -5 * S(t * 4.2))),
                         (940, 205, 95, lambda t: ("rot", .05 * S(t * 1.4), 955, 280)),
                         (1000, 480, 160, lambda t: (0, -5 * S(w * t / 1.6)))]
        self.post = Post(); rnd = random.Random(4)
        self.polvo = [(rnd.random() * W, rnd.random() * H, rnd.uniform(1, 3.2), rnd.random() * 9, rnd.uniform(.2, .8)) for _ in range(110)]
        self.gotas = [(rnd.random() * W, rnd.random() * H, rnd.uniform(5, 13), rnd.random() * 7) for _ in range(34)]
        self.piedras = [(rnd.uniform(300, 1700), rnd.uniform(700, 1060), rnd.uniform(4, 11), rnd.random() * 5) for _ in range(26)]
        self.samp = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)

    def imagen(self, c, img, zoom, cx, cy, dx=0, dy=0, rot=0, paint=None):
        """dibuja una viñeta 2000x1125 llenando la pantalla, con zoom centrado en (cx, cy) de la imagen"""
        s = W / img.width() * zoom
        hw, hh = W / 2 / s, H / 2 / s                     # sin bordes negros: el encuadre no sale de la viñeta
        if img is not self.leo:
            cx = min(max(cx, hw), img.width() - hw); cy = min(max(cy, hh), img.height() - hh)
        c.save(); c.translate(W / 2 + dx, H / 2 + dy); c.rotate(rot); c.scale(s, s); c.translate(-cx, -cy)
        c.drawImage(img, 0, 0, self.samp, paint); c.restore()

    def luces(self, c, pts, zoom, cx, cy, t, dx=0, dy=0, fuerza=1.0):
        s = W / 2000 * zoom
        for k, (x, y, r) in enumerate(pts):
            fl = .75 + .25 * noise(t * 6 + k * 3.1, k) + (-.6 if (int(t * 11 + k * 7) % 53 == 0) else 0)
            X = W / 2 + dx + (x - cx) * s; Y = H / 2 + dy + (y - cy) * s
            c.drawCircle(X, Y, r * s * 2.4, P("#ffb04a", max(0, int(70 * fl * fuerza)), blur=r * s * 1.4))

    def polvo_draw(self, c, t, subir=0.0, alpha=1.0):
        for x, y, r, ph, v in self.polvo:
            X = (x + 18 * math.sin(t * .4 + ph)) % W
            Y = (y - t * 14 * v - subir * t * 40 * v) % H
            c.drawCircle(X, Y, r, P("#ffd9a0", int(70 * alpha * (.5 + .5 * math.sin(t * 2 + ph))), blur=r * .8))

    def frame(self, c, t):
        c.clear(col("#000000"))
        if t < CORTE_1:                                   # 1. caminando por el túnel
            u = t / CORTE_1
            z = 1.0 + .16 * ease(u); cx = 1000 - 240 * ease(u); cy = 580 + 10 * ease(u)
            bob = 4 * math.sin(t * 2 * math.pi * .9); sway = 3 * math.sin(t * math.pi * .9)
            self.v_caminar.dibujar(c, self.asas_caminar, t, z, cx, cy, sway, bob)
            self.luces(c, [(497, 292, 26), (983, 480, 12), (1137, 530, 8), (1688, 380, 26), (1520, 505, 10), (1470, 545, 7)],
                       z, cx, cy, t, sway, bob)
            self.polvo_draw(c, t)
            for x, y, L_, ph in self.gotas[:18]:        # goteo del techo
                Y = ((t + ph) * 520) % (H + 200) - 100
                c.drawLine(x, Y, x, Y + L_, P("#cfe6ff", 90, stroke=1.6))
            c.drawRect(skia.Rect(0, 0, W, H), P("#000000", int(255 * (1 - ease(t / .6)))))
        elif t < CORTE_2:                                 # 2. primer plano: algo no va bien
            u = (t - CORTE_1) / (CORTE_2 - CORTE_1)
            lat = max(0, math.sin((t - CORTE_1) * 2 * math.pi / .85)) ** 8   # latido
            z = 1.05 + .14 * ease(u) + .012 * lat
            tr = .8 + 3.5 * u
            dx, dy = tr * noise(t * 9, 1), tr * noise(t * 9, 2)
            self.v_cara.dibujar(c, self.asas_cara, t, z, 1000, 470 - 40 * ease(u), dx, dy, parpadeo=nivel_parpadeo(t - CORTE_1 + 1.0, 3, 1.6))
            self.polvo_draw(c, t, alpha=.6)
            c.drawRect(skia.Rect(0, 0, W, H), P("#ff3b1f", int(26 * lat)))
        else:                                             # 3. la gravedad falla
            k = t - CORTE_2; lv = t - LEVANTA
            z = 1.06 + .05 * ease(k / 6); cx = 1000 + 40 * ease(k / 6); cy = 560
            sh = 0.0 if lv < 0 else 26 * math.exp(-lv * 3.2)
            sx, sy = sh * noise(t * 30, 3), sh * noise(t * 30, 4)
            self.imagen(c, self.tunel, z, cx, cy, sx, sy)
            self.luces(c, [(230, 385, 22), (1340, 195, 26), (750, 535, 12), (275, 565, 10), (500, 660, 8)], z, cx, cy, t, sx, sy)
            sube = 0.0 if lv < 0 else back(lv / 1.3)
            ly = 30 - 75 * sube + (6 * math.sin(lv * 2.1) if lv > 0 else 1.5 * math.sin(k * 8))
            rot = (1.8 * math.sin(lv * 1.3) if lv > 0 else 0)
            c.drawOval(skia.Rect(780, 900, 1240, 985), P("#000000", int(120 - 70 * sube), blur=26))
            amp = .35 if lv < 0 else min(1.0, .35 + lv)
            asas = [(x, y, r, (lambda f, a: (lambda tt: (lambda v: (v[0], v[1] * a, v[2], v[3]) if v[0] == "rot" else (v[0] * a, v[1] * a))(f(tt))))(f, amp))
                    for x, y, r, f in self.asas_leo]
            self.v_leo.dibujar(c, asas, t, z * 1.02, cx, cy, sx * 1.3, sy * 1.3 + ly, rot, parpadeo=nivel_parpadeo(t, 5, 2.2))
            # gotas y piedras suspendidas que suben despacio
            for x, y, r, ph in self.piedras:
                Y = y - (0 if lv < 0 else (120 * back(lv / 1.6) + lv * 18)) + 4 * math.sin(t * 1.5 + ph)
                c.drawCircle(x + sx, Y + sy, r, P("#3a352f", 230))
                c.drawCircle(x + sx - r * .3, Y + sy - r * .3, r * .35, P("#8a7f70", 160))
            for x, y, r, ph in self.gotas:
                if lv < 0: continue
                Y = y - lv * 25 + 8 * math.sin(t + ph); R = r * 1.2
                c.drawCircle(x + sx, Y + sy, R, P("#bfe3ff", 60, stroke=2))
                c.drawCircle(x + sx - R * .35, Y + sy - R * .35, R * .25, P("#ffffff", 160))
            self.polvo_draw(c, t, subir=1.0 if lv > 0 else 0)
            if 0 <= lv < .9:                              # líneas de velocidad y destello
                a = 1 - lv / .9; rnd = random.Random(int(t * 30))
                for _ in range(70):
                    ang = rnd.random() * 2 * math.pi; r0 = rnd.uniform(380, 520)
                    c.drawLine(W / 2 + math.cos(ang) * r0, H / 2 + math.sin(ang) * r0,
                               W / 2 + math.cos(ang) * 1500, H / 2 + math.sin(ang) * 1500, P("#ffffff", int(120 * a), stroke=rnd.uniform(1.5, 4)))
                c.drawRect(skia.Rect(0, 0, W, H), P("#ffffff", int(200 * max(0, 1 - lv / .25))))
            c.drawRect(skia.Rect(0, 0, W, H), P("#000000", int(255 * ease((t - (FIN - .8)) / .8))))
        self.post.aplicar(c, t, grain=.045)

def main(d, salida):
    e = Escena(d); subs = Subs()
    n1, n2 = os.path.join(d, "leo_p1_n1.wav"), os.path.join(d, "leo_p1_n2.wav")
    subs.add(.5, 8.6, "Era un martes de finales de otoño, y yo estaba cincuenta metros bajo Park Avenue, pensando en qué cenaría Vera aquella noche.")
    subs.add(T_N2 + .25, T_N2 + 1.9, "No hubo terremoto.")
    subs.add(T_N2 + 2.3, T_N2 + 4.2, "Tampoco un trueno.")
    subs.add(T_N2 + 4.45, T_N2 + 8.4, "Hubo un segundo en el que mi propio paso me levantó medio metro del suelo.")
    wav = os.path.join(os.path.dirname(os.path.abspath(salida)), "mix_accion.wav")
    mezclar(wav, [(n1, .5), (n2, T_N2)], FIN, ambiente="tunel",
            golpes=[(CORTE_2 - 1.2, "rumor"), (LEVANTA - .15, "silbido"), (LEVANTA, "golpe"), (LEVANTA + .05, "metal")])
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType); c = surf.getCanvas()
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-i", wav, "-c:a", "aac", "-b:a", "192k", "-shortest", "-c:v", "libx264", "-crf", "18",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", salida], stdin=subprocess.PIPE)
    for f in range(int(FIN * FPS)):
        t = f / FPS; e.frame(c, t); subs.draw(c, t); enc.stdin.write(buf.tobytes())
    enc.stdin.close(); enc.wait()

if __name__ == "__main__":
    main(*sys.argv[1:3])
