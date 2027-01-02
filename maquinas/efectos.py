"""Efectos que el montaje dibuja encima del vídeo (skia). Cada uno: f(canvas, t_local, duración, linea).
Se piden en el guion con  "efecto": {"tipo": "tacometro", ...}  o se atan a un visual en CANAL["efectos"]."""
import math

import nucleo

P = nucleo._pintura


def _e(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _interp(pts, t):
    """pts = [[t, valor], ...] → valor en t (lineal, suavizado)"""
    if not pts:
        return 0.0
    if t <= pts[0][0]:
        return pts[0][1]
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if t <= b:
            u = (t - a) / max(1e-6, b - a)
            u = u * u * (3 - 2 * u)
            return va + (vb - va) * u
    return pts[-1][1]


def _texto(c, txt, x, y, tam, col="#ffffff", a=255, centro=True, negra=False):
    import skia
    tf, tfn = nucleo._fuentes()
    f = skia.Font(tfn if negra else tf, tam)
    w = f.measureText(txt)
    c.drawString(txt, x - (w / 2 if centro else 0), y, f, P(col, a))


def tacometro(c, t, dur, l):
    """cuentarrevoluciones arriba a la derecha (dentro del margen seguro).
    efecto: {"tipo": "tacometro", "rpm": [[0, 800], [2.5, 800], [3, 1100]], "max": 7000, "roja": 6000, "texto": "D + freno"}"""
    import skia
    ef = l.get("efecto", {})
    mx, roja = ef.get("max", 7000), ef.get("roja", 6000)
    rpm = _interp(ef.get("rpm", [[0, 800]]), t)
    rpm += math.sin(t * 37) * 12 + math.sin(t * 13) * 8        # el ralentí nunca está quieto del todo
    ap = _e(t / .45) * (1 - _e((t - dur + .4) / .4))
    if ap <= 0:
        return
    R, cx, cy = 150, 1920 - 96 - 170, 96 + 175
    c.save()
    c.translate(cx, cy)
    c.scale(.85 + .15 * ap, .85 + .15 * ap)
    c.drawCircle(0, 0, R + 18, P("#07090d", 215 * ap))
    c.drawCircle(0, 0, R + 18, P("#ffffff", 40 * ap, stroke=2))
    a0, a1 = 135, 405                                        # grados: de abajo-izquierda a abajo-derecha
    arco = skia.Rect(-R, -R, R, R)
    c.drawArc(arco, a0, a1 - a0, False, P("#ffffff", 30 * ap, stroke=14))
    fr = a0 + (a1 - a0) * roja / mx
    c.drawArc(arco, fr, a1 - fr, False, P("#ff3b30", 200 * ap, stroke=14))
    ang = a0 + (a1 - a0) * min(rpm, mx) / mx
    col = "#ff3b30" if rpm >= roja else nucleo_color(l)
    c.drawArc(arco, a0, ang - a0, False, P(col, 235 * ap, stroke=14, blur=0))
    for k in range(0, int(mx / 1000) + 1):
        a = math.radians(a0 + (a1 - a0) * k * 1000 / mx)
        c.drawLine((R - 26) * math.cos(a), (R - 26) * math.sin(a), (R - 12) * math.cos(a), (R - 12) * math.sin(a), P("#ffffff", 200 * ap, stroke=3))
        _texto(c, str(k), (R - 48) * math.cos(a), (R - 48) * math.sin(a) + 9, 24, a=220 * ap)
    a = math.radians(ang)
    c.drawLine(0, 0, (R - 20) * math.cos(a), (R - 20) * math.sin(a), P("#ffffff", 255 * ap, stroke=6))
    c.drawCircle(0, 0, 12, P("#ffffff", 255 * ap))
    _texto(c, f"{int(round(rpm, -1)):,}".replace(",", "."), 0, 62, 40, a=255 * ap, negra=True)
    _texto(c, "rpm", 0, 92, 22, "#aeb7c4", 220 * ap)
    if ef.get("texto"):
        _texto(c, ef["texto"], 0, R + 62, 28, col, 255 * ap, negra=True)
    c.restore()


def contador(c, t, dur, l):
    """cifra grande que cuenta hasta su valor (ahorros, litros, km…).
    efecto: {"tipo": "contador", "valor": 0.3, "decimales": 1, "unidad": "l/100 km", "pos": "arriba"}"""
    ef = l.get("efecto", {})
    v = ef.get("valor", 0) * _e((t - .2) / 1.2)
    d = ef.get("decimales", 0)
    txt = f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    ap = _e(t / .3) * (1 - _e((t - dur + .3) / .3))
    y = 96 + 150 if ef.get("pos", "arriba") == "arriba" else 540
    _texto(c, txt + (" " + ef["unidad"] if ef.get("unidad") else ""), 960, y, 120, nucleo_color(l), 255 * ap, negra=True)
    if ef.get("texto"):
        _texto(c, ef["texto"], 960, y + 60, 36, "#ffffff", 235 * ap)


def termometro(c, t, dur, l):
    """termómetro lateral que sube o baja (casa: frío/calor; coches: temperatura del freno o del motor).
    efecto: {"tipo": "termometro", "grados": [[0, 19], [3, 26]], "min": 0, "max": 40, "unidad": "°C"}"""
    import skia
    ef = l.get("efecto", {})
    g = _interp(ef.get("grados", [[0, 20]]), t)
    lo, hi = ef.get("min", 0), ef.get("max", 40)
    ap = _e(t / .4) * (1 - _e((t - dur + .4) / .4))
    x, y0, y1 = 96 + 70, 96 + 90, 96 + 560
    u = max(0, min(1, (g - lo) / (hi - lo)))
    col = "#38bdf8" if u < .45 else ("#f59e0b" if u < .7 else "#ef4444")
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x - 26, y0 - 20, x + 26, y1 + 20), 26, 26), P("#07090d", 200 * ap))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x - 12, y0, x + 12, y1), 12, 12), P("#ffffff", 40 * ap))
    yy = y1 - (y1 - y0) * u
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x - 12, yy, x + 12, y1), 12, 12), P(col, 240 * ap))
    c.drawCircle(x, y1 + 30, 34, P(col, 240 * ap))
    _texto(c, f"{g:.0f}{ef.get('unidad', '°C')}", x + 60, yy + 14, 44, col, 255 * ap, centro=False, negra=True)


def nucleo_color(l):
    return l.get("_color", "#38bdf8")


TODOS = {"tacometro": tacometro, "contador": contador, "termometro": termometro}
