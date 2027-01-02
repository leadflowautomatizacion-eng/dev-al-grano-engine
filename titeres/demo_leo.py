"""Escena de prueba: Leo narra (voz NachoAudio) en plano medio sobre la estación inundada."""
import sys, os, json, math, subprocess
import numpy as np, skia
from PIL import Image
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "stickman"))
from motor import P, col, leer_wav, noise, blink_at, Post, Subs, mezclar, W, H
from titere import Titere

FPS = 30

def analizar(wav):
    a, sr = leer_wav(wav); hop = sr // FPS; n = len(a) // hop
    fr = a[:n * hop].reshape(n, hop)
    rms = np.sqrt((fr ** 2).mean(1)); zc = (np.abs(np.diff(np.sign(fr), axis=1)) > 0).mean(1)
    o = np.convolve(np.clip(rms / (np.percentile(rms, 95) + 1e-6), 0, 1.3), [.25, .5, .25], "same")
    return o, zc, n / FPS

def main(hoja, fondo, salida, lineas):
    t = Titere(hoja, json.load(open(os.path.join(AQUI, "leo_rig.json"))))
    # pista: líneas seguidas con pausa
    pistas, t0 = [], 0.8
    for wav, txt in lineas:
        o, zc, d = analizar(wav); pistas.append((wav, txt, t0, o, zc, d)); t0 += d + 0.7
    dur = t0 + 0.6
    tmp = os.path.dirname(os.path.abspath(salida))
    mix = os.path.join(tmp, "mix_leo.wav")
    mezclar(mix, [(p[0], p[2]) for p in pistas], dur, ambiente="interior")
    subs = Subs()
    for wav, txt, a0, o, zc, d in pistas: subs.add(a0, a0 + d, txt)
    # fondo: ilustración con leve desenfoque (profundidad de campo)
    fimg = skia.Image.open(fondo)
    blur = skia.Paint(ImageFilter=skia.ImageFilters.Blur(3, 3))
    post = Post()
    buf = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType); c = surf.getCanvas()
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-i", mix, "-c:a", "aac", "-b:a", "192k", "-shortest", "-c:v", "libx264", "-crf", "18",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", salida], stdin=subprocess.PIPE)
    boca_prev, hold, nod = "cerrada", 0, 0.0
    for f in range(int(dur * FPS)):
        tt = f / FPS
        op = wd = 0.0; hablando = False; at = 0.0
        for wav, txt, a0, o, zc, d in pistas:
            i = int((tt - a0) * FPS)
            if 0 <= i < len(o):
                hablando = True; op = float(o[i]); wd = float(zc[i])
                at = max(0.0, op - float(o[i - 2])) if i >= 2 else 0
        # boca: cerrada / O / E / A según apertura y tipo de sonido, con mínimo de 2 fotogramas
        if op < .14: b = "cerrada"
        elif op > .62: b = "A"
        elif wd > .16: b = "E"
        else: b = "O"
        if b != boca_prev and hold < 2: b = boca_prev
        hold = hold + 1 if b == boca_prev else 0
        boca_prev = b
        if not hablando: b = "sonrisa" if tt > dur - 0.9 else "cerrada"
        nod = nod * .85 + at * .9
        st = {
            "boca": b,
            "ojos": blink_at(tt, 3, 3.6),
            "mirar": (.35 * noise(tt * .3, 7) + (.3 if not hablando else 0), .2 * noise(tt * .25, 8)),
            "cabeza_rot": 2.2 * noise(tt * .4, 1) + 2.5 * nod,
            "cabeza_dy": 10 * nod, "giro": .5 * noise(tt * .22, 2) - (.35 if not hablando else 0),
            "cejas": min(1, 1.6 * nod) + (.25 if hablando else 0),
            "resp": .5 + .5 * math.sin(tt * 2 * math.pi / 3.6),
            "torso_rot": .8 * noise(tt * .2, 5),
        }
        # gestos: mano abierta explicando en la 1.ª línea, puño/señalar en la 2.ª
        w1 = pistas[0]; g1 = min(1, max(0, (tt - w1[2] - 2.2) / .45)) - min(1, max(0, (tt - w1[2] - 6.4) / .6))
        e = g1 * g1 * (3 - 2 * g1)
        st["brazo_der"] = 85 - 95 * e + 6 * e * math.sin(tt * 3)
        st["mano_der"] = "abierta_der" if e > .35 else "abierta_der_baja"
        if len(pistas) > 1:
            w2 = pistas[1]; g2 = min(1, max(0, (tt - w2[2] - 0.3) / .35)) - min(1, max(0, (tt - w2[2] - 2.6) / .5))
            e2 = g2 * g2 * (3 - 2 * g2)
            st["brazo_izq"] = 95 + 110 * e2
            st["mano_izq"] = "puno_izq" if e2 > .35 else "abierta_izq_baja"
        # cámara: empuje lento
        z = 1.0 + .06 * tt / dur
        c.save(); c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-W / 2, -H / 2)
        c.drawImageRect(fimg, skia.Rect(-20 - 12 * tt / dur * 20, -12, W + 20, H + 12), skia.SamplingOptions(skia.FilterMode.kLinear), blur)
        c.drawRect(skia.Rect(0, 0, W, H), P("#0b1a22", 50))
        # sombra de contacto/luz de relleno detrás del personaje
        c.drawOval(skia.Rect(1000, 420, 1560, 1200), P("#000000", 70, blur=60))
        t.dibujar(c, 1270, 590, 1.18, st)
        c.restore()
        post.aplicar(c, tt, grain=.03)
        subs.draw(c, tt)
        enc.stdin.write(buf.tobytes())
    enc.stdin.close(); enc.wait()

if __name__ == "__main__":
    V = "/tmp/claude-0/s/704538450884/scratchpad/sm/voz/"
    main(sys.argv[1], sys.argv[2], sys.argv[3], [
        (V + "p1_n1.wav", "Era un martes de finales de otoño, y yo estaba cincuenta metros bajo Park Avenue, pensando en qué cenaría Vera aquella noche."),
        (V + "p1_n2.wav", "No hubo terremoto. Tampoco un trueno. Hubo un segundo en el que mi propio paso me levantó medio metro del suelo.")])
