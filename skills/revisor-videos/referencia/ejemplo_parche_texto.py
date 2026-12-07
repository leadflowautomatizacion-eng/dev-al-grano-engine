# EJEMPLO REAL (no genérico): corrección de textos quemados en dos Shorts ya exportados.
# Las coordenadas, tiempos y textos son de esos vídeos; úsalo como plantilla del método:
#   localizar el elemento en cada fotograma -> borrar con inpaint o copiando fondo liso -> redibujar
#   el texto completo con una fuente parecida, siguiendo posición, giro y opacidad del original.
# Requiere: pip install opencv-python-headless pillow numpy ; una fuente .ttf parecida (p. ej. Outfit).

#!/usr/bin/env python3
"""Corrige SOLO los fallos de los Shorts originales, sin cambiar su diseño.
Uso: python arreglar.py s1|s2 entrada.mp4 salida.mp4 [--preview t1,t2,...]"""
import subprocess, sys, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

FONT = 'Outfit.ttf'
W, H = 1080, 1920


def font(size, weight):
    f = ImageFont.truetype(FONT, size)
    f.set_variation_by_axes([weight])
    return f


def fit(text, width, weight):
    """Tamaño de fuente para que `text` mida `width` px."""
    lo, hi = 6, 200
    while hi - lo > 1:
        m = (lo + hi) // 2
        l, t, r, b = font(m, weight).getbbox(text)
        (lo, hi) = (m, hi) if r - l <= width else (lo, m)
    return lo


def inpaint(fr, mask, r=3, it=2):
    mask = cv2.dilate(mask.astype(np.uint8) * 255, np.ones((5, 5), np.uint8), iterations=it) if it else mask.astype(np.uint8) * 255
    return cv2.inpaint(fr, mask, r, cv2.INPAINT_TELEA)


def texto_rgba(text, f, color, pad=4):
    l, t, r, b = f.getbbox(text)
    im = Image.new('RGBA', (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=f, fill=tuple(color) + (255,))
    return im, pad


def pegar(fr, im, x, y, alpha=1.0):
    """Compone RGBA `im` sobre fr (numpy RGB) en (x,y) con alpha global."""
    a = np.array(im).astype(np.float32)
    x, y = int(round(x)), int(round(y))
    h, w = a.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    sub = a[y0 - y:y1 - y, x0 - x:x1 - x]
    al = sub[..., 3:4] / 255 * alpha
    reg = fr[y0:y1, x0:x1].astype(np.float32)
    fr[y0:y1, x0:x1] = (reg * (1 - al) + sub[..., :3] * al).astype(np.uint8)


def bbox(m):
    ys, xs = np.where(m)
    if len(xs) == 0:
        return None
    return xs.min(), ys.min(), xs.max(), ys.max()


def rojo(r):
    return (r[..., 0] > 180) & (r[..., 1] < 120) & (r[..., 2] < 150)

# ----------------------------------------------------------------------------- Short 1

class Short1:
    def __init__(self):
        # cabecera: "380€ EN UNA NOCHE" (verde) -> "380 $ EN UNA NOCHE"
        # tamaño y posición calibrados con "EN UNA NOCHE" original: x 364..921, E de y 371 a 422
        self.fh = font(fit('EN UNA NOCHE', 921 - 364, 800), 800)
        txt = '380 $ EN UNA NOCHE'
        self.cab, pad = texto_rgba(txt, self.fh, (46, 227, 156))
        l, t, r, b = self.fh.getbbox(txt)
        lE, tE, rE, bE = self.fh.getbbox('E')
        self.cab_x = (156 + 921) / 2 - (r - l) / 2 - pad
        self.cab_y = 371 - pad - (tE - t)
        # línea de tokens completa (gris), alineada a la derecha dentro del lienzo
        self.ft = font(fit('120.000 tokens por un simple salu', 1078 - 824, 600), 600)
        self.tok, self.tok_pad = texto_rgba('120.000  tokens  por  un  simple  saludo', self.ft, (136, 144, 160))
        # etiqueta roja: texto completo dentro de la etiqueta
        self.fe = font(26, 800)
        self.ref_precio = (888, 924)
        self.ref_area_precio = None
        self.ref_area_tag = None

    def etiqueta(self, h):
        txt = 'cientos $/día'
        f = font(max(10, int(h * 0.52)), 800)
        l, t, r, b = f.getbbox(txt)
        tw, th = r - l, b - t
        padx, flecha = int(h * 0.30), int(h * 0.42)
        w = tw + 2 * padx + flecha
        im = Image.new('RGBA', (w + 4, h + 4), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.polygon([(2, 2), (w - flecha + 2, 2), (w + 2, h / 2 + 2), (w - flecha + 2, h + 2), (2, h + 2)],
                  fill=(254, 76, 94, 255))
        d.text((2 + padx - l, 2 + (h - th) / 2 - t), txt, font=f, fill=(15, 15, 20, 255))
        return im

    def frame(self, fr, i):
        # 1) cabecera (estática)
        reg = fr[355:440, 120:960]
        m = (reg[..., 1] > 110) & (reg[..., 1].astype(int) - reg[..., 0] > 50)
        if m.sum() > 500:
            sub = inpaint(np.ascontiguousarray(reg), m, 4)
            fr[355:440, 120:960] = sub
            pegar(fr, self.cab, self.cab_x, self.cab_y)

        # 2) etiqueta roja recortada (sigue su posición y giro)
        y0, y1, x0, x1 = 760, 990, 430, 830
        win = fr[y0:y1, x0:x1]
        m = rojo(win).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        if n > 1:
            k = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])
            area = st[k, cv2.CC_STAT_AREA]
            if area > 600:
                if self.ref_area_tag is None or area > self.ref_area_tag:
                    self.ref_area_tag = max(area, 4500)
                comp = lab == k
                cnt, _ = cv2.findContours(comp.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                c = max(cnt, key=cv2.contourArea)
                (cx, cy), (rw, rh), _ = cv2.minAreaRect(c)
                rh = min(rw, rh)
                mo = cv2.moments(comp.astype(np.uint8), True)
                ang = np.degrees(0.5 * np.arctan2(2 * mo['mu11'], mo['mu20'] - mo['mu02']))
                cx, cy = mo['m10'] / mo['m00'], mo['m01'] / mo['m00']
                # borrar texto desbordado (negro) alrededor de la etiqueta y pintar la nueva
                bx = bbox(comp)
                yy0, yy1 = max(bx[1] + y0 - 6, 0), bx[3] + y0 + 6
                xx0, xx1 = bx[0] + x0 - 25, bx[2] + x0 + 30
                tag = self.etiqueta(int(round(rh)))
                rot = tag.rotate(-ang, resample=Image.BICUBIC, expand=True)
                alpha = min(1.0, area / (self.ref_area_tag * 0.9))
                pegar(fr, rot, cx + x0 - rot.width / 2, cy + y0 - rot.height / 2, alpha)

        # 3) línea "120.000 tokens..." cortada por la derecha
        y0, y1, x0, x1 = 908, 1010, 840, 1080
        win = fr[y0:y1, x0:x1]
        bp = bbox(rojo(win))
        if bp is not None and rojo(win).sum() > 150:
            area = rojo(win).sum()
            if self.ref_area_precio is None or area > self.ref_area_precio:
                self.ref_area_precio = max(area, 1200)
            dx, dy = bp[0] + x0 - self.ref_precio[0], bp[1] + y0 - self.ref_precio[1]
            ty0, ty1 = int(964 + dy), int(989 + dy)
            tx0 = int(815 + dx)
            r = fr[ty0:ty1, tx0:W]
            m = r.min(axis=2) > 70
            if m.sum() > 20:
                fr[ty0:ty1, tx0:W] = inpaint(np.ascontiguousarray(r), m, 3)
            alpha = min(1.0, area / (self.ref_area_precio * 0.9))
            l, t, rr, b = self.ft.getbbox('120.000')
            x = W - 14 - self.tok.width + self.tok_pad
            pegar(fr, self.tok, x, 969 + dy - self.tok_pad, alpha)
        return fr

# ----------------------------------------------------------------------------- Short 2

class Short2:
    LABELS = [  # (texto, color, ventana etiqueta cortada y0,y1, fila nombre y0,y1)
        ('8 años', (92, 155, 215), (880, 912), (855, 882)),
        ('30 años', (135, 141, 154), (978, 1008), (950, 980)),
        ('2 días', (64, 201, 163), (1074, 1104), (1048, 1078)),
    ]

    def __init__(self):
        self.fl = font(fit('React', 569 - 515, 700), 700)
        self.imgs = [texto_rgba(t, self.fl, c) for t, c, _, _ in self.LABELS]
        self.ref = [None] * 3

    def frame(self, fr, i):
        # 1) "350k▯": quitar la caja de glifo inexistente
        # la caja ocupa x 893..901; el fondo de la tarjeta es liso: se rellena con el fondo de su derecha
        if (fr[748:768, 893:902].max(axis=2) > 100).sum() > 15:
            fr[744:772, 892:904] = fr[744:772, 906:918]
        # 2) etiquetas cortadas a la derecha -> completas, a la altura del nombre, alineadas al final de la barra
        for j, (t, c, (ly0, ly1), (ny0, ny1)) in enumerate(self.LABELS):
            reg = fr[ly0:ly1, 1030:W]
            m = reg.max(axis=2) > 80
            cnt = int(m.sum())
            if cnt > 10:
                self.ref[j] = max(self.ref[j] or 0, cnt, 120)
                fr[ly0 - 4:ly1 + 4, 1026:W] = inpaint(np.ascontiguousarray(fr[ly0 - 4:ly1 + 4, 1026:W]),
                                                      np.pad(m, ((4, 4), (4, 0))), 3)
                nb = bbox(fr[ny0:ny1, 505:760].max(axis=2) > 110)
                if nb is None:
                    continue
                im, pad = self.imgs[j]
                l, tt, rr, bb = self.fl.getbbox(t)
                lR, tR, rR, bR = self.fl.getbbox('React')
                y = ny0 + nb[1] - pad - (tt - tR)
                pegar(fr, im, 1001 - im.width + pad, y, min(1.0, cnt / (self.ref[j] * 0.9)))
        return fr


def main():
    cual, src, dst = sys.argv[1:4]
    prev = [float(x) for x in sys.argv[5].split(',')] if len(sys.argv) > 5 else None
    fx = Short1() if cual == 's1' else Short2()
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                           stdout=subprocess.PIPE)
    enc = None
    if not prev:
        enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                                '-r', '30', '-i', '-', '-i', src, '-map', '0:v', '-map', '1:a',
                                '-vf', 'fps=60', '-c:v', 'libx264', '-preset', 'slow', '-crf', '16',
                                '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                                '-colorspace', 'bt709', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
                                '-movflags', '+faststart', '-shortest', dst], stdin=subprocess.PIPE)
    N = W * H * 3
    i = 0
    while True:
        b = dec.stdout.read(N)
        if len(b) < N:
            break
        fr = np.frombuffer(b, np.uint8).reshape(H, W, 3).copy()
        orig = fr.copy() if prev else None
        fr = fx.frame(fr, i)
        if prev and any(abs(i / 30 - t) < 1 / 60 for t in prev):
            Image.fromarray(np.hstack([orig, fr])).save(f'{dst}_{i / 30:.1f}.png')
        if enc:
            enc.stdin.write(fr.tobytes())
        i += 1
    if enc:
        enc.stdin.close()
        enc.wait()
    print('frames', i)


if __name__ == '__main__':
    main()
