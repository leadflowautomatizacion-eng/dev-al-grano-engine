"""Núcleo común de las máquinas de vídeo (canal casa, canal coches y los que vengan). Coste 0 €.

guion (temas/<id>.json) → voz edge-tts con tiempos por palabra (GitHub Actions) → escenas 3D (Nacho Farm en vuelo para
cámara en movimiento; bucles exactos para piezas que giran) + tarjetas web → montaje (subtítulos palabra a palabra,
etiquetas que siguen a las piezas, títulos, efectos, música propia, -14 LUFS) → QA → miniatura y texto de publicación.

Cada canal define un dict CANAL:
  raiz:       carpeta del canal
  visuales:   {visual: {"archivo": "escenas/x.py", "plano": "nombre", "tipo": "vuelo"|"bucle"|"actions"|"todo"|"web", "bucle": frames}}
              vuelo = granja aquí (solo cámara); bucle = una vuelta en Actions y se repite; actions = plano entero en Actions
  color:      color de acento (palabra dicha en los subtítulos, etiquetas)
  ambiente:   "interior" | "taller" | "calle"
  musica:     {"tono": "re", "tempo": 84, "animo": "intriga"|"tecnico"|"calido"}
  efectos:    {visual: función(canvas, t_local, duración, linea)} dibujos extra encima (ondas, tacómetro…)

Escena del guion (además de id/texto/sub/visual/datos):
  "titulo": "¿N o D?"                             rótulo grande animado arriba
  "etiquetas": [{"ancla": "bomba", "texto": "Bomba", "desde": .4}]   (anclas guardadas por la escena 3D)
  "capitulo": "Qué pasa dentro"                  capítulo de YouTube que empieza aquí
  "miniatura": true                              fotograma base de la miniatura
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GRANJA = REPO / "nacho_farm"
GH_REPO = os.environ.get("GH_REPO", "leadflowautomatizacion-eng/dev-al-grano-engine")
FPS = 30
W, H = 1920, 1080
PAUSA = .45
SEGURO = .05                      # margen seguro del 5 %


def sh(*a, **k):
    return subprocess.run(a, check=True, text=True, capture_output=True, **k).stdout


def duracion(f: Path) -> float:
    return float(sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)))


# ───────────────────────── 1. voz ─────────────────────────
def voz(t: dict, d: Path, canal: dict):
    vd = d / "voz"
    if all((vd / f"{e['id']}.mp3").exists() for e in t["escenas"]):
        return
    vd.mkdir(parents=True, exist_ok=True)
    lineas = canal["raiz"] / "lineas" / f"{t['id']}.json"
    lineas.parent.mkdir(exist_ok=True)
    lineas.write_text(json.dumps([{"id": e["id"], "voz": t["voz"], "rate": t.get("rate", "+0%"), "texto": e["texto"]}
                                  for e in t["escenas"]], ensure_ascii=False, indent=1))
    rel = lineas.relative_to(REPO).as_posix()
    print(f"[máquina] voz: {rel} → GitHub Actions (edge-tts)", flush=True)
    subprocess.run(["git", "-C", str(REPO), "add", rel], check=True)
    if subprocess.run(["git", "-C", str(REPO), "diff", "--cached", "--quiet"]).returncode:
        subprocess.run(["git", "-C", str(REPO), "commit", "-qm", f"Voz: líneas de {t['id']}"], check=True)
        subprocess.run(["git", "-C", str(REPO), "push", "-q", "origin", "HEAD:main"], check=True)
    api = f"repos/{GH_REPO}/actions/workflows/tts_lineas.yml"
    antes = json.loads(sh("gh", "api", f"{api}/runs?per_page=1"))["workflow_runs"]
    ultimo = antes[0]["id"] if antes else 0
    sh("gh", "api", "-X", "POST", f"{api}/dispatches", "-f", "ref=main", "-f", f"inputs[lineas]={rel}")
    for _ in range(120):
        time.sleep(10)
        r = json.loads(sh("gh", "api", f"{api}/runs?per_page=1"))["workflow_runs"]
        if r and r[0]["id"] != ultimo and r[0]["status"] == "completed":
            if r[0]["conclusion"] != "success":
                raise SystemExit("La voz falló en GitHub Actions")
            art = json.loads(sh("gh", "api", f"repos/{GH_REPO}/actions/runs/{r[0]['id']}/artifacts"))["artifacts"][0]["id"]
            z = vd / "v.zip"
            z.write_bytes(subprocess.run(["gh", "api", f"repos/{GH_REPO}/actions/artifacts/{art}/zip"], check=True, capture_output=True).stdout)
            zipfile.ZipFile(z).extractall(vd)
            z.unlink()
            return
    raise SystemExit("La voz no terminó en 20 minutos")


def palabras(d: Path, e: dict, dv: float) -> list[tuple[float, float, str]]:
    """(inicio, fin, palabra) de los subtítulos. Usa los tiempos reales de edge-tts si los hay; si el texto dicho y el
    escrito no tienen las mismas palabras (números en letra), reparte por longitud dentro del tramo real de voz."""
    sub = e.get("sub", e["texto"]).split()
    f = d / "voz" / f"{e['id']}.json"
    reales = json.loads(f.read_text()) if f.exists() else []
    if reales and len(reales) == len(sub):
        return [(p["t"], p["t"] + max(p["d"], .12), w) for p, w in zip(reales, sub)]
    t0, t1 = (reales[0]["t"], reales[-1]["t"] + reales[-1]["d"]) if reales else (.05, dv - .1)
    pesos = [len(w) + 2 for w in sub]
    tot, acc, out = sum(pesos), 0.0, []
    for w, p in zip(sub, pesos):
        a = t0 + (t1 - t0) * acc / tot
        acc += p
        out.append((a, t0 + (t1 - t0) * acc / tot, w))
    return out


# ───────────────────────── 2. plan ─────────────────────────
def planificar(t: dict, d: Path, canal: dict) -> dict:
    tiempos, esc, t0, linea = {}, [], 0.0, []
    por_archivo: dict[str, int] = {}
    vis = canal["visuales"]
    for e in t["escenas"]:
        dv = duracion(d / "voz" / f"{e['id']}.mp3")
        n = round((dv + PAUSA + e.get("pausa", 0)) * FPS)
        v = vis[e["visual"]]
        arch = (canal["raiz"] / v["archivo"]).resolve()
        rel = os.path.relpath(arch, d / "produccion" / t["id"])         # la granja resuelve rutas desde su carpeta
        rel_base = os.path.relpath(arch, d)
        tipo = v.get("tipo", "vuelo")
        if tipo in ("vuelo", "todo"):
            tiempos[v["plano"]] = n
            ini = por_archivo.get(str(arch), 0) + 1
            por_archivo[str(arch)] = ini + n - 1
            tiempos[v["plano"] + "_inicio"] = ini
            b = {"id": e["id"], "motor": "blender", "modo": tipo, "archivo": rel_base, "desde": ini, "hasta": ini + n - 1}
            if v.get("cada"):                                             # menos fotogramas calculados: brillos o reflejos fuertes
                b["cada"] = v["cada"]
            esc.append(b)
        elif tipo == "bucle":
            tiempos[v["plano"]] = v.get("bucle", 60)
            esc.append({"id": e["id"], "motor": "video", "archivo": f"bucles/{e['id']}.mp4", "segundos": n / FPS,
                        "_bucle": {"escena": str(arch), "plano": v["plano"], "frames": v.get("bucle", 60)}})
        elif tipo == "actions":                                           # plano entero renderizado en Actions, sin atajos
            tiempos[v["plano"]] = n
            ini = por_archivo.get(str(arch), 0) + 1
            por_archivo[str(arch)] = ini + n - 1
            tiempos[v["plano"] + "_inicio"] = ini
            esc.append({"id": e["id"], "motor": "video", "archivo": f"bucles/{e['id']}.mp4", "segundos": n / FPS,
                        "_bucle": {"escena": str(arch), "plano": v["plano"], "frames": n, "desde": ini}})
        else:
            esc.append({"id": e["id"], "motor": "web", "archivo": rel_base, "segundos": n / FPS, "datos": e.get("datos", {})})
        linea.append({"id": e["id"], "t0": t0, "t1": t0 + n / FPS, "voz": t0 + .12, "sub": e.get("sub", e["texto"]),
                      "visual": e["visual"], "plano": v.get("plano"), "tipo": tipo, "n": n,
                      "palabras": [(a + t0 + .12, b + t0 + .12, w) for a, b, w in palabras(d, e, dv)],
                      **{k: e[k] for k in ("titulo", "etiquetas", "capitulo", "miniatura", "datos", "efecto") if k in e}})
        t0 += n / FPS
    del rel
    (d / "tiempos.json").write_text(json.dumps(tiempos))
    proyecto = {"id": t["id"], "fps": FPS, "ancho": W, "alto": H, "kbps": 20000,
                "escenas": [{k: v for k, v in x.items() if not k.startswith("_")} for x in esc]}
    (d / "proyecto.json").write_text(json.dumps(proyecto, ensure_ascii=False, indent=1))
    (d / "linea.json").write_text(json.dumps(linea, ensure_ascii=False, indent=1))
    return {"linea": linea, "dur": t0, "bucles": [x for x in esc if "_bucle" in x]}


# ───────────────────────── 3. imagen ─────────────────────────
RENDER_BUCLE = r'''
import sys, os, runpy, bpy
escena, plano, frames, salida = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
d0 = int(sys.argv[5]) if len(sys.argv) > 5 else 1
os.environ["PLANO"] = plano
runpy.run_path(escena, run_name="escena")
S = bpy.context.scene
S.render.image_settings.file_format = "PNG"
for f in range(d0, d0 + frames):
    d = os.path.join(salida, f"{f:05d}.png")
    if os.path.exists(d):
        continue
    S.frame_set(f)
    S.render.filepath = d
    bpy.ops.render.render(write_still=True)
    print("[bucle]", plano, f, "/", frames, flush=True)
'''


def _bucle_en_actions(escena: Path, plano: str, frames: int, carpeta: Path, por_trabajo=4, desde=1, tiempos="{}"):
    """Lanza el workflow render_bucle.yml (muchas máquinas gratis en paralelo) y baja los fotogramas a `carpeta`."""
    api = f"repos/{GH_REPO}/actions/workflows/render_bucle.yml"
    etiqueta = f"{int(time.time())}"
    rel = escena.relative_to(REPO).as_posix()
    sh("gh", "api", "-X", "POST", f"{api}/dispatches", "-f", "ref=main", "-f", f"inputs[escena]={rel}", "-f", f"inputs[plano]={plano}",
       "-f", f"inputs[frames]={frames}", "-f", f"inputs[por_trabajo]={por_trabajo}", "-f", f"inputs[etiqueta]={etiqueta}",
       "-f", f"inputs[desde]={desde}", "-f", f"inputs[tiempos]={tiempos}")
    return etiqueta


def _esperar_actions(pedidos: dict):
    """pedidos: {etiqueta: (plano, carpeta)}. Espera a que acaben los runs y descarga sus artifacts."""
    api = f"repos/{GH_REPO}/actions/workflows/render_bucle.yml"
    pend = dict(pedidos)
    for _ in range(360):
        runs = json.loads(sh("gh", "api", f"{api}/runs?per_page=30"))["workflow_runs"]
        for r in runs:
            for et, (plano, carpeta) in list(pend.items()):
                if r["display_title"] == f"Bucle {plano} {et}" and r["status"] == "completed":
                    if r["conclusion"] != "success":
                        raise SystemExit(f"render en Actions de {plano} falló: {r['html_url']}")
                    arts, pag = [], 1
                    while True:
                        a = json.loads(sh("gh", "api", f"repos/{GH_REPO}/actions/runs/{r['id']}/artifacts?per_page=100&page={pag}"))["artifacts"]
                        arts += a
                        if len(a) < 100:
                            break
                        pag += 1
                    for a in arts:
                        z = carpeta / "a.zip"
                        z.write_bytes(subprocess.run(["gh", "api", f"repos/{GH_REPO}/actions/artifacts/{a['id']}/zip"], check=True, capture_output=True).stdout)
                        zipfile.ZipFile(z).extractall(carpeta)
                        z.unlink()
                    print(f"[máquina] bucle {plano}: {len(list(carpeta.glob('*.png')))} fotogramas bajados de Actions", flush=True)
                    del pend[et]
        if not pend:
            return
        time.sleep(20)
    raise SystemExit("los renders de Actions no terminaron en 2 horas")


def bucles(d: Path, plan: dict, donde="actions"):
    """Piezas que giran: se renderiza UNA vuelta exacta (la escena la hace cerrar) y se repite el tiempo que pida la voz.
    donde = "actions" (reparte en GitHub Actions, gratis) o "aqui" (esta máquina)."""
    env = {**os.environ, "CASA_TIEMPOS": str(d / "tiempos.json"), "MAQ_PRODUCCION": str(d)}
    sc = d / "render_bucle.py"
    sc.write_text(RENDER_BUCLE)
    hechos: dict[str, Path] = {}
    pedidos = {}
    for x in plan["bucles"]:
        b = x["_bucle"]
        clave = f"{b['escena']}::{b['plano']}"
        carpeta = d / "bucles" / b["plano"]
        carpeta.mkdir(parents=True, exist_ok=True)
        if clave in hechos:
            continue
        hechos[clave] = carpeta
        # anclas y créditos: se montan aquí sin renderizar (segundos)
        subprocess.run([sys.executable, str(sc), b["escena"], b["plano"], "0", str(carpeta)], env=env, check=True, capture_output=True)
        if len(list(carpeta.glob("*.png"))) >= b["frames"]:
            continue
        if donde == "actions":
            pedidos[_bucle_en_actions(Path(b["escena"]), b["plano"], b["frames"], carpeta, desde=b.get("desde", 1),
                                      por_trabajo=max(4, math.ceil(b["frames"] / 200)),   # Actions admite 256 trabajos por run
                                      tiempos=(d / "tiempos.json").read_text())] = (b["plano"], carpeta)
            time.sleep(3)
        else:
            r = subprocess.run([sys.executable, str(sc), b["escena"], b["plano"], str(b["frames"]), str(carpeta), str(b.get("desde", 1))], env=env)
            if r.returncode:
                raise SystemExit(f"bucle {b['plano']}: Blender falló")
    if pedidos:
        _esperar_actions(pedidos)
    for x in plan["bucles"]:
        b = x["_bucle"]
        carpeta = d / "bucles" / b["plano"]
        clip = d / "bucles" / f"{x['id']}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-framerate", str(FPS), "-start_number", str(b.get("desde", 1)),
                        "-i", str(carpeta / "%05d.png"),
                        "-t", f"{x['segundos'] + .2:.3f}", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(clip)], check=True)


def imagen(d: Path, plan: dict, donde="actions"):
    bucles(d, plan, donde)
    env = {**os.environ, "CASA_TIEMPOS": str(d / "tiempos.json"), "MAQ_PRODUCCION": str(d)}
    r = subprocess.run([sys.executable, str(GRANJA / "granja.py"), "hacer", "proyecto.json", "--blender-aqui"], cwd=d, env=env)
    if r.returncode:
        raise SystemExit(f"Nacho Farm terminó con código {r.returncode}")


# ───────────────────────── 4. audio ─────────────────────────
NOTAS = {"do": 261.63, "re": 293.66, "mi": 329.63, "fa": 349.23, "sol": 392.0, "la": 440.0, "si": 493.88}
ACORDES = {"intriga": [(0, 3, 7), (-4, 0, 3), (-2, 2, 5), (-5, -1, 2)],        # i  VI  VII  v (menor)
           "tecnico": [(0, 3, 7), (-2, 2, 5), (-4, 0, 3), (-2, 2, 5)],
           "calido": [(0, 4, 7), (-3, 0, 4), (-7, -3, 0), (-5, -1, 2)]}      # I vi IV V


def musica(salida: Path, dur: float, tono="re", tempo=84, animo="intriga", sr=48000):
    """Cama musical propia (sin licencias): pad de acordes con ataque lento + pulso de bajo + brillo, todo sintetizado."""
    import numpy as np
    f0 = NOTAS.get(tono, 293.66) / 2
    compas = 60 / tempo * 4
    n = int(dur * sr) + sr
    t = np.arange(n) / sr
    out = np.zeros(n, np.float32)
    prog = ACORDES.get(animo, ACORDES["intriga"])
    k = 0
    while k * compas < dur + 1:
        ac = prog[k % len(prog)]
        a, b = int(k * compas * sr), min(n, int((k + 1) * compas * sr) + sr // 2)
        tt = t[a:b] - t[a]
        env = np.minimum(1, tt / 1.2) * np.exp(-np.maximum(0, tt - compas) * 3)
        for s in ac:
            f = f0 * 2 ** (s / 12)
            for det in (-0.12, 0.12):                                  # dos osciladores desafinados: coro
                out[a:b] += (.06 * np.sin(2 * np.pi * f * 2 * (1 + det / 100) * tt) + .025 * np.sin(2 * np.pi * f * 4 * tt)) * env
        fb = f0 * 2 ** (ac[0] / 12) / 2
        for beat in range(4):                                          # bajo en negras
            c = a + int(beat * compas / 4 * sr)
            L = int(.5 * sr)
            if c + L < n:
                tb = np.arange(L) / sr
                out[c:c + L] += .12 * np.sin(2 * np.pi * fb * tb) * np.exp(-tb * 5)
        k += 1
    rng = np.random.default_rng(1)
    ruido = np.convolve(rng.standard_normal(n), np.ones(200) / 200, "same") * .02     # aire
    out += ruido.astype(np.float32)
    out *= np.minimum(1, t / 2) * np.minimum(1, np.maximum(0, (dur + .5 - t)) / 2.5)
    est = np.stack([out, np.roll(out, int(.011 * sr))], 1)                             # ancho estéreo
    est /= max(1e-6, np.abs(est).max()) / .5
    import wave
    with wave.open(str(salida), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((est * 32767).astype("<i2").tobytes())


AMBIENTES = {
    "interior": "anoisesrc=c=brown:a=0.3:r=48000,lowpass=f=240,volume=0.12",
    "taller": "anoisesrc=c=pink:a=0.25:r=48000,bandpass=f=300:w=400,volume=0.08",
    "calle": "anoisesrc=c=pink:a=0.3:r=48000,lowpass=f=900,volume=0.10",
}


def mezclar(d: Path, plan: dict, canal: dict) -> Path:
    linea, dur = plan["linea"], plan["dur"]
    ins, fil = [], []
    for i, l in enumerate(linea):
        w = d / "voz" / f"{l['id']}.mp3"
        ins += ["-i", str(w)]
        fil.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,"
                   f"adelay={int(l['voz'] * 1000)}:all=1[v{i}]")
    nv = len(linea)
    fil.append("".join(f"[v{i}]" for i in range(nv)) + f"amix=inputs={nv}:normalize=0:duration=longest,apad,atrim=0:{dur:.2f},asplit=2[voz][llave]")
    mus = d / "musica.wav"
    mc = canal.get("musica", {})
    musica(mus, dur, mc.get("tono", "re"), mc.get("tempo", 84), mc.get("animo", "intriga"))
    ins += ["-i", str(mus)]
    fil.append(f"[{nv}:a]aformat=channel_layouts=stereo,volume=0.55[mus0]")
    fil.append("[mus0][llave]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[mus]")     # la música baja cuando hablo
    fil.append(f"{AMBIENTES.get(canal.get('ambiente', 'interior'))},atrim=0:{dur:.2f},aformat=channel_layouts=stereo[amb]")
    sfx = []
    for k, l in enumerate(linea[1:]):                                   # transición en cada corte
        fil.append(f"anoisesrc=c=white:a=0.5:r=48000:d=0.9,highpass=f=1800,lowpass=f=9000,afade=t=in:d=0.35,afade=t=out:st=0.35:d=0.55,"
                   f"volume=0.22,adelay={max(0, int((l['t0'] - .4) * 1000))}:all=1,aformat=channel_layouts=stereo[s{k}]")
        sfx.append(f"[s{k}]")
    j = 0
    for l in linea:                                                     # «pop» al aparecer cada etiqueta o título
        for et in l.get("etiquetas", []) + ([{"desde": .15}] if l.get("titulo") else []):
            tg = l["t0"] + et.get("desde", .3)
            fil.append(f"aevalsrc='0.35*sin(2*PI*t*(900-500*t))*exp(-22*t)':s=48000:d=0.25,adelay={int(tg * 1000)}:all=1,aformat=channel_layouts=stereo[p{j}]")
            sfx.append(f"[p{j}]")
            j += 1
    fil.append("[voz]aformat=channel_layouts=stereo[vz]")
    todo = ["[vz]", "[mus]", "[amb]"] + sfx
    fil.append("".join(todo) + f"amix=inputs={len(todo)}:normalize=0:duration=first,atrim=0:{dur:.2f},loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[out]")
    sal = d / "mezcla.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fil), "-map", "[out]", "-ac", "2", str(sal)], check=True)
    return sal


# ───────────────────────── 5. montaje ─────────────────────────
def _fuentes():
    import skia
    fm = skia.FontMgr()
    for fam in ("Montserrat", "Inter", "DejaVu Sans"):
        tf = fm.matchFamilyStyle(fam, skia.FontStyle.Bold())
        if tf:
            return tf, fm.matchFamilyStyle(fam, skia.FontStyle(900, 5, skia.FontStyle.kUpright_Slant)) or tf
    return skia.Typeface("DejaVu Sans", skia.FontStyle.Bold()), skia.Typeface("DejaVu Sans", skia.FontStyle.Bold())


def _pintura(col, a=255, stroke=0, blur=0):
    import skia
    p = skia.Paint(AntiAlias=True, Color=skia.Color(int(col[1:3], 16), int(col[3:5], 16), int(col[5:7], 16), max(0, min(255, int(a)))))
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


def _suave(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _rebote(x):
    x = max(0.0, min(1.0, x))
    return 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2


class Rotulos:
    """Subtítulos palabra a palabra (la que suena en color), títulos y etiquetas con línea guía."""

    def __init__(self, canal):
        import skia
        self.skia = skia
        self.tf, self.tf9 = _fuentes()
        self.acento = canal.get("color", "#38bdf8")
        self.f_sub = skia.Font(self.tf, 50)
        self.f_et = skia.Font(self.tf, 34)
        self.f_tit = skia.Font(self.tf9, 104)

    def subtitulo(self, c, l, t):
        skia = self.skia
        pal = l["palabras"]
        if not pal or t < pal[0][0] - .15 or t > l["t1"] - .1:
            return
        # bloques de hasta 2 líneas que caben en el 80 % del ancho
        maxw = W * (1 - 2 * SEGURO) * .86
        bloques, act, lineas, ancho = [], [], [[]], 0.0
        for p in pal:
            wpx = self.f_sub.measureText(p[2] + " ")
            if ancho + wpx > maxw and lineas[-1]:
                if len(lineas) == 2:
                    bloques.append(lineas)
                    lineas, ancho = [[]], 0.0
                else:
                    lineas.append([])
                    ancho = 0.0
            lineas[-1].append(p)
            ancho += wpx
        bloques.append(lineas)
        bl = next((b for b in bloques if t <= b[-1][-1][1] + .25), bloques[-1])
        a0 = bl[0][0][0]
        alfa = 255 * _suave((t - a0 + .15) / .15) * (1 - _suave((t - (l["t1"] - .3)) / .2))
        y0 = H * (1 - SEGURO) - 40 - (len(bl) - 1) * 64
        caja_w = max(sum(self.f_sub.measureText(p[2] + " ") for p in ln) for ln in bl)
        r = skia.Rect.MakeXYWH(W / 2 - caja_w / 2 - 28, y0 - 58, caja_w + 56, len(bl) * 64 + 30)
        c.drawRoundRect(r, 22, 22, _pintura("#05070b", alfa * .62))
        for i, ln in enumerate(bl):
            lw = sum(self.f_sub.measureText(p[2] + " ") for p in ln)
            x = W / 2 - lw / 2
            y = y0 + i * 64
            for a, b, w in ln:
                dicha = a <= t
                activa = a <= t < b + .05
                col = self.acento if activa else ("#ffffff" if dicha else "#aab4c3")
                esc = 1 + .05 * _suave(1 - abs((t - a) / .12 - 1)) if activa else 1
                if esc != 1:                                   # crece desde su centro: nunca se come el espacio
                    ww = self.f_sub.measureText(w)
                    c.save()
                    c.translate(x + ww / 2, y)
                    c.scale(esc, esc)
                    c.drawString(w, -ww / 2, 0, self.f_sub, _pintura(col, alfa))
                    c.restore()
                else:
                    c.drawString(w, x, y, self.f_sub, _pintura(col, alfa))
                x += self.f_sub.measureText(w + " ")

    def titulo(self, c, l, t):
        tx = l.get("titulo")
        if not tx:
            return
        u = t - l["t0"]
        if u < 0 or t > l["t1"]:
            return
        k = _rebote(u / .45)
        alfa = 255 * _suave(u / .2) * (1 - _suave((t - l["t1"] + .4) / .3))
        tw = self.f_tit.measureText(tx)
        x, y = W / 2, H * SEGURO + 150
        c.save()
        c.translate(x, y)
        c.scale(k, k)
        c.drawString(tx, -tw / 2, 0, self.f_tit, _pintura("#000000", alfa * .8, stroke=18))
        c.drawString(tx, -tw / 2, 0, self.f_tit, _pintura("#ffffff", alfa))
        c.restore()
        # subrayado de acento que crece
        uw = tw * _suave((u - .25) / .4)
        c.drawRoundRect(self.skia.Rect.MakeXYWH(x - uw / 2, y + 26, uw, 12), 6, 6, _pintura(self.acento, alfa))

    def etiquetas(self, c, l, t, anclas: dict):
        skia = self.skia
        u = t - l["t0"]
        for i, et in enumerate(l.get("etiquetas", [])):
            pts = anclas.get(et["ancla"])
            if not pts:
                continue
            fr = int(u * FPS)
            if l["tipo"] == "bucle":
                fr %= len(pts)
            else:
                fr = min(len(pts) - 1, fr + l.get("_ancla_ini", 0))
            ax, ay, vis = pts[fr]
            if not vis:
                continue
            a = _suave((u - et.get("desde", .3)) / .35) * (1 - _suave((t - l["t1"] + .35) / .3))
            if a <= 0:
                continue
            # la caja se coloca a un lado, dentro del margen seguro, sin chocar con el subtítulo
            lado = et.get("lado") or ("izq" if ax > W / 2 else "der")
            tw = self.f_et.measureText(et["texto"])
            bx = (W * SEGURO + 30) if lado == "izq" else (W * (1 - SEGURO) - 30 - tw - 44)
            by = min(max(H * SEGURO + 40 + i * 92, ay - 30 + (i - len(l["etiquetas"]) / 2) * 30), H * .68)
            ex, ey = (bx + tw + 44, by + 26) if lado == "izq" else (bx, by + 26)
            k = _suave((u - et.get("desde", .3)) / .5)
            mx, my = ex + (ax - ex) * k, ey + (ay - ey) * k
            c.drawLine(ex, ey, mx, my, _pintura("#ffffff", 230 * a, stroke=3))
            c.drawCircle(ax, ay, 9 * a, _pintura(self.acento, 255 * a))
            c.drawCircle(ax, ay, 16 * a, _pintura(self.acento, 120 * a, stroke=3))
            r = skia.Rect.MakeXYWH(bx, by, tw + 44, 54)
            c.drawRoundRect(r, 14, 14, _pintura("#0b0f16", 215 * a))
            c.drawRoundRect(r, 14, 14, _pintura(self.acento, 255 * a, stroke=3))
            c.drawString(et["texto"], bx + 22, by + 39, self.f_et, _pintura("#ffffff", 255 * a))


def _vineta():
    import numpy as np
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
    return (1 - .28 * np.clip(r - .55, 0, 1) ** 1.6)[..., None]


def montar(t: dict, d: Path, plan: dict, canal: dict) -> Path:
    import numpy as np
    import skia
    linea, dur = plan["linea"], plan["dur"]
    fuente = d / "produccion" / t["id"] / f"{t['id']}.mp4"
    anclas = json.loads((d / "anclas.json").read_text()) if (d / "anclas.json").exists() else {}
    tiempos = json.loads((d / "tiempos.json").read_text())
    for l in linea:
        if l["tipo"] in ("vuelo", "todo", "actions") and l.get("plano"):
            l["_ancla_ini"] = 0                       # las anclas de cada plano se guardan desde su primer fotograma
    audio = mezclar(d, plan, canal)
    rot = Rotulos(canal)
    import efectos as _ef
    efectos = {**_ef.TODOS, **canal.get("efectos", {})}
    for l in linea:
        l["_color"] = canal.get("color", "#38bdf8")
    vin = _vineta()
    grano = np.random.default_rng(3).normal(0, 2.2, (8, H, W, 1)).astype(np.float32)
    salida = d / f"{t['id']}.mp4"
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(fuente), "-f", "rawvideo", "-pix_fmt", "rgba", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-i", str(audio), "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(FPS),
                            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(salida)], stdin=subprocess.PIPE)
    n = int(round(dur * FPS))
    for f in range(n):
        raw = dec.stdout.read(W * H * 4)
        if len(raw) < W * H * 4:
            break
        tt = f / FPS
        img = np.frombuffer(raw, np.uint8).reshape(H, W, 4).astype(np.float32)
        img[..., :3] = np.clip(img[..., :3] * vin + grano[f % 8], 0, 255)
        buf = img.astype(np.uint8)
        c = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType).getCanvas()
        l = next((x for x in linea if x["t0"] <= tt < x["t1"]), linea[-1])
        nom = (l.get("efecto") or {}).get("tipo", l["visual"])       # efecto pedido en el guion, o el del visual
        if nom in efectos:
            efectos[nom](c, tt - l["t0"], l["t1"] - l["t0"], l)
        rot.etiquetas(c, l, tt, anclas)
        rot.titulo(c, l, tt)
        rot.subtitulo(c, l, tt)
        for x in linea[1:]:                                   # destello blanco muy corto en cada corte
            dd = tt - x["t0"]
            if -.05 < dd < .12:
                c.drawRect(skia.Rect(0, 0, W, H), _pintura("#ffffff", 70 * (1 - abs(dd) / .12)))
        if tt < .35:
            c.drawRect(skia.Rect(0, 0, W, H), _pintura("#000000", 255 * (1 - tt / .35)))
        if tt > dur - .6:
            c.drawRect(skia.Rect(0, 0, W, H), _pintura("#000000", 255 * min(1, (tt - dur + .6) / .6)))
        enc.stdin.write(buf.tobytes())
    enc.stdin.close()
    enc.wait()
    dec.wait()
    del tiempos
    return salida


# ───────────────────────── 6. miniatura y publicación ─────────────────────────
def miniatura(t: dict, d: Path, plan: dict, canal: dict, video: Path) -> Path:
    import numpy as np
    import skia
    l = next((x for x in plan["linea"] if x.get("miniatura")), plan["linea"][0])
    tm = (l["t0"] + l["t1"]) / 2
    png = d / "mini_base.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{tm:.2f}", "-i", str(d / "produccion" / t["id"] / f"{t['id']}.mp4"),
                    "-frames:v", "1", "-vf", "scale=1280:720,eq=contrast=1.12:saturation=1.25", str(png)], check=True)
    im = skia.Image.open(str(png))
    s = skia.Surface(1280, 720)
    c = s.getCanvas()
    c.drawImage(im, 0, 0)
    c.drawRect(skia.Rect(0, 0, 640, 720), skia.Paint(Shader=skia.GradientShader.MakeLinear(
        [(0, 0), (700, 0)], [skia.Color(0, 0, 0, 200), skia.Color(0, 0, 0, 0)])))
    mt = t.get("miniatura", {"texto": t["titulo"].upper()})
    tf, tf9 = _fuentes()
    lineas = mt["texto"].split("|")
    tam = 118 if max(len(x) for x in lineas) <= 10 else 92
    f = skia.Font(tf9, tam)
    y = 110 + (3 - len(lineas)) * 50
    for i, ln in enumerate(lineas):
        col = canal.get("color_miniatura", "#ffd400") if i == mt.get("resalta", len(lineas) - 1) else "#ffffff"
        c.drawString(ln, 54, y + tam, f, _pintura("#000000", 255, stroke=22))
        c.drawString(ln, 54, y + tam, f, _pintura(col))
        y += tam * 1.05
    if mt.get("sello"):
        ft = skia.Font(tf, 40)
        w = ft.measureText(mt["sello"]) + 40
        r = skia.Rect.MakeXYWH(1280 - w - 40, 40, w, 64)
        c.drawRoundRect(r, 12, 12, _pintura(canal.get("color", "#38bdf8")))
        c.drawString(mt["sello"], 1280 - w - 20, 86, ft, _pintura("#000000"))
    out = d / "miniatura.png"
    s.makeImageSnapshot().save(str(out), skia.kPNG)
    del np
    return out


def publicacion(t: dict, d: Path, plan: dict, canal: dict):
    caps, txt = [], []
    for l in plan["linea"]:
        if l.get("capitulo") or not caps:
            s = int(l["t0"])
            caps.append(f"{s // 60}:{s % 60:02d} {l.get('capitulo', 'Intro')}")
    cred = json.loads((d / "creditos.json").read_text()) if (d / "creditos.json").exists() else {}
    txt.append(f"# {t['titulo']}\n")
    txt.append("## Descripción\n" + t.get("descripcion", plan["linea"][0]["sub"]) + "\n")
    if len(caps) > 1:
        txt.append("## Capítulos\n" + "\n".join(caps) + "\n")
    txt.append("## Fuentes\n" + "\n".join(f"- {x}" for x in t.get("fuentes", [])) + "\n")
    if cred:
        txt.append("## Recursos 3D (CC0, Poly Haven)\n" + ", ".join(sorted(cred)) + "\n")
    if t.get("etiquetas_yt"):
        txt.append("## Etiquetas\n" + ", ".join(t["etiquetas_yt"]) + "\n")
    (d / "publicacion.md").write_text("\n".join(txt))


# ───────────────────────── 7. QA ─────────────────────────
def qa(t: dict, d: Path, salida: Path, plan: dict) -> bool:
    info = json.loads(sh("ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration",
                         "-of", "json", str(salida)))
    v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    fallos = []
    if (v["width"], v["height"]) != (W, H):
        fallos.append("resolución")
    if v["r_frame_rate"] != f"{FPS}/1":
        fallos.append("fps")
    if v["codec_name"] != "h264":
        fallos.append("códec")
    if not any(s["codec_type"] == "audio" for s in info["streams"]):
        fallos.append("sin audio")
    if abs(float(info["format"]["duration"]) - plan["dur"]) > .5:
        fallos.append("duración")
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", subprocess.run(["ffmpeg", "-nostats", "-i", str(salida), "-af", "ebur128", "-f", "null", "-"],
                                                             capture_output=True, text=True).stderr)
    if lufs and abs(float(lufs[-1]) + 14) > 1.5:
        fallos.append(f"volumen {lufs[-1]} LUFS")
    for e in t["escenas"]:                                        # nada de emojis ni monedas mezcladas
        s = e.get("sub", e["texto"])
        if re.search(r"[\U0001F300-\U0001FAFF]", s):
            fallos.append(f"emoji en {e['id']}")
    todo = " ".join(e.get("sub", "") + json.dumps(e.get("datos", {}), ensure_ascii=False) for e in t["escenas"])
    if ("€" in todo or "euro" in todo.lower()) and ("$" in todo or "dólar" in todo.lower()):
        fallos.append("monedas mezcladas")
    q = d / "qa"
    q.mkdir(exist_ok=True)
    for l in plan["linea"]:
        for k, fr in (("a", .3), ("b", .75)):
            tm = l["t0"] + (l["t1"] - l["t0"]) * fr
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{tm:.2f}", "-i", str(salida), "-frames:v", "1", "-vf",
                            "scale=960:-1,drawbox=x=iw*0.05:y=ih*0.05:w=iw*0.9:h=ih*0.9:color=red@0.6:t=2", str(q / f"{l['id']}{k}.png")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-pattern_type", "glob", "-i", str(q / "*.png"), "-vf", "scale=480:-1,tile=4x4",
                    "-frames:v", "1", str(d / "qa_hoja.png")])
    print("QA: OK" if not fallos else "QA: FAIL " + ", ".join(fallos), flush=True)
    return not fallos


# ───────────────────────── todo ─────────────────────────
def ejecutar(canal: dict, argv=None):
    argv = argv or sys.argv[1:]
    ruta = Path(argv[0]).resolve()
    t = json.loads(ruta.read_text(encoding="utf-8"))
    d = canal["raiz"] / "produccion" / t["id"]
    d.mkdir(parents=True, exist_ok=True)
    voz(t, d, canal)
    plan = planificar(t, d, canal)
    if "--solo-montaje" not in argv:
        imagen(d, plan, "aqui" if "--bucles-aqui" in argv else "actions")
    salida = montar(t, d, plan, canal)
    ok = qa(t, d, salida, plan)
    miniatura(t, d, plan, canal, salida)
    publicacion(t, d, plan, canal)
    print(f"[máquina] {salida}\n[máquina] {d / 'miniatura.png'}\n[máquina] {d / 'publicacion.md'}", flush=True)
    return ok
