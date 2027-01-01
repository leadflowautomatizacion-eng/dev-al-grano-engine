"""Ve y escucha el vídeo en local: transcripción (Whisper) y mejores fotogramas."""
from __future__ import annotations

import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .texto import log

AQUI = Path(__file__).resolve().parent


def fuente(t: int, n: str = "Inter-Bold.otf"):
    return ImageFont.truetype(str(AQUI / "fuentes" / n), t)


def sonda(v: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(v)],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"No puedo abrir {v}: {r.stderr.strip()[:200]}")
    d = json.loads(r.stdout)
    vs = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    if not vs:
        raise SystemExit(f"{v} no tiene pista de vídeo")
    w, h = int(vs["width"]), int(vs["height"])
    giro = next((int(x.get("rotation", 0)) for x in vs.get("side_data_list", []) if "rotation" in x), 0)
    if abs(giro) % 180 == 90:
        w, h = h, w
    dur = float(d["format"].get("duration") or vs.get("duration") or 0)
    return {"ancho": w, "alto": h, "duracion": round(dur, 2), "audio": any(s["codec_type"] == "audio" for s in d["streams"]),
            "formato": "short" if h > w and dur <= 180 else "largo"}


def leer_subs(p: Path) -> list[dict]:
    t = p.read_text(encoding="utf-8-sig", errors="ignore")
    seg = []
    for a, b, c in re.findall(r"([\d:,.]+)\s*-->\s*([\d:,.]+)[^\n]*\n(.*?)(?:\n\s*\n|\Z)", t, re.S):
        def s(x):
            r = 0.0
            for q in x.replace(",", ".").split(":"):
                r = r * 60 + float(q)
            return r
        c = " ".join(re.sub(r"<[^>]+>", "", c).split())
        if c:
            seg.append({"ini": s(a), "fin": s(b), "texto": c})
    return seg or [{"ini": 0, "fin": 0, "texto": x.strip()} for x in re.split(r"(?<=[.!?])\s+|\n+", t) if x.strip()]


def transcribir(v: Path, dur: float, idioma: str | None) -> tuple[list[dict], str]:
    from faster_whisper import WhisperModel
    mod = "small" if dur <= 900 else "base"                # en vídeos largos, el pequeño para no eternizarse
    log(f"[ver] escuchando {dur / 60:.1f} min (Whisper {mod}, en local)")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(v), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    onda = np.frombuffer(raw, dtype=np.float32)            # con FFmpeg, sin depender de la versión de PyAV
    segs, inf = WhisperModel(mod, device="cpu", compute_type="int8").transcribe(onda, language=idioma, beam_size=1, vad_filter=True)
    return [{"ini": round(s.start, 2), "fin": round(s.end, 2), "texto": s.text.strip()} for s in segs if s.text.strip()], inf.language


class Caras:
    def __init__(self):
        import cv2
        self.cv2 = cv2
        self.d = cv2.FaceDetectorYN.create(str(AQUI / "caras_yunet.onnx"), "", (320, 320), .75)

    def __call__(self, im: Image.Image) -> list[list[float]]:
        """Cajas [x, y, ancho, alto] en proporción 0..1, de mayor a menor."""
        e = 640 / max(im.size)
        a = np.asarray(im.convert("RGB").resize((max(1, int(im.width * e)), max(1, int(im.height * e)))))[:, :, ::-1]
        self.d.setInputSize((a.shape[1], a.shape[0]))
        _, r = self.d.detect(np.ascontiguousarray(a))
        h, w = a.shape[:2]
        return sorted(([float(x[0] / w), float(x[1] / h), float(x[2] / w), float(x[3] / h)] for x in (r if r is not None else [])),
                      key=lambda c: -c[2] * c[3])


def fotograma(v: Path, t: float, destino: Path, ancho: int | None = None) -> Image.Image | None:
    f = ["-vf", f"scale={ancho}:-2"] if ancho else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(v), "-frames:v", "1", *f, "-q:v", "2", str(destino)],
                   capture_output=True)
    return Image.open(destino).convert("RGB") if destino.is_file() and destino.stat().st_size else None


def elegir_fotogramas(v: Path, info: dict, sal: Path, n: int = 20) -> list[dict]:
    """Muestrea el vídeo entero; descarta negros, borrosos y repetidos; prima nitidez, contraste y caras."""
    import cv2
    tmp, dst = sal / ".tmp", sal / "fotogramas"
    tmp.mkdir(parents=True, exist_ok=True)
    dst.mkdir(exist_ok=True)
    for x in dst.glob("*.jpg"):
        x.unlink()
    N = int(min(140, max(24, info["duracion"] / 2)))
    ts = [info["duracion"] * (i + .5) / N for i in range(N)]
    with ThreadPoolExecutor(4) as ex:
        ims = list(ex.map(lambda k: fotograma(v, k[1], tmp / f"{k[0]}.jpg", 480), enumerate(ts)))
    caras, c = Caras(), []
    for t, im in zip(ts, ims):
        if im is None:
            continue
        g = np.asarray(im.convert("L"), dtype=np.float32)
        if g.std() < 18 or g.mean() < 14:                   # negro, blanco o fundido
            continue
        hsv = np.asarray(im.convert("HSV"), dtype=np.float32)
        f = caras(im)
        c.append({"t": round(t, 2), "nitidez": float(np.log1p(cv2.Laplacian(g, cv2.CV_32F).var())), "contraste": float(g.std()),
                  "color": float(hsv[:, :, 1].mean()), "caras": f, "hue": np.asarray(im.convert("L").resize((16, 16)), dtype=np.float32)})
    for x in tmp.glob("*"):
        x.unlink()
    tmp.rmdir()
    if not c:
        return []
    for k in ("nitidez", "contraste", "color"):
        a = np.array([x[k] for x in c])
        for x, z in zip(c, (a - a.mean()) / (a.std() + 1e-6)):
            x["z_" + k] = float(z)
    for x in c:
        cara = x["caras"][0][2] * x["caras"][0][3] if x["caras"] else 0
        x["nota"] = x["z_nitidez"] + .8 * x["z_contraste"] + .4 * x["z_color"] + min(2.0, 20 * cara)
    c.sort(key=lambda x: -x["nota"])
    eleg: list[dict] = []
    for umbral in (28, 16, 8):                              # primero variedad; luego se afloja si faltan
        for x in c:
            if len(eleg) < n and x not in eleg and all(np.abs(x["hue"] - e["hue"]).mean() > umbral for e in eleg):
                eleg.append(x)
    out = []
    for i, x in enumerate(eleg, 1):
        im = fotograma(v, x["t"], dst / f"{i:02d}.jpg")
        if im:
            out.append({"n": i, "t": x["t"], "archivo": f"fotogramas/{i:02d}.jpg", "caras": [[round(z, 3) for z in q] for q in x["caras"][:4]],
                        "nota": round(x["nota"], 2)})
    return out


def hoja(ims: list[tuple[Image.Image, str]], destino: Path, cols: int, ancho: int, lineas: int = 1) -> None:
    if not ims:
        return
    alto = max(int(ancho * i.height / i.width) for i, _ in ims)
    ims = [(i, re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]", "", t)) for i, t in ims]   # la fuente no los trae
    f, pie = fuente(16), 12 + 22 * lineas
    W = Image.new("RGB", (cols * (ancho + 14) + 14, -(-len(ims) // cols) * (alto + pie + 10) + 14), "#FFFFFF")
    d = ImageDraw.Draw(W)
    for i, (im, t) in enumerate(ims):
        x, y = 14 + i % cols * (ancho + 14), 14 + i // cols * (alto + pie + 10)
        W.paste(im.convert("RGB").resize((ancho, int(ancho * im.height / im.width)), Image.LANCZOS), (x, y))
        ls, l = [], ""
        for p in t.split():
            if d.textlength(f"{l} {p}".strip(), f) > ancho:
                ls.append(l); l = p
            else:
                l = f"{l} {p}".strip()
        for k, s in enumerate((ls + [l])[:lineas]):
            d.text((x, y + alto + 6 + k * 22), s, fill="#0F172A", font=f)
    W.save(destino, quality=88)
