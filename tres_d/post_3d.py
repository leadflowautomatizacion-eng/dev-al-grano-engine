"""Posproducción de la prueba 3D: brillo de lámparas, grano, viñeta, polvo, subtítulos, destello y audio.
uso: python tres_d/post_3d.py <carpeta_png> <carpeta_voces> salida.mp4"""
import math, os, random, subprocess, sys
import numpy as np, cv2, skia
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "stickman"))
from motor import P, Subs, mezclar, W, H
FPS, FIN, T_N2, LANZA, CHOQUE = 30, 20.2, 9.2, 15.6, 16.05

def main(pngs, voces, salida):
    subs = Subs()
    subs.add(.5, 8.6, "Era un martes de finales de otoño, y yo estaba cincuenta metros bajo Park Avenue, pensando en qué cenaría Vera aquella noche.")
    subs.add(T_N2 + .25, T_N2 + 1.9, "No hubo terremoto.")
    subs.add(T_N2 + 2.3, T_N2 + 4.2, "Tampoco un trueno.")
    subs.add(T_N2 + 4.45, T_N2 + 8.4, "Hubo un segundo en el que mi propio paso me levantó medio metro del suelo.")
    wav = os.path.join(os.path.dirname(os.path.abspath(salida)), "mix_3d.wav")
    mezclar(wav, [(os.path.join(voces, "leo_p1_n1.wav"), .5), (os.path.join(voces, "leo_p1_n2.wav"), T_N2)], FIN, ambiente="tunel",
            golpes=[(12.0, "rumor"), (LANZA - .15, "silbido"), (CHOQUE, "metal"), (CHOQUE + .02, "golpe"), (17.0, "metal")])
    rnd = random.Random(5)
    polvo = [(rnd.random() * W, rnd.random() * H, rnd.uniform(1, 3.4), rnd.random() * 7, rnd.uniform(.3, 1)) for _ in range(140)]
    yy, xx = np.mgrid[0:H, 0:W]; vig = (1 - .55 * (((xx - W / 2) / (W * .62)) ** 2 + ((yy - H / 2) / (H * .62)) ** 2)).clip(.25, 1)[..., None]
    grade = np.array([1.08, .98, .84], np.float32)                     # tono cálido de túnel
    buf = np.zeros((H, W, 4), np.uint8); surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType); c = surf.getCanvas()
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-i", wav, "-c:a", "aac", "-b:a", "192k", "-shortest", "-c:v", "libx264", "-crf", "18",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", salida], stdin=subprocess.PIPE)
    for f in range(int(FIN * FPS)):
        t = f / FPS
        im = cv2.cvtColor(cv2.imread(os.path.join(pngs, f"{f:05d}.png")), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
        m = ((im[..., 0] > .8) & (im[..., 1] > .65) & (im[..., 2] < .8)).astype(np.float32)   # lámparas
        glow = cv2.GaussianBlur(m, (0, 0), 38)[..., None] * np.array([1, .62, .28]) * 4.5 + cv2.GaussianBlur(m, (0, 0), 9)[..., None] * 1.2
        im = im * grade * vig + glow * .6
        im = 1 - (1 - im.clip(0, 1)) * (1 - glow.clip(0, 1) * .35)
        im += np.random.default_rng(f).normal(0, .018, (H, W, 1)).astype(np.float32)
        buf[..., :3] = (im.clip(0, 1) * 255).astype(np.uint8); buf[..., 3] = 255
        sube = 0 if t < LANZA else 1
        for x, y, r, ph, v in polvo:                                    # polvo que se queda flotando
            tt = t if t < LANZA else LANZA + .6 * (1 - math.exp(-(t - LANZA) / .6))
            X = (x + 14 * tt * v) % W + (3 * math.sin(t * .7 + ph) if sube else 0)
            Y = (y + 22 * tt * v) % H + (2 * math.cos(t * .5 + ph) if sube else 0)
            c.drawCircle(X, Y, r, P("#ffd9a0", int(90 * v), blur=r * .7))
        if LANZA <= t < LANZA + .22: c.drawRect(skia.Rect(0, 0, W, H), P("#ffffff", int(170 * (1 - (t - LANZA) / .22))))
        if CHOQUE <= t < CHOQUE + .12: c.drawRect(skia.Rect(0, 0, W, H), P("#ffffff", int(120 * (1 - (t - CHOQUE) / .12))))
        a = max(1 - t / .6, (t - (FIN - .8)) / .8, 0)
        if a > 0: c.drawRect(skia.Rect(0, 0, W, H), P("#000000", int(255 * min(1, a))))
        subs.draw(c, t)
        enc.stdin.write(buf.tobytes())
    enc.stdin.close(); enc.wait()

if __name__ == "__main__":
    main(*sys.argv[1:4])
