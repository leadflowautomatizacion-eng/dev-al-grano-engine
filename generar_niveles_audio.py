#!/usr/bin/env python3
"""Dev Al Grano — voz (edge-tts) + niveles de audio reales a 60 fps.

Entrada : episodios/<id>.json
Salida  : build/<id>/audio.wav          (48 kHz mono, voz completa)
          build/<id>/audio_levels.json  (60 fps, 20 bandas normalizadas 0..1 + rms)
          build/<id>/timeline.json      (subtítulos con ortografía exacta + tiempos)
          build/<id>/tts_text.json      (texto exacto enviado a edge-tts, para QA)

Uso:
  python generar_niveles_audio.py episodios/ejemplo_short.json
  python generar_niveles_audio.py episodios/ejemplo_short.json --tts-mock   # sin red (pruebas)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
FPS = 60
SR = 48000
N_BANDS = 20
GAP_S = 0.22          # silencio entre escenas
TAIL_S = 0.6          # cola final
FORMATOS = {"largo": (1920, 1080), "short": (1080, 1920)}

# --------------------------------------------------------------------------- fonética

def cargar_diccionario(extra: dict | None = None) -> dict[str, str]:
    data = json.loads((ROOT / "diccionario_fonetico.json").read_text(encoding="utf-8"))
    terms = dict(data.get("terminos_auto", {}))     # aprendidos automáticamente (revisables)
    terms.update(data["terminos"])                    # los manuales mandan
    terms.update(extra or {})
    return terms


def _patron(term: str) -> re.Pattern:
    plural = "(?P<pl>s)?" if term[-1].isalpha() else ""
    return re.compile(r"(?<![\w.\-])" + re.escape(term) + plural + r"(?![\w\-]|\.\w)", re.IGNORECASE)


def aplicar_fonetica(texto: str, dic: dict[str, str]) -> str:
    """Sustituye términos técnicos por su pronunciación (solo para la voz)."""
    out = texto
    for term in sorted(dic, key=len, reverse=True):       # más largos primero
        pron = dic[term]
        if pron.lower() == term.lower():
            continue
        out = _patron(term).sub(lambda m: pron + ("s" if m.groupdict().get("pl") else ""), out)
    return out


def terminos_en(texto: str, dic: dict[str, str]) -> list[str]:
    encontrados, resto = [], texto
    for term in sorted(dic, key=len, reverse=True):
        if _patron(term).search(resto):
            encontrados.append(term)
            resto = _patron(term).sub(" ", resto)
    return encontrados

# --------------------------------------------------------------------------- audio utils

def decodificar(path: Path) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def escribir_wav(path: Path, x: np.ndarray) -> None:
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())


async def tts_edge(texto: str, voz: str, velocidad: str, out_mp3: Path) -> list[tuple[float, float]]:
    """Genera mp3 con edge-tts. Devuelve límites de palabra [(inicio_s, fin_s)]."""
    import edge_tts
    try:
        com = edge_tts.Communicate(texto, voz, rate=velocidad, boundary="WordBoundary")
    except TypeError:                                     # versiones antiguas
        com = edge_tts.Communicate(texto, voz, rate=velocidad)
    palabras = []
    with open(out_mp3, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                ini = ch["offset"] / 1e7
                palabras.append((ini, ini + ch["duration"] / 1e7))
    return palabras


def tts_mock(texto: str, seed: int, velocidad: str = "+0%") -> tuple[np.ndarray, list[tuple[float, float]]]:
    """Voz sintética (sin red) con envolvente silábica: solo para probar el pipeline."""
    rng = np.random.default_rng(seed)
    m = re.match(r"([+-]?\d+)%", velocidad or "")
    ritmo = 1 + (int(m.group(1)) if m else 0) / 100
    palabras, chunks, t = [], [], 0.0
    for w in texto.split():
        dur = (0.09 + 0.055 * len(re.sub(r"\W", "", w))) / ritmo
        n = int(dur * SR)
        tt = np.arange(n) / SR
        f0 = 110 + 25 * rng.standard_normal()
        voz = sum(np.sin(2 * np.pi * f0 * k * tt) / k for k in range(1, 9))
        voz += 0.3 * rng.standard_normal(n)
        env = np.sin(np.pi * np.clip(tt / dur, 0, 1)) ** 0.6 * (0.6 + 0.4 * np.sin(2 * np.pi * 5 * tt) ** 2)
        chunks.append(0.18 * voz * env)
        palabras.append((t, t + dur))
        t += dur
        pausa = (0.28 if w[-1] in ".,;:!?" else 0.05) / ritmo
        chunks.append(np.zeros(int(pausa * SR))); t += pausa
    return np.concatenate(chunks).astype(np.float32), palabras

# --------------------------------------------------------------------------- subtítulos

def trocear(texto: str, max_palabras: int) -> list[list[str]]:
    """Trozos cortos de subtítulo, cortando preferentemente en puntuación."""
    palabras, trozos, actual = texto.split(), [], []
    for w in palabras:
        actual.append(w)
        corte_puntuacion = w[-1] in ".,;:!?" and len(actual) >= max(2, max_palabras // 2)
        if len(actual) >= max_palabras or corte_puntuacion:
            trozos.append(actual); actual = []
    if actual:
        if trozos and len(actual) <= 2 and len(trozos[-1]) + len(actual) <= max_palabras + 2:
            trozos[-1] += actual
        else:
            trozos.append(actual)
    return trozos


def tiempos_por_palabra(palabras_orig: list[str], tts_words: list[str],
                        limites: list[tuple[float, float]], dur: float, dic) -> list[tuple[float, float]]:
    """Tiempo de cada palabra original. Usa WordBoundary si cuadra; si no, reparto proporcional."""
    # palabras TTS que genera cada palabra original
    por_palabra = [len(re.findall(r"\w+", aplicar_fonetica(w, dic))) or 1 for w in palabras_orig]
    if limites and sum(por_palabra) == len(limites):
        res, i = [], 0
        for n in por_palabra:
            res.append((limites[i][0], limites[i + n - 1][1])); i += n
        return res
    pesos = np.array([len(w) + (6 if w[-1] in ".,;:!?" else 1) for w in palabras_orig], float)
    bordes = np.concatenate([[0], np.cumsum(pesos)]) / pesos.sum() * dur
    return [(bordes[i], bordes[i + 1]) for i in range(len(palabras_orig))]

# --------------------------------------------------------------------------- niveles

def extraer_niveles(x: np.ndarray, n_frames: int) -> dict:
    """FFT por fotograma (60 fps) -> 20 bandas log 60 Hz–10 kHz normalizadas + rms."""
    hop = SR // FPS                                       # 800 muestras
    win = 2048
    pad = np.concatenate([np.zeros(win // 2), x, np.zeros(win + hop * 2)])
    ventana = np.hanning(win).astype(np.float32)
    freqs = np.fft.rfftfreq(win, 1 / SR)
    bordes = np.geomspace(60, 10000, N_BANDS + 1)
    idx = [np.where((freqs >= bordes[b]) & (freqs < bordes[b + 1]))[0] for b in range(N_BANDS)]
    idx = [i if len(i) else np.array([np.argmin(abs(freqs - bordes[b]))]) for b, i in enumerate(idx)]

    bandas = np.zeros((n_frames, N_BANDS), np.float32)
    rms = np.zeros(n_frames, np.float32)
    for f in range(n_frames):
        c = f * hop + hop // 2                            # centro del fotograma en x
        seg = pad[c: c + win]
        spec = np.abs(np.fft.rfft(seg * ventana))
        bandas[f] = [spec[i].mean() for i in idx]
        s = x[f * hop: (f + 1) * hop]
        rms[f] = math.sqrt(float(np.mean(s ** 2))) if len(s) else 0.0

    # dB -> 0..1 por banda (inclinación espectral compensada)
    db = 20 * np.log10(bandas + 1e-9)
    techo = np.percentile(db, 98, axis=0)
    suelo = techo - 48
    norm = np.clip((db - suelo) / (techo - suelo), 0, 1) ** 1.6    # curva: más recorrido visual
    # suavizado ataque rápido / caída lenta (visual LED)
    for f in range(1, n_frames):
        prev = norm[f - 1]
        norm[f] = np.where(norm[f] > prev, norm[f], prev * 0.82 + norm[f] * 0.18)
    rms_n = np.clip(rms / (np.percentile(rms, 99) + 1e-9), 0, 1)
    return {
        "fps": FPS, "sample_rate": SR, "bands": N_BANDS, "frames": n_frames,
        "band_edges_hz": [round(float(b), 1) for b in bordes],
        "levels": [[round(float(v), 3) for v in fila] for fila in norm],
        "rms": [round(float(v), 4) for v in rms_n],
    }

# --------------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episodio")
    ap.add_argument("--build", default="build")
    ap.add_argument("--tts-mock", action="store_true", help="voz sintética sin red (solo pruebas)")
    ap.add_argument("--velocidad", help="sobrescribe la velocidad del guion (p. ej. +12%%)")
    ap.add_argument("--max-palabras", type=int, help="palabras máx. por subtítulo")
    args = ap.parse_args()

    from autofix import preparar_episodio
    ep_original = json.loads(Path(args.episodio).read_text(encoding="utf-8"))
    ep, informe = preparar_episodio(ep_original, cargar_diccionario())
    if args.velocidad:
        ep["velocidad"] = args.velocidad
    formato = ep.get("formato", "largo")
    if formato not in FORMATOS:
        sys.exit(f"formato inválido: {formato}")
    out = Path(args.build) / ep["id"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "episodio_corregido.json").write_text(json.dumps(ep, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "autofix.json").write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in informe["fonetica_auto"].items():
        print(f"[autofix] fonética: {k} → «{v}»")
    for c in informe["claves_corregidas"]:
        print(f"[autofix] clave escena {c['escena']}: {c['antes']!r} → {c['despues']!r} ({c['motivo']})")
    for t in informe["textos_normalizados"]:
        print(f"[autofix] texto escena {t['escena']} limpiado")
    dic = cargar_diccionario(ep.get("fonetica"))
    voz, vel = ep.get("voz", "es-ES-AlvaroNeural"), ep.get("velocidad", "+0%")
    max_pal = args.max_palabras or (5 if formato == "short" else 8)

    pistas, captions, tts_log, t0 = [], [], [], 0.0
    for i, esc in enumerate(ep["escenas"]):
        texto = " ".join(esc["texto"].split())
        tts_txt = aplicar_fonetica(texto, dic)
        tts_log.append({"escena": i, "texto": texto, "tts": tts_txt})
        if args.tts_mock:
            audio, limites = tts_mock(tts_txt, seed=i, velocidad=vel)
        else:
            mp3 = out / f"escena_{i:03d}.mp3"
            limites = asyncio.run(tts_edge(tts_txt, voz, vel, mp3))
            audio = decodificar(mp3)
        dur = len(audio) / SR
        palabras = texto.split()
        tw = tiempos_por_palabra(palabras, tts_txt.split(), limites, dur, dic)

        clave = esc.get("clave") or (terminos_en(texto, dic) or [""])[0]
        k = 0
        for trozo in trocear(texto, max_pal):
            ini, fin = tw[k][0], tw[k + len(trozo) - 1][1]
            captions.append({"start": round(t0 + ini, 3), "end": round(t0 + fin, 3),
                             "text": " ".join(trozo), "keyword": clave, "scene": i})
            k += len(trozo)
        pistas.append(audio)
        t0 += dur
        pistas.append(np.zeros(int(GAP_S * SR), np.float32)); t0 += GAP_S
        print(f"[voz] escena {i}: {dur:5.2f}s  «{tts_txt[:70]}»")

    pistas.append(np.zeros(int(TAIL_S * SR), np.float32))
    x = np.concatenate(pistas)
    pico = np.abs(x).max() or 1.0
    x = (x / pico * 0.89).astype(np.float32)               # normaliza a -1 dBFS aprox.
    escribir_wav(out / "audio.wav", x)
    duracion = len(x) / SR

    # subtítulos continuos: cada uno dura hasta el siguiente (sin huecos ni solapes)
    for a, b in zip(captions, captions[1:]):
        a["end"] = round(b["start"], 3)
    captions[-1]["end"] = round(duracion, 3)

    # reextracción REAL desde el wav final (no del buffer) para garantizar sincronía
    x_final = decodificar(out / "audio.wav")
    n_frames = int(math.ceil(len(x_final) / SR * FPS))
    niveles = extraer_niveles(x_final, n_frames)
    niveles["duration"] = round(duracion, 3)
    (out / "audio_levels.json").write_text(json.dumps(niveles, separators=(",", ":")), encoding="utf-8")

    w, h = FORMATOS[formato]
    timeline = {"id": ep["id"], "titulo": ep.get("titulo", ""), "formato": formato,
                "width": w, "height": h, "fps": FPS, "duration": round(duracion, 3),
                "frames": n_frames, "tts_mock": args.tts_mock, "captions": captions}
    (out / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "tts_text.json").write_text(json.dumps(tts_log, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[ok] {duracion:.2f}s · {n_frames} fotogramas · {len(captions)} subtítulos -> {out}")


if __name__ == "__main__":
    main()
