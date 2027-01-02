"""Demo del títere anime de Leo (Inochi2D): voz, boca sincronizada, giro de cabeza, parpadeo, respiración, pelo con física.
uso: python titeres/demo_anime.py voz.wav modelo.inp fondo.jpg salida.mp4 "texto" """
import math, subprocess, sys, os
import numpy as np, skia
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "stickman"))
from motor import P, col, leer_wav, noise, blink_at, Post, Subs, mezclar, W, H

RENDER = os.path.join(os.path.dirname(__file__), "..", "inochi/render/target/release/inochi-render")
FPS = 30
PW = 1080

def controles(voz, t0, dur, ruta):
    a, sr = leer_wav(voz); hop = sr // FPS; n = len(a) // hop
    fr = a[:n * hop].reshape(n, hop)
    rms = np.sqrt((fr ** 2).mean(1)); zc = (np.abs(np.diff(np.sign(fr), axis=1)) > 0).mean(1)
    o = np.convolve(np.clip(rms / (np.percentile(rms, 95) + 1e-6), 0, 1.2), [.25, .5, .25], "same")
    ataque = np.clip(np.diff(o, prepend=0) * 4, 0, 1)
    N = int(dur * FPS); L = []; nod = 0.0; forma, hold = 0, 0
    for f in range(N):
        t = f / FPS; i = int((t - t0) * FPS); hab = 0 <= i < len(o)
        op = float(o[i]) if hab else 0.0
        wd = float(np.clip(zc[i] * 5, 0, 1)) if hab else 0.0
        nod = nod * .86 + (float(ataque[i]) if hab else 0) * .5
        # forma de boca: 0 cerrada, 1 A, 2 E, 4 O (se mantiene al menos 3 fotogramas)
        quiere = 0 if op < .16 else (2 if wd > .62 else (1 if op > .62 else 4))
        hold -= 1
        if quiere != forma and hold <= 0: forma, hold = quiere, 3
        yaw = .45 * noise(t * .3, 1) + (.15 if hab else 0)
        pitch = .25 * noise(t * .27, 2) - .5 * nod
        bl = blink_at(t, 7, 3.0)
        L += [f"{f},Head:: Yaw-Pitch,{yaw:.3f},{pitch:.3f}",
              f"{f},Head:: Roll,{.35 * noise(t * .22, 3):.3f},0",
              f"{f},Body:: Roll,{.3 * noise(t * .15, 5):.3f},0",
              f"{f},Mouth:: Shape,{forma + .001:.3f},0",
              f"{f},Mouth:: Open,{min(1, op):.3f},0",
              f"{f},Eye:: Blink,{max(.001, bl):.3f},0",
              f"{f},Brow,{.001 + .6 * nod:.3f},0",
              f"{f},Breath,{.5 + .5 * math.sin(t * 2 * math.pi / 3.6):.3f},0",
              f"{f},Arm:: Left:: Move,{.001 + .08 * noise(t * .2, 6):.3f},0",
              f"{f},Arm:: Right:: Move,{.001 + .08 * noise(t * .2, 7):.3f},0"]
    open(ruta, "w").write("\n".join(L))
    return N

def main(voz, modelo, fondo, salida, texto):
    tmp = os.path.dirname(os.path.abspath(salida))
    a, sr = leer_wav(voz); vd = len(a) / sr
    t0, dur = .6, vd + 1.6
    csvp = os.path.join(tmp, "ctl_anime.csv"); N = controles(voz, t0, dur, csvp)
    subs, post = Subs(), Post(); subs.add(t0, t0 + vd, texto)
    wav = os.path.join(tmp, "mix_anime.wav"); mezclar(wav, [(voz, t0)], dur, ambiente="viento")
    from PIL import Image, ImageFilter
    bgp = os.path.join(tmp, "fondo_borroso.png")
    Image.open(fondo).convert("RGB").resize((W, H)).filter(ImageFilter.GaussianBlur(12)).save(bgp)
    bg = skia.Image.open(bgp)
    pr = subprocess.Popen([RENDER, modelo, csvp, str(PW), str(PW), str(N), str(FPS), "0", "-30", "1.85"],
                          stdout=subprocess.PIPE, env={**os.environ, "EGL_PLATFORM": "surfaceless"})
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType); c = surf.getCanvas()
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-i", wav, "-c:a", "aac", "-b:a", "192k", "-shortest", "-c:v", "libx264", "-crf", "18",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", salida], stdin=subprocess.PIPE)
    for f in range(N):
        t = f / FPS
        img = skia.Image.frombytes(pr.stdout.read(PW * PW * 4), (PW, PW), colorType=skia.kRGBA_8888_ColorType,
                                   alphaType=skia.kPremul_AlphaType)
        z = 1.08 + .04 * t / dur
        c.save(); c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-W / 2 - 20 * t / dur, -H / 2)
        c.drawImageRect(bg, skia.Rect(0, 0, W, H), skia.SamplingOptions(skia.FilterMode.kLinear))
        c.restore()
        c.drawRect(skia.Rect(0, 0, W, H), P("#0b1220", 95))
        c.drawOval(skia.Rect(560, 980, 1360, 1120), P("#000000", 110, blur=40))
        c.drawImageRect(img, skia.Rect(420, 0, 420 + 1080, 1080), skia.SamplingOptions(skia.FilterMode.kLinear))
        post.aplicar(c, t, grain=.03)
        subs.draw(c, t)
        enc.stdin.write(buf.tobytes())
    enc.stdin.close(); enc.wait(); pr.wait()

if __name__ == "__main__":
    main(*sys.argv[1:6])
