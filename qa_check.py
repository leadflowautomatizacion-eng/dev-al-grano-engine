#!/usr/bin/env python3
"""Dev Al Grano — QA automático. Imprime `QA: OK` solo si pasa TODO (exit 0); si no, `QA: FAIL` (exit 1).

Comprueba:
  1. Texto / fonética  : subtítulos con ortografía técnica exacta; voz sin términos sin adaptar.
  2. ffprobe           : resolución del formato, 60 fps, pista de audio, duración (Short 30–50 s).
  3. DOM               : sin overflow ni solapamientos en fotogramas muestreados (Playwright).
  4. audio_levels.json : 20 bandas 0..1, nº de fotogramas, variación real y sincronía con el audio del MP4.

Uso:
  python qa_check.py episodios/ejemplo_short.json [--video build/<id>/<id>.mp4] [--muestras 40]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

from generar_niveles_audio import (FORMATOS, SR, _patron, aplicar_fonetica,
                                   cargar_diccionario, decodificar)

FALLOS: list[str] = []
AVISOS: list[str] = []


def check(cond: bool, ok: str, ko: str) -> bool:
    print(("  ✔ " + ok) if cond else ("  ✘ " + ko))
    if not cond:
        FALLOS.append(ko)
    return cond


# --------------------------------------------------------------------------- 1. texto / fonética
def qa_texto(ep: dict, build: Path, timeline: dict) -> None:
    print("[1] Texto / fonética")
    dic = cargar_diccionario(ep.get("fonetica"))
    check(all(isinstance(v, str) and v.strip() for v in dic.values()), "diccionario fonético válido",
          "diccionario fonético con valores vacíos")
    tts = json.loads((build / "tts_text.json").read_text(encoding="utf-8"))
    check(len(tts) == len(ep["escenas"]), "una pista de voz por escena", "nº de escenas ≠ pistas de voz")

    for item, esc in zip(tts, ep["escenas"]):
        texto = " ".join(esc["texto"].split())
        check(item["texto"] == texto, f"escena {item['escena']}: guion sin alterar",
              f"escena {item['escena']}: el texto procesado no coincide con el guion")
        check(item["tts"] == aplicar_fonetica(texto, dic), f"escena {item['escena']}: fonética aplicada",
              f"escena {item['escena']}: texto de voz desactualizado (regenera el audio)")
        restos = [t for t, p in dic.items() if p.lower() != t.lower() and _patron(t).search(item["tts"])]
        check(not restos, f"escena {item['escena']}: voz sin términos en ortografía inglesa",
              f"escena {item['escena']}: términos sin adaptar en la voz: {restos}")

    caps = timeline["captions"]
    subtitulos = " ".join(c["text"] for c in caps)
    guion = " ".join(" ".join(e["texto"].split()) for e in ep["escenas"])
    check(subtitulos == guion, "subtítulos = guion (ortografía técnica exacta)",
          "los subtítulos no reproducen el guion exacto")
    pron = {p for t, p in dic.items() if p.lower() != t.lower()}
    fugas = [p for p in pron if re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", subtitulos)]
    check(not fugas, "sin pronunciaciones fonéticas en pantalla", f"fonética filtrada a subtítulos: {fugas}")
    for c in caps:
        if c["keyword"] and not re.search(re.escape(c["keyword"]), " ".join(
                e["texto"] for e in ep["escenas"]), re.I):
            AVISOS.append(f"palabra clave '{c['keyword']}' no aparece en el guion")
    huecos = [i for i, (a, b) in enumerate(zip(caps, caps[1:])) if abs(a["end"] - b["start"]) > 1e-3 or a["end"] <= a["start"]]
    check(not huecos and caps[0]["start"] >= 0, "subtítulos continuos, sin solapes temporales",
          f"subtítulos solapados/vacíos en índices {huecos[:5]}")


# --------------------------------------------------------------------------- 2. ffprobe
def ffprobe(video: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
                         check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def qa_video(video: Path, timeline: dict, formato: str) -> float:
    print("[2] ffprobe")
    if not check(video.exists() and video.stat().st_size > 0, f"existe {video.name}", f"no existe {video}"):
        return 0.0
    info = ffprobe(video)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    w, h = FORMATOS[formato]
    if not check(v is not None, "pista de vídeo", "sin pista de vídeo"):
        return 0.0
    check((v["width"], v["height"]) == (w, h), f"resolución {w}x{h}", f"resolución {v['width']}x{v['height']} ≠ {w}x{h}")
    num, den = map(int, v["r_frame_rate"].split("/"))
    anum, aden = map(int, v.get("avg_frame_rate", "0/1").split("/"))
    check(abs(num / den - 60) < 0.01 and aden and abs(anum / aden - 60) < 0.1, "60 fps",
          f"fps {v['r_frame_rate']} (avg {v.get('avg_frame_rate')}) ≠ 60")
    check(v.get("pix_fmt") == "yuv420p", "yuv420p (compatible YouTube)", f"pix_fmt {v.get('pix_fmt')}")
    check(a is not None and int(a.get("sample_rate", 0)) >= 44100 and int(a.get("channels", 0)) >= 1,
          "pista de audio", "falta pista de audio válida")
    dur = float(info["format"]["duration"])
    check(abs(dur - timeline["duration"]) < 0.25, f"duración {dur:.2f}s = audio {timeline['duration']:.2f}s",
          f"duración {dur:.2f}s ≠ audio {timeline['duration']:.2f}s")
    if formato == "short":
        check(30 <= dur <= 50, f"Short en 30–50 s ({dur:.1f}s)", f"Short fuera de 30–50 s ({dur:.1f}s)")
    elif not 360 <= dur <= 660:
        AVISOS.append(f"largo de {dur / 60:.1f} min (objetivo ~8 min)")
    if v and a:
        vdur, adur = float(v.get("duration", dur)), float(a.get("duration", dur))
        check(abs(vdur - adur) < 0.1, "vídeo y audio con la misma duración", f"desfase vídeo {vdur:.2f}s / audio {adur:.2f}s")
    return dur


# --------------------------------------------------------------------------- 3. DOM
def qa_dom(build: Path, timeline: dict, muestras: int) -> None:
    print("[3] DOM: overflow / solapamientos")
    from playwright.sync_api import sync_playwright
    from render_video import abrir_pagina
    fps, n = timeline["fps"], timeline["frames"]
    frames = {0, n - 1}
    for c in timeline["captions"]:                        # cada subtítulo: inicio y mitad
        frames.add(min(n - 1, int(c["start"] * fps) + 2))
        frames.add(min(n - 1, int((c["start"] + c["end"]) / 2 * fps)))
    rng = np.random.default_rng(7)
    frames |= set(int(x) for x in rng.integers(0, n, muestras))
    malos = []
    with sync_playwright() as pw:
        browser, page = abrir_pagina(pw, build, timeline)
        for f in sorted(frames):
            page.evaluate("f => window.setFrame(f)", f)
            r = page.evaluate("window.__qa()")
            if not r["ok"]:
                malos.append((f, r["problemas"], r["sub"]))
        browser.close()
    check(not malos, f"{len(frames)} fotogramas sin overflow ni solapamientos",
          f"{len(malos)} fotogramas con problemas de layout, p. ej. f{malos[0][0]}: {malos[0][1]} «{malos[0][2]}»"
          if malos else "")


# --------------------------------------------------------------------------- 4. audio_levels.json
def qa_niveles(build: Path, video: Path, timeline: dict) -> None:
    print("[4] audio_levels.json")
    lv = json.loads((build / "audio_levels.json").read_text())
    L, rms = np.array(lv["levels"], float), np.array(lv["rms"], float)
    check(lv["fps"] == 60 and lv["bands"] == 20 and L.ndim == 2 and L.shape[1] == 20, "60 fps · 20 bandas",
          f"estructura inválida fps={lv.get('fps')} bandas={lv.get('bands')}")
    esperados = int(np.ceil(timeline["duration"] * 60))
    check(abs(len(L) - esperados) <= 2 and len(rms) == len(L) == lv["frames"] == timeline["frames"],
          f"{len(L)} fotogramas ≈ duración×60 ({esperados})", f"fotogramas {len(L)} ≠ {esperados}")
    check(L.min() >= 0 and L.max() <= 1 and rms.min() >= 0 and rms.max() <= 1, "valores normalizados 0..1",
          "valores fuera de 0..1")
    var_t = L.std(axis=0)
    check((var_t > 0.05).sum() >= 16 and rms.std() > 0.05, f"variación real (σ bandas med. {np.median(var_t):.2f}, σ rms {rms.std():.2f})",
          f"niveles planos: solo {(var_t > 0.05).sum()}/20 bandas varían, σ rms {rms.std():.3f}")
    check(0.02 < L.mean() < 0.9, f"nivel medio razonable ({L.mean():.2f})", f"nivel medio anómalo ({L.mean():.2f})")

    # sincronía: rms del json vs rms medido en el audio FINAL del mp4
    if not video.exists():
        return
    x = decodificar(video)
    hop = SR // 60
    n = min(len(rms), len(x) // hop)
    medido = np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1))
    a, b = rms[:n] - rms[:n].mean(), medido - medido.mean()
    lags = range(-6, 7)
    corr = [float(np.corrcoef(np.roll(a, k)[10:-10], b[10:-10])[0, 1]) for k in lags]
    mejor = int(np.argmax(corr))
    check(corr[6] > 0.9 and abs(lags[mejor]) <= 1,
          f"sincronía con el audio del MP4 (r={corr[6]:.3f}, desfase {lags[mejor]} fotogramas)",
          f"desincronía: r={corr[6]:.3f}, mejor desfase {lags[mejor]} fotogramas")
    voz = medido > np.percentile(medido, 60)
    check(rms[:n][voz].mean() > rms[:n][~voz].mean() + 0.1, "el ecualizador sube con la voz y baja en silencios",
          "los niveles no siguen a la voz")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episodio")
    ap.add_argument("--build", default="build")
    ap.add_argument("--video")
    ap.add_argument("--muestras", type=int, default=40, help="fotogramas aleatorios extra para el QA de DOM")
    args = ap.parse_args()

    ep = json.loads(Path(args.episodio).read_text(encoding="utf-8"))
    build = Path(args.build) / ep["id"]
    corregido = build / "episodio_corregido.json"          # guion tras autofix (lo que se renderizó)
    if corregido.exists():
        ep = json.loads(corregido.read_text(encoding="utf-8"))
    timeline = json.loads((build / "timeline.json").read_text(encoding="utf-8"))
    video = Path(args.video) if args.video else build / f"{ep['id']}.mp4"
    print(f"== QA Dev Al Grano · {ep['id']} ({timeline['formato']}) ==")
    if timeline.get("tts_mock"):
        AVISOS.append("audio generado con --tts-mock (no publicable)")

    def qa_extra() -> None:
        print("[5] Salud de imagen/audio y coherencia de moneda (scripts/qa_video.py)")
        sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
        import qa_video
        qa_video.FALLOS, qa_video.AVISOS = FALLOS, AVISOS      # comparte la lista de fallos
        if video.exists():
            qa_video.check_ffmpeg_health(video)
        texto = "\n".join([ep.get("titulo", "")] + [e["texto"] for e in ep["escenas"]])
        qa_video.check_text_and_currency(texto, "guion + título")

    for paso in (lambda: qa_texto(ep, build, timeline),
                 qa_extra,
                 lambda: qa_video(video, timeline, timeline["formato"]),
                 lambda: qa_dom(build, timeline, args.muestras),
                 lambda: qa_niveles(build, video, timeline)):
        try:
            paso()
        except Exception as e:  # noqa: BLE001
            check(False, "", f"error en QA: {e!r}")

    for a in AVISOS:
        print(f"  ⚠ {a}")
    (build / "qa_report.json").write_text(json.dumps({"ok": not FALLOS, "fallos": FALLOS, "avisos": AVISOS},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
    if FALLOS:
        print(f"QA: FAIL ({len(FALLOS)} fallos)")
        raise SystemExit(1)
    print("QA: OK")


if __name__ == "__main__":
    main()
