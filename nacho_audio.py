#!/usr/bin/env python3
"""NachoAudio (nacho_audio.py) — Voz clonada gratis con Chatterbox (multilingüe, licencia MIT).

Genera la locución de un guion con TU voz clonada a partir de una muestra de ~10 s.
Por cada frase hace varias tomas y se queda con la mejor de forma automática:
  - parecido con tu voz (encoder de voz de Chatterbox, coseno 0–1)
  - palabras bien dichas (faster-whisper; si no está instalado, solo parecido)
Salida: <salida>.wav (48 kHz, -14 LUFS), <salida>.mp3, <salida>.srt y <salida>.json (informe).

Uso:
  python nacho_audio.py guion.txt --ref voces/mi_voz.wav --salida build/voz/mi_video
  python nacho_audio.py episodios/ep.json --ref video.mp4 --ref-inicio 20 --tomas 3

Guion: .txt (texto libre; se parte en frases) o .json con "escenas":[{"texto":...}].
La muestra de voz debe ser tuya o de alguien que te haya dado permiso.
No subas la muestra a un repo público: voces/ está en .gitignore.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

MAX_CHARS = 150          # fragmentos cortos: mejor voz y subtítulos legibles
SR_SCORE = 16000


def leer_guion(ruta: Path) -> list[str]:
    if ruta.suffix.lower() == ".json":
        data = json.loads(ruta.read_text(encoding="utf-8"))
        texto = " ".join(e["texto"] for e in data.get("escenas", []))
    else:
        texto = ruta.read_text(encoding="utf-8")
    texto = re.sub(r"\s+", " ", texto).strip()
    frases = re.split(r"(?<=[.!?¿¡…])\s+", texto)
    trozos, actual = [], ""
    for f in frases:
        if not f:
            continue
        if len(f) > MAX_CHARS:  # frase larguísima: partir por comas
            for p in re.split(r"(?<=[,;:])\s+", f):
                if actual and len(actual) + len(p) + 1 > MAX_CHARS:
                    trozos.append(actual); actual = p
                else:
                    actual = f"{actual} {p}".strip()
            continue
        if actual and len(actual) + len(f) + 1 > MAX_CHARS:
            trozos.append(actual); actual = f
        else:
            actual = f"{actual} {f}".strip()
    if actual:
        trozos.append(actual)
    return trozos


def preparar_ref(ref: Path, inicio: float, dur: float, tmp: Path) -> Path:
    out = tmp / "ref.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(inicio), "-t", str(dur), "-i", str(ref),
                    "-vn", "-ac", "1", "-ar", "24000", str(out)], check=True)
    return out


def normalizar(p: str) -> list[str]:
    return [w for w in re.sub(r"[^\wáéíóúüñ ]", " ", p.lower()).split() if w]


def a_16k(w: np.ndarray, sr: int) -> np.ndarray:
    import librosa
    return librosa.resample(w.astype(np.float32), orig_sr=sr, target_sr=SR_SCORE)


def srt_t(s: float) -> str:
    h, r = divmod(s, 3600); m, r = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(r):02d},{int((r % 1) * 1000):03d}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("guion", type=Path)
    ap.add_argument("--ref", type=Path, required=True, help="muestra de voz (.wav/.mp3/.mp4)")
    ap.add_argument("--ref-inicio", type=float, default=0.0, help="segundo donde empieza la muestra")
    ap.add_argument("--ref-dur", type=float, default=11.0)
    ap.add_argument("--salida", type=Path, default=None, help="ruta sin extensión")
    ap.add_argument("--tomas", type=int, default=3, help="tomas por frase (se elige la mejor)")
    ap.add_argument("--exaggeration", type=float, default=0.5, help="expresividad (0.5 = más parecido)")
    ap.add_argument("--cfg", type=float, default=0.5, help="cfg_weight (ritmo)")
    ap.add_argument("--pausa", type=float, default=0.35, help="silencio entre frases (s)")
    ap.add_argument("--idioma", default="es")
    ap.add_argument("--whisper", default="small", help="modelo faster-whisper para puntuar ('' = sin whisper)")
    a = ap.parse_args()

    import torch
    import torchaudio as ta
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    dev = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    if dev == "cpu":
        torch.set_num_threads(max(1, torch.get_num_threads()))
    salida = a.salida or Path("build/voz") / a.guion.stem
    salida.parent.mkdir(parents=True, exist_ok=True)
    trozos = leer_guion(a.guion)
    print(f"[NachoAudio] {len(trozos)} fragmentos · {a.tomas} tomas · dispositivo {dev}", flush=True)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        ref = preparar_ref(a.ref, a.ref_inicio, a.ref_dur, tmp)
        m = ChatterboxMultilingualTTS.from_pretrained(device=dev)
        import librosa
        ref_emb = m.ve.embeds_from_wavs([librosa.load(str(ref), sr=SR_SCORE)[0]], sample_rate=SR_SCORE)[0]

        asr = None
        if a.whisper:
            try:
                from faster_whisper import WhisperModel
                asr = WhisperModel(a.whisper, device="cuda" if dev == "cuda" else "cpu",
                                   compute_type="float16" if dev == "cuda" else "int8")
            except Exception as e:  # noqa: BLE001
                print(f"[NachoAudio] sin whisper ({e}); puntúo solo parecido", flush=True)

        piezas, informe, t_ini = [], [], 0.0
        silencio = torch.zeros(1, int(m.sr * a.pausa))
        for i, txt in enumerate(trozos, 1):
            mejor = None
            for k in range(a.tomas):
                torch.manual_seed(1000 * i + k)
                w = m.generate(txt, language_id=a.idioma, audio_prompt_path=str(ref),
                               exaggeration=a.exaggeration, cfg_weight=a.cfg)
                w16 = a_16k(w[0].cpu().numpy(), m.sr)
                e = m.ve.embeds_from_wavs([w16], sample_rate=SR_SCORE)[0]
                sim = float(np.dot(ref_emb, e) / (np.linalg.norm(ref_emb) * np.linalg.norm(e)))
                acc = None
                if asr:
                    segs, _ = asr.transcribe(w16, language=a.idioma, beam_size=1)
                    oido = " ".join(s.text for s in segs)
                    acc = difflib.SequenceMatcher(None, normalizar(txt), normalizar(oido)).ratio()
                nota = sim + (acc if acc is not None else 0) * 1.5   # una palabra mal pesa más que el timbre
                if mejor is None or nota > mejor["nota"]:
                    mejor = {"nota": nota, "sim": sim, "acc": acc, "wav": w.cpu(), "toma": k + 1}
                if acc is not None and acc >= 0.99 and sim >= 0.93:
                    break  # toma perfecta: no gastar más tiempo
            dur = mejor["wav"].shape[1] / m.sr
            piezas += [mejor["wav"], silencio]
            informe.append({"n": i, "texto": txt, "inicio": round(t_ini, 3), "fin": round(t_ini + dur, 3),
                            "toma": mejor["toma"], "parecido": round(mejor["sim"], 3),
                            "palabras_ok": None if mejor["acc"] is None else round(mejor["acc"], 3)})
            t_ini += dur + a.pausa
            aviso = "" if (mejor["acc"] is None or mejor["acc"] >= 0.9) else "  << REVISAR"
            print(f"  [{i}/{len(trozos)}] toma {mejor['toma']} parecido={mejor['sim']:.3f} "
                  f"palabras={mejor['acc'] if mejor['acc'] is None else round(mejor['acc'], 2)}{aviso}", flush=True)

        crudo = tmp / "crudo.wav"
        ta.save(str(crudo), torch.cat(piezas, 1), m.sr)
        wav = salida.with_suffix(".wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(crudo), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                        "-ar", "48000", "-ac", "1", str(wav)], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-b:a", "192k",
                        str(salida.with_suffix(".mp3"))], check=True)

    salida.with_suffix(".srt").write_text("\n".join(
        f"{r['n']}\n{srt_t(r['inicio'])} --> {srt_t(r['fin'])}\n{r['texto']}\n" for r in informe), encoding="utf-8")
    revisar = [r["n"] for r in informe if r["palabras_ok"] is not None and r["palabras_ok"] < 0.9]
    resumen = {"fragmentos": len(informe), "duracion_s": round(t_ini, 2),
               "parecido_medio": round(float(np.mean([r["parecido"] for r in informe])), 3),
               "revisar": revisar, "ajustes": {"tomas": a.tomas, "exaggeration": a.exaggeration, "cfg": a.cfg},
               "detalle": informe}
    salida.with_suffix(".json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[NachoAudio] OK {wav} · {resumen['duracion_s']} s · parecido medio {resumen['parecido_medio']}"
          + (f" · revisar fragmentos {revisar}" if revisar else ""), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
