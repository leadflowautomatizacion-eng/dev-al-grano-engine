#!/usr/bin/env python3
"""Máquina de voz propia.  voces | crear | clonar | hacer.  Ver SKILL.md"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from texto import diccionario, frases, hablar, limpio

AQUI = Path(__file__).parent
VOCES = Path(os.environ.get("VOZ_VOCES", AQUI / "voces"))
EMOCIONES = ("triste", "alegre", "enfadado", "misterio", "epico")
TONOS = ("normal", *EMOCIONES, *(f"{e}_suave" for e in EMOCIONES))                      # cada tono es otra grabación de la misma voz, si la hay
SR = 48000


# ---------- guion ----------
def leer(ruta: Path, voz: str, idi: str, dic: dict) -> list[dict]:
    """Un párrafo por línea. Marcas: [voz nombre], [normal] [triste] [alegre suave]…, [pausa 1.5], [ritmo 1.1]."""
    sal, tono, ritmo = [], "normal", 1.0
    for linea in ruta.read_text().splitlines():
        if not linea.strip() or linea.lstrip().startswith("//"):
            continue
        for parte in re.split(r"(\[[^\]]+\])", linea):
            if m := re.fullmatch(r"\[voz (\S+)\]", parte.strip()):
                voz = m[1]
            elif m := re.fullmatch(r"\[pausa ([\d.,]+)\]", parte.strip()):
                if sal:
                    sal[-1]["pausa"] = float(m[1].replace(",", "."))
            elif m := re.fullmatch(r"\[ritmo ([\d.,]+)\]", parte.strip()):
                ritmo = min(1.3, max(.8, float(m[1].replace(",", "."))))
            elif parte.strip().startswith("[") and (t := re.sub(r"[ _]fuerte$", "", parte.strip("[] ").lower().replace("é", "e")).replace(" ", "_")) in TONOS:
                tono = t
            elif parte.strip():
                if re.fullmatch(r"\[[^\]]+\]", parte.strip()):
                    sys.exit(f"Marca desconocida: {parte}")
                for f in frases(parte):
                    if limpio(hablar(f, idi, dic)):
                        sal.append({"ver": f, "decir": hablar(f, idi, dic), "voz": voz, "tono": tono, "ritmo": ritmo, "pausa": .28})
        if sal:
            sal[-1]["pausa"] = max(sal[-1]["pausa"], .6)
    return sal


# ---------- una frase ----------
def recorta(a: np.ndarray, sr: int) -> np.ndarray:
    """Quita el silencio y los chasquidos sueltos de los extremos."""
    n = sr // 100
    e = np.array([np.sqrt((a[i:i + n] ** 2).mean()) for i in range(0, len(a) - n, n)])
    v = e > max(e.max() * .03, 1e-4)
    i = 0
    grupos = []
    while i < len(v):
        if v[i]:
            j = i
            while j < len(v) and v[j:j + 12].any():
                j += 1
            grupos.append((i, j))
            i = j
        i += 1
    grupos = [g for g in grupos if g[1] - g[0] >= 8] or grupos or [(0, len(v))]
    a = a[max(0, (grupos[0][0] - 4) * n):(grupos[-1][1] + 8) * n].copy()
    k = min(len(a) // 2, n)
    a[:k] *= np.linspace(0, 1, k)
    a[-k:] *= np.linspace(1, 0, k)
    return a


def errores(dicho: str, oido: str, idi: str) -> tuple[int, list]:
    """Palabras mal dichas. Se compara por sonido: b/v, h y similares no cuentan como error."""
    def son(t):
        t = re.sub(r"(?<=\d) ?[.,] ?(?=\d{3}\b)", "." if idi == "es" else ",", t)
        x = "".join(limpio(hablar(t, idi)))
        for a, b in ((("ch", "1"), ("ll", "y"), ("qu", "k"), ("h", ""), ("v", "b"), ("ce", "ze"), ("ci", "zi"), ("c", "k"), ("ge", "je"), ("gi", "ji"), ("w", "gu"), ("x", "s"), ("ii", "i")) if idi == "es" else ()):
            x = x.replace(a, b)
        return x
    a, b = son(dicho), son(oido)
    mal = [(a[i:j], b[k:m]) for op, i, j, k, m in SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if op != "equal"]
    return sum(max(len(x), len(y)) for x, y in mal), mal


def oido(hilos=4):
    from faster_whisper import WhisperModel
    return WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=hilos)


def escucha(w, a: np.ndarray, sr: int, idi: str) -> list[tuple]:
    import librosa
    seg, _ = w.transcribe(librosa.resample(a, orig_sr=sr, target_sr=16000), language=idi, word_timestamps=True, beam_size=3, condition_on_previous_text=False)
    return [(x.word.strip(), round(float(x.start), 3), round(float(x.end), 3)) for s in seg for x in s.words]


def graba(fr: list, fs: list, faltan: list, a):
    """Lotes de frases parecidas en largo. Las que no se oigan bien se repiten con otra tirada y se queda la mejor."""
    import soundfile as sf

    from motor import Motor
    M, w, t0, mejor = Motor(a.modelo, os.cpu_count() or 4), oido(os.cpu_count() or 4), time.time(), {}
    cola = [(i, 0) for i in sorted(faltan, key=lambda i: -len(fr[i]["decir"]))]
    hechas = 0
    while cola:
        cola.sort(key=lambda x: -len(fr[x[0]]["decir"]))
        lote, cola = cola[:a.lote], cola[a.lote:]
        refs = [M.voz(*referencia(fr[i]["voz"], fr[i]["tono"])) for i, _ in lote]
        for (i, n), v, x in zip(lote, refs, M.di([fr[i]["decir"] for i, _ in lote], refs, a.idioma, 7 + 1000 * max(n for _, n in lote) + lote[0][0])):
            x = recorta(x, M.sr)
            letras = max(1, len("".join(limpio(fr[i]["decir"]))))
            pal = escucha(w, x, M.sr, a.idioma)
            e, mal = errores(fr[i]["decir"], " ".join(p[0] for p in pal), a.idioma)
            s, ritmo = M.parecido(x, v), letras / (len(x) / M.sr)
            hueco = max([b[1] - c[2] for c, b in zip(pal, pal[1:])] or [0])
            nota = e / letras + max(0, .93 - s) + (.1 if not 8 <= ritmo <= 23 else 0) + (.1 if hueco > 1.1 else 0)
            if i not in mejor or nota < mejor[i][0]:
                mejor[i] = (nota, x, {"error": round(e / letras, 3), "mal": mal[:6], "parecido": round(s, 3), "ritmo": round(ritmo, 1), "palabras": pal, "dur": len(x) / M.sr})
            if nota > .03 and n + 1 < a.tomas:
                cola.append((i, n + 1))
                continue
            _, x, d = mejor.pop(i)
            sf.write(f"{fs[i]}.wav", x, M.sr, subtype="FLOAT")
            Path(f"{fs[i]}.json").write_text(json.dumps({**d, "tomas": n + 1}, ensure_ascii=False))
            hechas += 1
        print(f"[voz] {hechas}/{len(faltan)} frases · {(time.time() - t0) / 60:.1f} min" + (f" · repito {sum(n > 0 for _, n in cola)}" if any(n for _, n in cola) else ""), flush=True)


# ---------- montaje ----------
def referencia(v: str, tono: str = "normal") -> tuple[str, str]:
    """Audio y texto de la voz. Si no hay grabación de ese tono, usa la normal."""
    d = VOCES / v
    f = d / f"{tono}.wav"
    f = next((x for x in (f, d / f"{tono.removesuffix('_suave')}.wav", d / "normal.wav") if x.exists()), d / "normal.wav")
    if not f.exists():
        sys.exit(f"No existe la voz «{v}». Hay: {', '.join(sorted(x.parent.name for x in VOCES.glob('*/normal.wav'))) or 'ninguna'}")
    return str(f), json.loads((d / "ficha.json").read_text())["texto"][f.stem]


def hms(s: float) -> str:
    ms = round(s * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def subtitulos(f: dict, d: dict, t0: float, ancho: int = 42) -> list[tuple]:
    """Ortografía del guion, tiempos de lo que se oye."""
    w, lineas = f["ver"].split(), [[]]
    n = -(-len(f["ver"]) // ancho)                            # líneas parejas: nada de una palabra suelta al final
    ancho = min(ancho, int(len(f["ver"]) / n * 1.15) + 2)
    for p in w:
        if lineas[-1] and len(" ".join(lineas[-1] + [p])) > ancho:
            lineas.append([])
        lineas[-1].append(p)
    pal = d["palabras"] or [("", 0, d["dur"])]
    acum = np.cumsum([0] + [max(1, len(p[0])) for p in pal]) / sum(max(1, len(p[0])) for p in pal)
    en = lambda x: float(np.interp(x, acum, [pal[0][1]] + [p[2] for p in pal]))  # noqa: E731
    n, tot, sal = 0, sum(len(hablar(x)) for x in w), []
    for li in lineas:
        k = sum(len(hablar(x)) for x in li)
        sal.append((t0 + en(n / tot), t0 + en((n + k) / tot), " ".join(li)))
        n += k
    return sal


def hacer(a):
    import pyloudnorm
    import soundfile as sf
    from scipy.signal import resample_poly
    t0, ruta = time.time(), Path(a.guion)
    fr = leer(ruta, a.voz, a.idioma, diccionario(a.pronuncia))
    if not fr:
        sys.exit("El guion está vacío")
    for v in {f["voz"] for f in fr}:
        referencia(v)
    for v, t in sorted({(f["voz"], f["tono"]) for f in fr}):
        if t != "normal" and Path(referencia(v, t)[0]).stem == "normal":
            print(f"[voz] aviso: «{v}» no tiene grabación en tono «{t}»; uso la normal")
    sal = Path(a.salida or f"voz_{ruta.stem}")
    (sal / "frases").mkdir(parents=True, exist_ok=True)
    clave = lambda f: hashlib.sha1(json.dumps([f["decir"], a.idioma, a.modelo, hashlib.sha1(Path(referencia(f["voz"], f["tono"])[0]).read_bytes()).hexdigest()]).encode()).hexdigest()[:14]  # noqa: E731
    fs = [sal / "frases" / clave(f) for f in fr]
    faltan = list({str(p): i for i, p in enumerate(fs) if not p.with_suffix(".json").exists() or a.rehacer and i + 1 in a.rehacer}.values())
    print(f"[voz] {len(fr)} frases, {len(faltan)} por hacer", flush=True)
    if faltan:
        graba(fr, fs, faltan, a)
    med = pyloudnorm.Meter(SR)
    trozos, subs, mal, t = [np.zeros(int(.15 * SR), np.float32)], [], [], .15
    for i, (f, p) in enumerate(zip(fr, fs), 1):
        x, sr = sf.read(f"{p}.wav", dtype="float32")
        d = json.loads(Path(f"{p}.json").read_text())
        x = resample_poly(x, SR // 1000, sr // 1000).astype(np.float32)
        r = f["ritmo"] * a.ritmo
        if abs(r - 1) > .01:                                 # cambia la velocidad sin cambiar el tono
            x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", f"atempo={r}", "-f", "f32le", "-"], input=x.tobytes(), capture_output=True, check=True).stdout, np.float32).copy()
            d = {**d, "dur": d["dur"] / r, "palabras": [(p, b / r, c / r) for p, b, c in d["palabras"]]}
        v = med.integrated_loudness(np.pad(x, (0, max(0, SR - len(x)))))
        v -= {"triste": -2, "misterio": -2.5, "epico": 1.5, "enfadado": 1.5}.get(f["tono"].split("_")[0], 0)      # lo triste, más bajo
        x *= 10 ** ((np.clip(-20 - v, -12, 20)) / 20) if np.isfinite(v) else 1     # mismo volumen de base
        subs += subtitulos(f, d, t)
        trozos += [x, np.zeros(int(f["pausa"] * SR), np.float32)]
        t += len(x) / SR + int(f["pausa"] * SR) / SR
        if d["error"] > .06 or d["parecido"] < .85:
            mal.append((i, f["ver"], d))
    y = np.concatenate(trozos)
    bruto, fin = sal / "bruto.wav", sal / f"{ruta.stem}.wav"
    sf.write(bruto, y, SR, subtype="FLOAT")
    g = a.lufs - med.integrated_loudness(y)
    for _ in range(4):                                       # afina hasta clavar el volumen: el limitador resta un poco
        filtro = f"highpass=f=60,acompressor=threshold=-20dB:ratio=2.2:attack=8:release=120,volume={g:.2f}dB,alimiter=limit=0.84:attack=3:release=60:level=false"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(bruto), "-af", filtro, "-ar", str(SR), str(fin)], check=True)
        falta = a.lufs - med.integrated_loudness(sf.read(fin)[0])
        if abs(falta) < .3:
            break
        g += falta
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(fin), "-b:a", "256k", str(fin.with_suffix(".mp3"))], check=True)
    bruto.unlink()
    subs = [(a0, min(b, subs[k + 1][0]) if k + 1 < len(subs) else b, x) for k, (a0, b, x) in enumerate(subs)]
    fin.with_suffix(".srt").write_text("".join(f"{k}\n{hms(a0)} --> {hms(b)}\n{x}\n\n" for k, (a0, b, x) in enumerate(subs, 1)))
    z, _ = sf.read(fin)
    lufs, dur = med.integrated_loudness(z), len(z) / SR
    ok = not mal and abs(lufs - a.lufs) < .6 and np.abs(z).max() < .99
    print(f"[voz] {dur / 60:.1f} min de audio en {(time.time() - t0) / 60:.1f} min · {lufs:.1f} LUFS → {fin}")
    print("QA: OK" if ok else "QA: REVISAR")
    for i, v, d in mal:
        print(f"  ✗ frase {i}: «{v[:90]}» · error {d['error']:.0%} {d['mal']} · parecido {d['parecido']}")
    if mal:
        print("  Escúchalas. Arregla la palabra en el diccionario o cambia la frase y repite: solo rehace lo que cambie.")
    sys.exit(0 if ok else 1)


def guarda(nombre: str, tono: str, x: np.ndarray, sr: int, texto: str, origen: str):
    import soundfile as sf
    d = VOCES / nombre
    d.mkdir(parents=True, exist_ok=True)
    f = d / "ficha.json"
    j = json.loads(f.read_text()) if f.exists() else {"texto": {}}
    j["origen"], j["texto"][tono] = origen, texto
    sf.write(d / f"{tono}.wav", x / np.abs(x).max() * .8, sr)
    f.write_text(json.dumps(j, ensure_ascii=False, indent=1))


def clonar(a):
    """Busca en la grabación el trozo más limpio de 6 a 11 s que empiece y acabe en pausa."""
    import librosa
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", a.audio, "-vn", "-ac", "1", "-ar", "24000", "-af", "highpass=f=60", "-t", "600", "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32).copy()
    sr = 24000
    pal = escucha(oido(), x, sr, a.idioma)
    db = 20 * np.log10(librosa.feature.rms(y=x, frame_length=1200, hop_length=240)[0] + 1e-6)
    fondo = np.percentile(db, 3)
    op = []
    for i in range(len(pal)):
        if i and pal[i][1] - pal[i - 1][2] < .18:
            continue
        for j in range(i, len(pal)):
            t0, t1 = pal[i][1], pal[j][2]
            if t1 - t0 > 11:
                break
            if t1 - t0 < 6 or j + 1 < len(pal) and pal[j + 1][1] - t1 < .18:
                continue
            y, e = x[int(t0 * sr):int(t1 * sr)], db[int(t0 * 100):int(t1 * 100)]
            corte = (0 if pal[j][0][-1:] in ".!?…" else 4) + (0 if not i or pal[i - 1][0][-1:] in ".!?…" else 4)
            roto = 200 * float((np.abs(y) > .985).mean())
            op.append((min(45, float(np.percentile(e, 80) - max(np.percentile(e, 3), fondo))) - corte - roto - abs(t1 - t0 - 9), i, j))
    if not op:
        sys.exit("No encuentro 6 segundos seguidos de voz clara. Sube de 30 a 60 segundos, sin música ni ruido")
    n, i, j = max(op)
    y = x[max(0, int((pal[i][1] - .08) * sr)):int((pal[j][2] + .12) * sr)]
    t = hablar(a.texto or " ".join(p[0] for p in pal[i:j + 1]), a.idioma)
    guarda(a.nombre, a.tono, y, sr, t, a.origen)
    print(f"Voz «{a.nombre}» ({a.tono}): {len(y) / sr:.1f} s · limpieza {n:.0f} ({'bien' if n > 25 else 'floja: hay ruido, música o eco'})\nTexto: {t}\nSi el texto no es exacto, corrígelo en {VOCES / a.nombre / 'ficha.json'}")


# La muestra española va cargada de ces y zetas: fija el acento y permite medirlo
MUESTRA = {"es": "La ciudad amanecía en silencio. Hacia las diez, cinco comerciantes cruzaron la plaza con decisión. ¿Conocían ya la noticia? Parecía difícil, casi imposible.",
           "en": "There was a time when this city was the center of the world. Every morning, hundreds of people crossed its gates, and who could have imagined what was about to happen?"}


def crear(a):
    """Inventa una voz nueva desde una descripción. Hace varias y descarta las que no tengan el tono pedido."""
    import librosa

    from motor import Motor
    M, w, ok = Motor(diseno=True, hilos=os.cpu_count() or 4), oido(), []
    lo, hi = a.hz
    for n in range(a.intentos):
        x = recorta(M.crea(a.texto or MUESTRA[a.idioma], a.descripcion, a.idioma, 11 * (n + 1)), M.sr)
        f0, v, _ = librosa.pyin(librosa.resample(x, orig_sr=M.sr, target_sr=16000), fmin=60, fmax=400, sr=16000, frame_length=1024)
        hz = float(np.median(f0[v]))
        e, _ = errores(hablar(a.texto or MUESTRA[a.idioma], a.idioma), " ".join(p[0] for p in escucha(w, x, M.sr, a.idioma)), a.idioma)
        bien = lo <= hz <= hi and e <= 3
        print(f"[crear] intento {n + 1}: {len(x) / M.sr:.1f} s, tono {hz:.0f} Hz, {e} letras mal → {'vale' if bien else 'fuera'}", flush=True)
        if bien:
            ok.append(x)
            nom = a.nombre if len(ok) == 1 else f"{a.nombre}{len(ok)}"
            guarda(nom, "normal", x, M.sr, a.texto or MUESTRA[a.idioma], f"Voz inventada por esta máquina. Descripción: {a.descripcion}")
            if len(ok) == a.cuantas:
                break
    sys.exit(0 if ok else "Ninguna ha salido con ese tono. Cambia la descripción o el margen --hz")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="que", required=True)
    s.add_parser("voces")
    c = s.add_parser("clonar")
    c.add_argument("nombre"), c.add_argument("audio"), c.add_argument("--tono", default="normal", choices=TONOS), c.add_argument("--idioma", default="es")
    c.add_argument("--texto", help="lo que dice exactamente el trozo elegido, si la transcripción falla")
    c.add_argument("--origen", required=True, help="de quién es la voz y qué permiso hay")
    n = s.add_parser("crear")
    n.add_argument("nombre"), n.add_argument("descripcion"), n.add_argument("--idioma", default="es"), n.add_argument("--texto")
    n.add_argument("--hz", type=float, nargs=2, default=(85, 255), help="hombre 85-155, mujer 160-255"), n.add_argument("--intentos", type=int, default=6), n.add_argument("--cuantas", type=int, default=1)
    h = s.add_parser("hacer")
    h.add_argument("guion"), h.add_argument("--voz", required=True), h.add_argument("--idioma", default="es"), h.add_argument("--salida")
    h.add_argument("--pronuncia", help="diccionario extra en JSON"), h.add_argument("--tomas", type=int, default=4), h.add_argument("--lote", type=int, default=12)
    h.add_argument("--modelo", default="0.6B", choices=("0.6B", "1.7B")), h.add_argument("--ritmo", type=float, default=1.0)
    h.add_argument("--lufs", type=float, default=-14), h.add_argument("--rehacer", type=int, nargs="*")
    a = p.parse_args()
    if a.que == "voces":
        for f in sorted(VOCES.glob("*/ficha.json")):
            print(f.parent.name, "·", ", ".join(sorted(x.stem for x in f.parent.glob("*.wav"))), "·", json.loads(f.read_text())["origen"])
    else:
        {"clonar": clonar, "crear": crear, "hacer": hacer}[a.que](a)


if __name__ == "__main__":
    main()
