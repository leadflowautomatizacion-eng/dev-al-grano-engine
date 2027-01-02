"""Demo Inochi2D: títere hablando con boca sincronizada, parpadeo, cabeza, gesto y respiración sobre fondo."""
import math, subprocess, sys, os
import numpy as np, skia
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "stickman"))
from motor import P, col, leer_wav, noise, blink_at, Post, Subs, mezclar, W, H
from primerplano import Bokeh

RENDER = os.path.join(os.path.dirname(__file__), "render/target/release/inochi-render")
FPS = 30

def controles(voz, t0, dur, ruta):
    a, sr = leer_wav(voz)
    hop = sr // FPS
    n = len(a) // hop
    rms = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1))
    zc = (np.abs(np.diff(np.sign(a[:n * hop].reshape(n, hop)), axis=1)) > 0).mean(1)
    o = np.clip(rms / (np.percentile(rms, 95) + 1e-6), 0, 1.2)
    o = np.convolve(o, [.25, .5, .25], "same")
    ataque = np.clip(np.diff(o, prepend=0) * 4, 0, 1)
    N = int(dur * FPS)
    L = []
    nod = 0.0
    for f in range(N):
        t = f / FPS
        i = int((t - t0) * FPS)
        op = float(o[i]) if 0 <= i < len(o) else 0.0
        wd = float(np.clip(zc[i] * 5, 0, 1)) if 0 <= i < len(o) else .5
        at = float(ataque[i]) if 0 <= i < len(o) else 0.0
        nod = nod * .86 + at * .5                                     # cabeceo al acentuar
        hablando = 0 <= i < len(o)
        yaw = .25 * noise(t * .35, 1) + (.12 if hablando else 0)
        pitch = .12 * noise(t * .3, 2) - .35 * nod + (.05 if hablando else -.05)
        bl = blink_at(t, 7, 3.2)
        L += [f"{f},Mouth:: Shape,{.35 + .6 * wd:.3f},{min(1, op * 1.1):.3f}",
              f"{f},Head:: Yaw-Pitch,{yaw:.3f},{pitch:.3f}",
              f"{f},Head:: Roll,{.2 * noise(t * .25, 3):.3f},0",
              f"{f},Body:: Yaw-Pitch,{.35 * yaw:.3f},{.15 * pitch:.3f}",
              f"{f},Eye:: Left:: Blink,{bl:.3f},0", f"{f},Eye:: Right:: Blink,{bl:.3f},0",
              f"{f},Eye:: Left:: Move,{-.4 * yaw:.3f},0", f"{f},Eye:: Right:: Move,{-.4 * yaw:.3f},0",
              f"{f},Breath,{.5 + .5 * math.sin(t * 2 * math.pi / 3.4):.3f},0",
              f"{f},Body:: X:: Move,{.15 * noise(t * .2, 4):.3f},0"]
        # gesto: levanta el brazo al decir «déjame volar» y lo baja al final
        g = min(1, max(0, (t - (t0 + .5)) / .5)) - min(1, max(0, (t - (t0 + 4.2)) / .7))
        L.append(f"{f},Arm:: Right:: Move,{.8 * g:.3f},0")
    open(ruta, "w").write("\n".join(L))
    return N

def main(voz, salida, modelo, texto):
    tmp = os.path.dirname(salida)
    a, sr = leer_wav(voz); vd = len(a) / sr
    t0, dur = 1.0, vd + 2.2
    csvp = os.path.join(tmp, "ctl.csv")
    N = controles(voz, t0, dur, csvp)
    PW = 1080
    bk, post, subs = Bokeh(), Post(), Subs()
    subs.add(t0, t0 + vd, texto)
    wav = os.path.join(tmp, "mix.wav")
    mezclar(wav, [(voz, t0)], dur, ambiente="viento")
    pr = subprocess.Popen([RENDER, modelo, csvp, str(PW), str(PW), str(N), str(FPS), "0", "1250", "0.5"],
                          stdout=subprocess.PIPE, env={**os.environ, "EGL_PLATFORM": "surfaceless"})
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType); c = surf.getCanvas()
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-i", wav, "-c:a", "aac", "-b:a", "192k", "-shortest", "-c:v", "libx264", "-crf", "18",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", salida], stdin=subprocess.PIPE)
    for f in range(N):
        t = f / FPS
        raw = pr.stdout.read(PW * PW * 4)
        img = skia.Image.frombytes(raw, (PW, PW), colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kUnpremul_AlphaType)
        c.save()
        z = 1 + .04 * (t / dur)                                       # acercamiento lento de cámara
        c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-W / 2, -H / 2)
        bk.draw(c, t)
        c.drawRect(skia.Rect(0, 0, W, H), P(shader=skia.GradientShader.MakeLinear(
            [skia.Point(0, 0), skia.Point(W, 0)], [col("#ffb35c", 80), col("#ffb35c", 0)])))
        c.drawOval(skia.Rect(700, 1000, 1500, 1120), P("#000000", 90, blur=30))
        c.drawImageRect(img, skia.Rect(560, 0, 560 + 1240, 1240), skia.SamplingOptions(skia.FilterMode.kLinear))
        c.restore()
        post.aplicar(c, t, grain=.035)
        subs.draw(c, t)
        enc.stdin.write(buf.tobytes())
    enc.stdin.close(); enc.wait(); pr.wait()

if __name__ == "__main__":
    main(*sys.argv[1:5])
