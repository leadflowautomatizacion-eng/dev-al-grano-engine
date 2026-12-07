#!/usr/bin/env python3
"""
QA automático para CUALQUIER vídeo (también los hechos fuera de este repo).
Requisitos: ffmpeg, ffprobe, pillow. Opcional: tesseract-ocr (+ tesseract-ocr-spa) para leer el texto en pantalla.

Uso:
  python3 scripts/qa_video.py <video.mp4> [--subs a.srt b.json c.tsx ...] [--formato short|largo]
Salida:
  qa_frames/*.png                   fotogramas cada 2 s + frame_000_first.png con guías: rectángulo rojo
                                    del 5 % y, en Shorts, línea amarilla al 78 % (empieza la UI de YouTube)
  qa_frames/<video>/hoja.png        hoja de fotogramas con zonas seguras dibujadas
  qa_frames/<video>/informe.json    fallos y avisos
  Última línea: "QA: OK" (exit 0) o "QA: FAIL" (exit 1)

Comprueba:
  1. Formato    : resolución (1080x1920 Short / 1920x1080 largo), 30 o 60 fps constantes, audio 44,1/48 kHz,
                  duración (Short 30–50 s).
  2. Salud      : pantallas negras (>0,3 s), fotogramas congelados (>1,5 s), silencios (>2 s),
                  picos de audio saturados.
  3. Texto      : monedas mezcladas ($ y €), caracteres rotos (Ã, â€, �, □), URLs de curl sin "/",
                  guion vs pantalla. Acepta .srt/.vtt/.json/.txt y código .tsx/.ts/.jsx (lee sus textos).
  4. Pantalla   : (con OCR) textos cortados en los bordes, cajas de texto solapadas, texto
                  fuera de la zona segura de Shorts y monedas en pantalla vs narración.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

QA_DIR = Path("qa_frames")
FALLOS: list[str] = []
AVISOS: list[str] = []

USD = re.compile(r"(\$|\bUSD\b|d[óo]lar(es)?\b)", re.I)
EUR = re.compile(r"(€|\bEUR\b|\beuros?\b)", re.I)
ROTOS = re.compile(r"(Ã[\x80-\xBF¡-ÿ]|â€|Â[ -¿]|�|□|\?\?\?)")
CURL_SIN_BARRA = re.compile(r"curl\s+[^\s]+\.(?:ai|com|io|sh)[a-zA-Z0-9_-]+\.sh")


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def fallo(msg: str) -> None:
    FALLOS.append(msg)
    print(f"  ✘ {msg}")


def aviso(msg: str) -> None:
    AVISOS.append(msg)
    print(f"  ⚠ {msg}")


def ok(msg: str) -> None:
    print(f"  ✔ {msg}")

# ----------------------------------------------------------------------------- 1. formato

def check_formato(video: Path, formato: str | None) -> dict:
    print("[1] Formato")
    info = json.loads(run_cmd(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json",
                               str(video)]).stdout or "{}")
    v = next((s for s in info.get("streams", []) if s["codec_type"] == "video"), None)
    a = next((s for s in info.get("streams", []) if s["codec_type"] == "audio"), None)
    if not v:
        fallo("no hay pista de vídeo")
        return {}
    w, h = v["width"], v["height"]
    formato = formato or ("short" if h > w else "largo")
    esperado = (1080, 1920) if formato == "short" else (1920, 1080)
    (ok if (w, h) == esperado else fallo)(f"resolución {w}x{h}" + ("" if (w, h) == esperado else f" (debe ser {esperado[0]}x{esperado[1]})"))
    n, d = map(int, v["r_frame_rate"].split("/"))
    fps = n / d if d else 0
    fps_ok = any(abs(fps - f) < 0.01 for f in (30, 60))
    (ok if fps_ok else fallo)(f"{fps:g} fps" + ("" if fps_ok else " (debe ser 30 o 60 fps constantes)"))
    if v.get("avg_frame_rate") and v["avg_frame_rate"] != v["r_frame_rate"]:
        an, ad = map(int, v["avg_frame_rate"].split("/"))
        if ad and abs(an / ad - fps) > 0.5:
            fallo(f"fps variables (media {an / ad:.2f} frente a {fps:g})")
    if v.get("pix_fmt") != "yuv420p":
        aviso(f"pix_fmt {v.get('pix_fmt')} (YouTube recomienda yuv420p)")
    if not a:
        fallo("no hay pista de audio")
    else:
        sr = int(a.get("sample_rate", 0))
        if sr not in (44100, 48000):
            aviso(f"audio a {sr} Hz (usa 48000 Hz: algunos móviles/editores dan problemas con {sr})")
        else:
            ok(f"audio {a.get('codec_name')} {sr} Hz")
    dur = float(info.get("format", {}).get("duration", 0))
    if formato == "short":
        (ok if 30 <= dur <= 50 else fallo)(f"duración {dur:.1f} s" + ("" if 30 <= dur <= 50 else " (Short: 30–50 s)"))
    elif not 360 <= dur <= 660:
        aviso(f"largo de {dur / 60:.1f} min (objetivo ~8 min)")
    return {"w": w, "h": h, "fps": fps, "dur": dur, "formato": formato}

# ----------------------------------------------------------------------------- 2. salud

def check_ffmpeg_health(video: Path) -> None:
    print("[2] Salud de imagen y audio")
    res = run_cmd(["ffmpeg", "-hide_banner", "-i", str(video),
                   "-vf", "blackdetect=d=0.3:pix_th=0.10,freezedetect=n=-60dB:d=1.5",
                   "-af", "silencedetect=noise=-40dB:d=2.0,astats=metadata=0:reset=0",
                   "-f", "null", "-"])
    err = res.stderr
    negros = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)
    congel = re.findall(r"freeze_start: ([\d.]+)", err)
    silen = re.findall(r"silence_start: ([\d.]+)", err)
    (fallo if negros else ok)("pantallas negras" + (f" en {', '.join(f'{float(a):.1f}s' for a, _ in negros)}" if negros else ": ninguna"))
    (fallo if congel else ok)("fotogramas congelados" + (f" desde {', '.join(f'{float(t):.1f}s' for t in congel)}" if congel else ": ninguno"))
    if silen:
        aviso(f"silencios >2 s en {', '.join(f'{float(t):.1f}s' for t in silen)}")
    else:
        ok("sin silencios largos")
    picos = [float(x) for x in re.findall(r"Peak level dB: (-?\d+(?:\.\d+)?)", err)]
    if "Peak level dB: -inf" in err and not picos:
        fallo("audio completamente mudo (pista sin sonido: falta la voz)")
    if picos and max(picos) > -0.1:
        aviso(f"audio al límite de saturación (pico {max(picos):.1f} dBFS)")

# ----------------------------------------------------------------------------- 3. texto

def leer_texto(ruta: Path) -> str:
    raw = ruta.read_text(encoding="utf-8", errors="replace")
    if ruta.suffix == ".json":
        try:
            d = json.loads(raw)
            partes = [d.get("titulo", "")] + [e.get("texto", "") for e in d.get("escenas", [])]
            return "\n".join(partes)
        except json.JSONDecodeError:
            pass
    if ruta.suffix in (".tsx", ".ts", ".jsx", ".js"):
        return texto_de_codigo(raw)
    if ruta.suffix in (".srt", ".vtt"):
        raw = re.sub(r"^\d+\s*$|^[\d:,.]+ --> [\d:,.]+.*$|^WEBVTT.*$", "", raw, flags=re.M)
    return raw


def texto_de_codigo(raw: str) -> str:
    """Textos visibles de un componente: literales de cadena y texto JSX (sin código ni ${...})."""
    raw = re.sub(r"//[^\n]*|/\*.*?\*/", " ", raw, flags=re.S)
    partes = []
    for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'|`((?:[^`\\]|\\.)*)`', raw):
        t = next(g for g in m.groups() if g is not None)
        t = re.sub(r"\$\{[^}]*\}", " ", t)
        if re.search(r"[A-Za-zÀ-ÿ0-9€$]", t) and not re.fullmatch(r"[\w./@#:-]*", t.strip() or "x"):
            partes.append(t)
        elif re.search(r"[€$]", t):
            partes.append(t)
    for m in re.finditer(r">([^<>{}]+)<", raw):
        if re.search(r"[A-Za-zÀ-ÿ]", m.group(1)):
            partes.append(m.group(1).strip())
    return "\n".join(partes)


def check_text_and_currency(texto: str, origen: str) -> None:
    """Monedas mezcladas y caracteres rotos."""
    if not texto.strip():
        return
    usd = sorted({m.group(0) for m in USD.finditer(texto)})
    eur = sorted({m.group(0) for m in EUR.finditer(texto)})
    if usd and eur:
        fallo(f"CONTRADICCIÓN DE MONEDA en {origen}: aparecen $ y € a la vez ({', '.join(usd)} / {', '.join(eur)})")
    else:
        ok(f"moneda coherente en {origen}")
    rotos = sorted(set(ROTOS.findall(texto)))
    (fallo if rotos else ok)(f"caracteres rotos en {origen}" + (f": {rotos[:5]}" if rotos else ": ninguno"))
    for m in CURL_SIN_BARRA.finditer(texto):
        fallo(f"POSIBLE TYPO EN URL/COMANDO en {origen}: «{m.group(0)}» (¿falta una «/»?)")

# ----------------------------------------------------------------------------- 4. pantalla

def extraer_fotogramas(video: Path, dur: float, n: int, carpeta: Path) -> list[Path]:
    carpeta.mkdir(parents=True, exist_ok=True)
    rutas = []
    for i in range(n):
        t = dur * (i + 0.5) / n
        p = carpeta / f"f{i:02d}.png"
        run_cmd(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(p)])
        if p.exists():
            rutas.append(p)
    return rutas


def zonas_seguras(w: int, h: int, formato: str) -> tuple[int, int, int, int]:
    """Zona segura (x0, y0, x1, y1): fuera de ella la interfaz de YouTube tapa el contenido."""
    if formato == "short":
        return int(w * 0.05), int(h * 0.10), int(w * 0.88), int(h * 0.78)
    return int(w * 0.05), int(h * 0.05), int(w * 0.95), int(h * 0.95)


def ocr_cajas(png: Path) -> list[dict]:
    """Cajas de texto por línea con tesseract (si está instalado)."""
    res = run_cmd(["tesseract", str(png), "stdout", "-l", "spa+eng", "--psm", "11", "tsv"])
    if res.returncode != 0:
        res = run_cmd(["tesseract", str(png), "stdout", "--psm", "11", "tsv"])
    lineas: dict[tuple, dict] = {}
    palabras: list[dict] = []
    for fila in res.stdout.splitlines()[1:]:
        c = fila.split("\t")
        palabra = c[11].strip() if len(c) >= 12 else ""
        letras = sum(ch.isalnum() for ch in palabra)
        if not palabra or float(c[10]) < 70 or letras < 2 or letras / len(palabra) < 0.7:
            continue                                   # ruido de OCR (gráficos, LEDs, iconos)
        x, y, ww, hh = map(int, c[6:10])
        if sum(ch.isalpha() for ch in palabra) >= 2:
            palabras.append({"x0": x, "y0": y, "x1": x + ww, "y1": y + hh, "texto": palabra})
        k = (c[2], c[3], c[4])
        b = lineas.setdefault(k, {"x0": x, "y0": y, "x1": x + ww, "y1": y + hh, "texto": []})
        b["x0"], b["y0"] = min(b["x0"], x), min(b["y0"], y)
        b["x1"], b["y1"] = max(b["x1"], x + ww), max(b["y1"], y + hh)
        b["texto"].append(c[11])
    ocr_cajas.palabras = palabras        # cajas por palabra (para detectar solapes reales)
    return [dict(b, texto=" ".join(b["texto"])) for b in lineas.values()
            if sum(ch.isalpha() for ch in " ".join(b["texto"])) >= 4]


def check_pantalla(fotos: list[Path], meta: dict, texto_narracion: str) -> str:
    print("[4] Pantalla")
    w, h, formato = meta["w"], meta["h"], meta["formato"]
    sx0, sy0, sx1, sy1 = zonas_seguras(w, h, formato)
    texto_pantalla = []
    if not shutil.which("tesseract"):
        aviso("tesseract no instalado: sin revisión de textos en pantalla "
              "(apt install tesseract-ocr tesseract-ocr-spa)")
        return ""
    cortes, solapes, fuera = [], [], []
    for p in fotos:
        cajas = ocr_cajas(p)
        texto_pantalla += [c["texto"] for c in cajas]
        for c in cajas:
            if c["x0"] <= 3 or c["x1"] >= w - 3:
                cortes.append(f"{p.stem}: «{c['texto'][:30]}»")
            # abajo: descripción y título del Short; derecha (mitad inferior): botones de like/comentar
            if formato == "short" and (c["y1"] > sy1 + 4 or (c["x1"] > sx1 + 4 and c["y0"] > h * 0.45)):
                fuera.append(f"{p.stem}: «{c['texto'][:30]}»")
        pals = getattr(ocr_cajas, "palabras", [])
        for i, a in enumerate(pals):
            for b in pals[i + 1:]:
                ha, hb = a["y1"] - a["y0"], b["y1"] - b["y0"]
                if max(ha, hb) > 2.5 * max(1, min(ha, hb)):
                    continue                     # tamaños muy distintos: caja OCR inflada, no un solape real
                ix = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
                iy = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
                if ix > 4 and iy > 4 and ix * iy > 0.4 * min((a["x1"] - a["x0"]) * (a["y1"] - a["y0"]),
                                                             (b["x1"] - b["x0"]) * (b["y1"] - b["y0"])):
                    solapes.append(f"{p.stem}: «{a['texto'][:20]}» / «{b['texto'][:20]}»")
    (fallo if cortes else ok)("texto cortado en los bordes" + (f": {cortes[:4]}" if cortes else ": ninguno"))
    (fallo if solapes else ok)("cajas de texto solapadas" + (f": {solapes[:4]}" if solapes else ": ninguna"))
    if fuera:
        aviso(f"texto fuera de la zona segura de Shorts (lo tapa la interfaz): {fuera[:4]}")
    pantalla = "\n".join(texto_pantalla)
    # moneda en pantalla vs narración
    if texto_narracion:
        pu, pe = bool(USD.search(pantalla)), bool(EUR.search(pantalla))
        nu, ne = bool(USD.search(texto_narracion)), bool(EUR.search(texto_narracion))
        if (pu and ne and not nu) or (pe and nu and not ne):
            fallo("la moneda en pantalla no coincide con la narración/subtítulos ($ vs €)")
    return pantalla


def check_video_incrustado(fotos: list[Path], meta: dict) -> None:
    """Vídeo horizontal metido dentro del vertical (= cabeceras y cajas apiladas)."""
    import numpy as np
    w, h = meta["w"], meta["h"]
    if h <= w:
        return
    alto_169 = w * 9 / 16
    hits = []
    for p in fotos:
        g = np.asarray(Image.open(p).convert("L"), float)
        frac = (np.abs(np.diff(g, axis=0)) > 12).mean(axis=1)
        filas = [int(f) for f in np.where(frac > 0.85)[0] if 0.05 * h < f < 0.95 * h]
        if any(abs((b - a) - alto_169) < 0.04 * alto_169 for i, a in enumerate(filas) for b in filas[i + 1:]):
            hits.append(p.stem)
    if len(hits) >= max(2, len(fotos) // 3):
        fallo(f"vídeo horizontal 16:9 incrustado en el vertical en {len(hits)}/{len(fotos)} fotogramas "
              "(cabeceras duplicadas y cajas apiladas: haz el Short nativo 9:16)")
    else:
        ok("composición vertical nativa (sin vídeo 16:9 incrustado)")


def hoja(fotos: list[Path], meta: dict, destino: Path) -> None:
    """Hoja de fotogramas con la zona segura dibujada (verde) para revisión visual."""
    if not fotos:
        return
    w, h, formato = meta["w"], meta["h"], meta["formato"]
    esc = 270 / w
    tw, th = 270, int(h * esc)
    cols = 6
    filas = (len(fotos) + cols - 1) // cols
    lienzo = Image.new("RGB", (cols * tw, filas * th), "black")
    x0, y0, x1, y1 = (int(v * esc) for v in zonas_seguras(w, h, formato))
    for i, p in enumerate(fotos):
        im = Image.open(p).convert("RGB").resize((tw, th))
        d = ImageDraw.Draw(im)
        d.rectangle([x0, y0, x1, y1], outline=(16, 185, 129), width=2)
        d.text((4, 4), p.stem, fill=(255, 255, 0))
        lienzo.paste(im, ((i % cols) * tw, (i // cols) * th))
    lienzo.save(destino)

def fotogramas_con_guias(video: Path, cada: float = 2.0) -> int:
    """qa_frames/*.png: un fotograma cada `cada` s + el frame 0 exacto, con la guía roja del 5 % y,
    en vertical, la línea amarilla al 78 % (donde empieza la interfaz de YouTube Shorts)."""
    QA_DIR.mkdir(exist_ok=True)
    for viejo in QA_DIR.glob("*.png"):
        viejo.unlink()
    run_cmd(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", f"fps=1/{cada}",
             str(QA_DIR / "frame_%03d.png")])
    run_cmd(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-frames:v", "1",
             str(QA_DIR / "frame_000_first.png")])
    fotos = sorted(QA_DIR.glob("*.png"))
    for p in fotos:
        with Image.open(p) as im:
            im = im.convert("RGB")
            d = ImageDraw.Draw(im)
            w, h = im.size
            mx, my = int(w * 0.05), int(h * 0.05)
            d.rectangle([mx, my, w - mx, h - my], outline="red", width=3)
            if h > w:
                d.line([0, int(h * 0.78), w, int(h * 0.78)], fill="yellow", width=2)
            im.save(p)
    return len(fotos)

# ----------------------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--subs", nargs="*", default=[], help="subtítulos .srt/.vtt, guion .json, texto .txt o código .tsx")
    ap.add_argument("--formato", choices=["short", "largo"])
    ap.add_argument("--fotogramas", type=int, default=18)
    args = ap.parse_args()

    video = Path(args.video)
    if not video.exists():
        print(f"no existe {video}")
        return 1
    carpeta = QA_DIR / video.stem
    print(f"== QA de vídeo · {video.name} ==")
    meta = check_formato(video, args.formato)
    if not meta:
        print("QA: FAIL")
        return 1
    check_ffmpeg_health(video)

    print("[3] Texto")
    textos = []
    for sub in args.subs:
        ps = Path(sub)
        if not ps.exists():
            aviso(f"no existe {sub}")
            continue
        t = leer_texto(ps)
        check_text_and_currency(t, ps.name)
        textos.append(t)
    narracion = "\n".join(textos)
    if not args.subs:
        aviso("sin --subs: no se revisa el texto de la narración")

    fotos = extraer_fotogramas(video, meta["dur"], args.fotogramas, carpeta)
    pantalla = check_pantalla(fotos, meta, narracion)
    check_video_incrustado(fotos, meta)
    if pantalla:
        check_text_and_currency(pantalla + "\n" + narracion, "pantalla + narración")
    hoja(fotos, meta, carpeta / "hoja.png")
    n = fotogramas_con_guias(video)
    print(f"  · {n} fotogramas con guías (rojo 5 %, amarillo 78 %) en {QA_DIR}/*.png: revísalos uno a uno")
    (carpeta / "informe.json").write_text(json.dumps({"video": str(video), "meta": meta, "fallos": FALLOS,
                                                      "avisos": AVISOS}, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    print(f"  · hoja de fotogramas: {carpeta / 'hoja.png'}")
    if FALLOS:
        print(f"QA: FAIL ({len(FALLOS)} fallos)")
        return 1
    print("QA: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
