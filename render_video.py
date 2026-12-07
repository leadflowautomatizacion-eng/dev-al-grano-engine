#!/usr/bin/env python3
"""Dev Al Grano — render de pantalla_cristal.html a MP4 60 fps (Playwright + FFmpeg).

Requiere haber ejecutado antes generar_niveles_audio.py (build/<id>/...).

Uso:
  python render_video.py episodios/ejemplo_short.json [--workers 4] [--max-seg 5]
Salida: build/<id>/<id>.mp4  (H.264 yuv420p 60 fps + AAC 48 kHz, faststart)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from multiprocessing import Process, Queue
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HTML = ROOT / "pantalla_cristal.html"


def lanzar_chromium(pw):
    """Chromium de Playwright; si no está instalado para esta versión, usa CHROMIUM_PATH."""
    args = ["--disable-gpu-vsync", "--force-color-profile=srgb", "--font-render-hinting=none",
            "--disable-lcd-text", "--hide-scrollbars"]
    try:
        return pw.chromium.launch(args=args)
    except Exception:
        ruta = os.environ.get("CHROMIUM_PATH", "/opt/pw-browsers/chromium/chrome-linux/chrome")
        for cand in (ruta, "/opt/pw-browsers/chromium"):
            if Path(cand).is_file():
                return pw.chromium.launch(executable_path=cand, args=args + ["--no-sandbox"])
        raise


def abrir_pagina(pw, build: Path, timeline: dict):
    """Abre la pantalla con los datos inyectados. Devuelve (browser, page)."""
    datos = {"timeline": timeline, "levels": json.loads((build / "audio_levels.json").read_text())}
    w, h = timeline["width"], timeline["height"]
    browser = lanzar_chromium(pw)
    page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
    page.add_init_script("window.__DATA__ = " + json.dumps(datos, ensure_ascii=False) + ";")
    page.goto(f"{HTML.as_uri()}?w={w}&h={h}")
    page.wait_for_function("window.__listo === true && typeof window.setFrame === 'function'")
    return browser, page


def _worker(idx: int, ini: int, fin: int, build: str, timeline: dict, seg: str, cola: Queue) -> None:
    from playwright.sync_api import sync_playwright
    try:
        fps = timeline["fps"]
        ff = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg",
             "-i", "-", "-vf", "scale=in_range=pc:out_range=tv,format=yuv420p", "-color_range", "tv",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
             "-r", str(fps), "-g", str(fps * 2), "-tune", "animation", seg],
            stdin=subprocess.PIPE)
        with sync_playwright() as pw:
            browser, page = abrir_pagina(pw, Path(build), timeline)
            for f in range(ini, fin):
                page.evaluate("f => window.setFrame(f)", f)
                ff.stdin.write(page.screenshot(type="jpeg", quality=93, animations="disabled", caret="hide"))
                if (f - ini) % 300 == 0:
                    cola.put(("prog", idx, f - ini))
            browser.close()
        ff.stdin.close()
        if ff.wait() != 0:
            raise RuntimeError("ffmpeg falló en el segmento")
        cola.put(("ok", idx, fin - ini))
    except Exception as e:  # noqa: BLE001
        cola.put(("err", idx, repr(e)))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episodio")
    ap.add_argument("--build", default="build")
    ap.add_argument("--workers", type=int, default=max(1, min(4, os.cpu_count() or 1)))
    ap.add_argument("--max-seg", type=float, default=0, help="renderiza solo los primeros N segundos (pruebas)")
    args = ap.parse_args()

    ep = json.loads(Path(args.episodio).read_text(encoding="utf-8"))
    build = Path(args.build) / ep["id"]
    timeline = json.loads((build / "timeline.json").read_text(encoding="utf-8"))
    fps, total = timeline["fps"], timeline["frames"]
    if args.max_seg:
        total = min(total, int(args.max_seg * fps))
    salida = build / f"{ep['id']}.mp4"

    n = max(1, min(args.workers, total // fps or 1))
    cortes = [round(i * total / n) for i in range(n + 1)]
    segs = [str(build / f"_seg_{i:02d}.mp4") for i in range(n)]
    print(f"[render] {timeline['width']}x{timeline['height']} @ {fps} fps · {total} fotogramas · {n} workers")

    t0, cola = time.time(), Queue()
    procs = [Process(target=_worker, args=(i, cortes[i], cortes[i + 1], str(build), timeline, segs[i], cola))
             for i in range(n)]
    for p in procs:
        p.start()
    hechos, errores = 0, []
    while hechos + len(errores) < n:
        tipo, i, dato = cola.get()
        if tipo == "ok":
            hechos += 1
        elif tipo == "err":
            errores.append(f"worker {i}: {dato}")
        else:
            print(f"  worker {i}: {dato}/{cortes[i + 1] - cortes[i]}", flush=True)
    for p in procs:
        p.join()
    if errores:
        sys.exit("[render] ERROR\n" + "\n".join(errores))

    lista = build / "_segs.txt"
    lista.write_text("".join(f"file '{Path(s).resolve()}'\n" for s in segs))
    dur = total / fps
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista),
         "-i", str(build / "audio.wav"), "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-t", f"{dur:.3f}", "-movflags", "+faststart", str(salida)], check=True)
    for s in segs:
        Path(s).unlink(missing_ok=True)
    lista.unlink(missing_ok=True)
    print(f"[ok] {salida} · {dur:.2f}s · {time.time() - t0:.0f}s de render")


if __name__ == "__main__":
    main()
