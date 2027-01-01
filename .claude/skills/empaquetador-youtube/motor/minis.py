"""Diseña, renderiza y revisa las miniaturas."""
from __future__ import annotations

import base64
import io
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

from .texto import EMOJI, cifras, palabras
from .ver import Caras

HTML = Path(__file__).resolve().parent / "miniatura.html"
PLANTILLAS = ("foto", "marco", "cifra", "alerta", "terminal", "versus")
OCULTAR = "document.querySelectorAll('#zona').forEach(e=>e.style.visibility='{}')"


def navegador(pw):
    args = ["--force-color-profile=srgb", "--font-render-hinting=none", "--hide-scrollbars", "--no-sandbox"]
    try:
        return pw.chromium.launch(args=args)
    except Exception:
        for c in (os.environ.get("CHROMIUM_PATH", ""), "/opt/pw-browsers/chromium", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome",
                  *sorted(map(str, (p for b in (Path.home() / ".cache/ms-playwright", Path("/opt/pw-browsers")) if b.is_dir()
                                    for p in b.glob("chromium*/chrome-*/*") if p.name in ("chrome", "headless_shell", "chrome-headless-shell"))))):
            if c and Path(c).exists():
                return pw.chromium.launch(executable_path=c, args=args)
        raise


def motivo(m: dict, permitidas: set[str], base: Path, nf: int) -> str | None:
    t, p = str(m.get("texto", "")).strip(), m.get("plantilla")
    todo = " ".join(str(m.get(k) or "") for k in ("texto", "sub", "contra"))
    if p not in PLANTILLAS:
        return f"plantilla desconocida ({', '.join(PLANTILLAS)})"
    if p in ("foto", "marco") and not m.get("imagen") and not 1 <= int(m.get("fotograma") or 0) <= nf:
        return f"«{p}» necesita «fotograma» (1-{nf}) o «imagen»"
    if m.get("imagen") and not (base / m["imagen"]).is_file():
        return f"no existe la imagen {m['imagen']}"
    if p == "versus" and not m.get("contra"):
        return "«versus» necesita «contra»"
    if not t and p != "foto":
        return "falta el texto"
    if len(t.split()) > 4 or len(t) > 26:
        return "texto: máximo 4 palabras y 26 caracteres"
    if len(str(m.get("sub") or "")) > 30:
        return "sub: máximo 30 caracteres"
    if cifras(todo) - permitidas:
        return "cifra que no sale en el vídeo"
    if "$" in todo and "€" in todo:
        return "mezcla $ y €"
    if EMOJI.search(todo):
        return "emoji en la imagen (usa icono)"
    return None


def _lum(a: np.ndarray) -> np.ndarray:
    a = a / 255
    a = np.where(a <= .03928, a / 12.92, ((a + .055) / 1.055) ** 2.4)
    return a @ np.array([.2126, .7152, .0722])


def _hex(h: str) -> np.ndarray:
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], dtype=float)


def _uri(p: Path, max_lado: int = 1920) -> str:
    im = Image.open(p)
    im.thumbnail((max_lado, max_lado))
    b = io.BytesIO()
    im.convert("RGBA").save(b, "PNG") if im.mode in ("RGBA", "P", "LA") else im.convert("RGB").save(b, "JPEG", quality=94)
    return f"data:image/{'png' if b.getvalue()[:4] == bytes([137]) + b'PNG' else 'jpeg'};base64," + base64.b64encode(b.getvalue()).decode()


def _dentro(c, caja) -> float:
    """Fracción de la cara c que cae dentro de la caja (x0, y0, x1, y1)."""
    a = max(0, min(c[0] + c[2], caja[2]) - max(c[0], caja[0])) * max(0, min(c[1] + c[3], caja[3]) - max(c[1], caja[1]))
    return a / (c[2] * c[3] + 1e-9)


def revelar(im: Image.Image) -> Image.Image:
    """Exposición y color para que se vea a tamaño de móvil. No cambia el contenido; una foto ya clara queda casi igual."""
    a = np.asarray(im.convert("RGB"), dtype=np.float32) / 255
    g = a.mean(2)
    lo, hi = np.percentile(g, [1, 99.3])
    a = np.clip((a - lo * .8) / max(hi - lo * .8, .25), 0, 1)
    m = float(np.median(a.mean(2)))
    a = a ** float(np.clip(np.log(.36) / np.log(np.clip(m, .02, .98)), .55, 1.0))
    im = Image.fromarray((a * 255).astype(np.uint8))
    return ImageEnhance.Color(im).enhance(1.12)


def encuadrar(im: Image.Image, caras: list, razon: float, zonas: dict[str, tuple]) -> tuple[Image.Image, str]:
    """Recorta y acerca para que la cara principal quede grande y fuera de la zona del texto.

    zonas: lado → caja del texto en proporción del lienzo. Devuelve (recorte, lado)."""
    W, H = im.size
    bw, bh = (1.0, W / razon / H) if W / H < razon else (H * razon / W, 1.0)   # recorte máximo, en proporción
    mejor = (-1e9, (0.0, 0.0, bw, bh), next(iter(zonas)))
    for z in (1, 1.2, 1.45, 1.75, 2.1):
        a, b = bw / z, bh / z
        if a * W < 560:                                     # por debajo se vería pixelado
            break
        for x in np.linspace(0, 1 - a, 9):
            for y in np.linspace(0, 1 - b, 7):
                cs = [[(c[0] - x) / a, (c[1] - y) / b, c[2] / a, c[3] / b] for c in caras]
                vis = [(c, _dentro(c, (0, 0, 1, 1))) for c in cs]
                ent = [c for c, d in vis if d > .97]
                corta = sum(min(1, 40 * c[2] * c[3]) for c, d in vis if .05 < d <= .97)
                for lado, zona in zonas.items():
                    libres = [c for c in ent if _dentro(c, zona) < .03 and c[1] > .03]
                    tapa = sum(min(1, 60 * c[2] * c[3]) for c in cs if _dentro(c, zona) > .05 and _dentro(c, (0, 0, 1, 1)) > .05)
                    g = max((c[2] * c[3] for c in libres), default=0)
                    n = 14 * min(g, .10) ** .5 - 3 * tapa - 1.2 * corta - .5 * (z - 1)
                    if not caras:
                        n -= abs(x + a / 2 - .5) + abs(y + b / 2 - .5)
                    if n > mejor[0]:
                        mejor = (n, (x, y, a, b), lado)
    x, y, a, b = mejor[1]
    return im.crop((round(x * W), round(y * H), round((x + a) * W), round((y + b) * H))), mejor[2]


def render(specs: list[dict], formato: str, fotos: list[dict], dir_video: Path, base: Path, colores: dict | None) -> list[dict]:
    from playwright.sync_api import sync_playwright
    v = formato == "short"
    w, h = (1080, 1920) if v else (1280, 720)
    movil = (150 if v else 168) / w                          # ancho real con que se ve en el móvil
    caras, out = Caras(), []
    with sync_playwright() as pw:
        nav = navegador(pw)
        pag = nav.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        pag.goto(HTML.as_uri())
        # sin esto, la primera miniatura se mide con la fuente de reserva
        pag.evaluate("Promise.all(['900 20px Inter','800 20px Inter','800 20px JB'].map(f=>document.fonts.load(f)))")
        for s in specs:
            con_foto, d = s["plantilla"] in ("foto", "marco"), dict(s)
            if con_foto:
                ruta = base / s["imagen"] if s.get("imagen") else dir_video / fotos[int(s["fotograma"]) - 1]["archivo"]
                orig = Image.open(ruta).convert("RGB")
                marco = s["plantilla"] == "marco"
                # en «marco» la foto ocupa su mitad y el texto va fuera; en «foto» el texto va encima
                raz = (w / (h * .5) if v else w * .54 / h) if marco else w / h
                if marco or not s.get("texto"):
                    Z = {("abajo" if v else "izquierda"): (0, 0, 0, 0)}
                elif v:
                    Z = {"abajo": (0, .46, .9, 1), "arriba": (0, 0, .9, .42)}
                else:
                    Z = {"izquierda": (0, .06, .56, .94), "derecha": (.46, .06, 1, .88)}
                if s.get("lado"):
                    Z = {s["lado"]: Z.get(s["lado"], (0, 0, 0, 0))}
                if s.get("encuadre"):                       # manual: [centro_x, centro_y, zoom], en 0..1 y ≥1
                    x, y, z = s["encuadre"]
                    a = min(orig.width, orig.height * raz) / z
                    x0, y0 = min(max(0, x * orig.width - a / 2), orig.width - a), min(max(0, y * orig.height - a / raz / 2), orig.height - a / raz)
                    rec, lado = orig.crop((round(x0), round(y0), round(x0 + a), round(y0 + a / raz))), next(iter(Z))
                else:
                    rec, lado = encuadrar(orig, caras(orig), raz, Z)
                buf = io.BytesIO()
                if s.get("revelar", True):
                    rec = revelar(rec)
                rec.save(buf, "JPEG", quality=95)
                d.update(fondo="data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode(), foco=[.5, .5], lado=lado, imagen=None)
            elif s.get("imagen"):
                d["imagen"] = _uri(base / s["imagen"])
            # con colores de marca se respetan; sin ellos, se prueban las tres paletas
            tonos = [s["tono"]] if s.get("tono") else ["canal"] if colores and con_foto else \
                (["canal"] if colores else []) + ["noche", "claro", "impacto"]
            for tono in (tonos[:2] if s["plantilla"] == "foto" else tonos):
                qa = pag.evaluate("([d,w,h]) => window.pintar(d,w,h)", [{**d, "tono": tono, "colores": colores}, w, h])
                pag.evaluate("Promise.all([...document.querySelectorAll('#ico img')].map(i=>i.decode()).concat("
                             "document.querySelector('#bg')?[new Promise(r=>{const i=new Image();i.onload=i.onerror=r;"
                             "i.src=document.querySelector('#bg').style.backgroundImage.slice(5,-2)})]:[]))")
                im = Image.open(io.BytesIO(pag.screenshot(type="png"))).convert("RGB")
                fallos, px = list(qa["problemas"]), qa["px"] * movil
                contraste = None
                if s.get("texto"):
                    pag.evaluate(OCULTAR.format("hidden"))
                    fondo = np.asarray(Image.open(io.BytesIO(pag.screenshot(type="png"))).convert("RGB"), dtype=float)
                    x, y, a, b = (int(max(0, z)) for z in qa["rects"][0])
                    L = np.percentile(_lum(fondo[y:y + b, x:x + a].reshape(-1, 3)), [10, 90])
                    t = float(_lum(_hex(qa["tinta"])))      # el peor caso detrás del texto, no la media
                    contraste = round(float(min((max(t, l) + .05) / (min(t, l) + .05) for l in L)), 1)
                    if contraste < 4.5:
                        fallos.append(f"contraste {contraste} < 4.5")
                    if px < 11:
                        fallos.append(f"texto ilegible en el móvil ({px:.0f} px)")
                if con_foto:
                    # las caras se buscan SIN texto ni velo: si no, una cara tapada pasaría desapercibida
                    pag.evaluate(OCULTAR.format("hidden") + ";document.querySelector('#velo').style.display='none'")
                    limpio = Image.open(io.BytesIO(pag.screenshot(type="png"))).convert("RGB")
                    for c in caras(limpio)[:6]:
                        X, Y, A, B = c[0] * w, c[1] * h, c[2] * w, c[3] * h
                        tapa = sum(max(0, min(X + A, r[0] + r[2]) - max(X, r[0])) * max(0, min(Y + B, r[1] + r[3]) - max(Y, r[1]))
                                   for r in qa["rects"])
                        if A * B > .0035 * w * h and tapa > .12 * A * B:
                            fallos.append("el texto tapa una cara")
                            break
                legible = min(100, px / 24 * 100) if s.get("texto") else 75
                out.append({**s, "tono": tono, "lado": d.get("lado"), "lienzo": im, "fallos": fallos, "px_movil": round(px, 1),
                            "contraste": contraste, "reglas": round(.65 * legible + .35 * min(100, (contraste or 9) / 9 * 100))})
        nav.close()
    return out


def repite(texto: str, titulo: str, vacias: set[str]) -> int:
    """Castigo si la miniatura dice lo mismo que el título (una cifra repetida molesta menos)."""
    r = (set(palabras(texto)) - vacias) & set(palabras(titulo))
    return 0 if not r else 12 if all(x[0].isdigit() for x in r) else 25
