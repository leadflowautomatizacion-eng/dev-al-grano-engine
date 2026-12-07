#!/usr/bin/env python3
"""Dev Al Grano — render de pantalla_cristal.html a MP4 (Playwright + FFmpeg).

Requiere haber ejecutado antes generar_niveles_audio.py (build/<id>/...).

REANUDABLE: cada fotograma se guarda como JPEG individual en build/<id>/frames/.
Si el proceso muere a mitad (apagón del contenedor, timeout, etc.), al volver a
ejecutar el mismo comando se saltan los fotogramas ya capturados y continúa
donde se quedó, en vez de perder el trabajo hecho.

Uso:
  python render_video.py episodios/ejemplo_short.json [--workers 4] [--max-seg 5]
Salida: build/<id>/<id>.mp4  (H.264 yuv420p + AAC 48 kHz, faststart)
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


def _worker(idx: int, ini: int, fin: int, build: str, timeline: dict, frames_dir: str, cola: Queue) -> None:
    from playwright.sync_api import sync_playwright
    try:
        fdir = Path(frames_dir)
        pendientes = [f for f in range(ini, fin) if not (fdir / f"{f:07d}.jpg").exists()]
        if not pendientes:
            cola.put(("ok", idx, fin - ini))
            return
        with sync_playwright() as pw:
            browser, page = abrir_pagina(pw, Path(build), timeline)
            hecho = 0
            for f in pendientes:
                page.evaluate("f => window.setFrame(f)", f)
                img = page.screenshot(type="jpeg", quality=93, animations="disabled", caret="hide")
                tmp = fdir / f"{f:07d}.jpg.tmp"
                tmp.write_bytes(img)
                tmp.rename(fdir / f"{f:07d}.jpg")
                hecho += 1
                if hecho % 100 == 0:
                    cola.put(("prog", idx, hecho))
            browser.close()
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

    frames_dir = build / "frames"
    frames_dir.mkdir(exist_ok=True)
    # limpia .tmp huérfanos de una ejecución anterior interrumpida a media escritura
    for tmp in frames_dir.glob("*.tmp"):
        tmp.unlink(missing_ok=True)

    ya = sum(1 for f in range(total) if (frames_dir / f"{f:07d}.jpg").exists())
    print(f"[render] {timeline['width']}x{timeline['height']} @ {fps} fps · {total} fotogramas "
          f"· {ya} ya capturados ({ya * 100 // max(total,1)}%)")

    if ya < total:
        n = max(1, min(args.workers, total // fps or 1))
        cortes = [round(i * total / n) for i in range(n + 1)]
        print(f"[render] capturando con {n} workers...")
        t0, cola = time.time(), Queue()
        procs = [Process(target=_worker, args=(i, cortes[i], cortes[i + 1], str(build), timeline, str(frames_dir), cola))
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
                print(f"  worker {i}: +{dato} nuevos", flush=True)
        for p in procs:
            p.join()
        if errores:
            sys.exit("[render] ERROR\n" + "\n".join(errores))
        print(f"[render] captura completa en {time.time() - t0:.0f}s")

    faltan = [f for f in range(total) if not (frames_dir / f"{f:07d}.jpg").exists()]
    if faltan:
        sys.exit(f"[render] ERROR: faltan {len(faltan)} fotogramas tras la captura (p.ej. {faltan[0]})")

    print("[render] codificando MP4 final...")
    dur = total / fps
    t1 = time.time()
    patron = str(frames_dir / "%07d.jpg")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-start_number", "0", "-i", patron,
         "-i", str(build / "audio.wav"),
         "-vf", "scale=in_range=pc:out_range=tv,format=yuv420p", "-color_range", "tv",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
         "-r", str(fps), "-g", str(fps * 2), "-tune", "animation",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-t", f"{dur:.3f}", "-movflags", "+faststart", str(salida)], check=True)
    print(f"[render] encode en {time.time() - t1:.0f}s")

    # solo se borran los frames tras un mp4 final válido
    if salida.exists() and salida.stat().st_size > 0:
        import shutil
        shutil.rmtree(frames_dir, ignore_errors=True)

    print(f"[ok] {salida} · {dur:.2f}s de vídeo")


if __name__ == "__main__":
    main()
