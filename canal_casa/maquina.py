#!/usr/bin/env python3
"""Máquina del canal «Tu casa en España, explicada»: de un guion (temas/<id>.json) a un MP4 listo para revisar.

  python canal_casa/maquina.py canal_casa/temas/<id>.json            # todo: voz, 3D (Nacho Farm), montaje y QA
  python canal_casa/maquina.py canal_casa/temas/<id>.json --solo-montaje

Pasos:
 1. Voz: edge-tts (Álvaro) por escena. Aquí el proxy no deja conectar, así que se lanza el workflow «tts_lineas.yml»
    de GitHub Actions y se descarga el artifact. Si la voz ya está en produccion/<id>/voz, se reutiliza.
 2. Tiempos: cada escena dura lo que su frase + una pausa.
 3. Imagen: cada «visual» del guion se traduce a una escena de Nacho Farm (Blender en vuelo o tarjeta web).
 4. Montaje: subtítulos, ondas de sonido y efectos encima; voz + ambiente a -14 LUFS; H.264 1920x1080 30 fps.
 5. QA: examen de la granja + ffprobe + fotogramas en produccion/<id>/qa/ para revisarlos a ojo."""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
REPO = RAIZ.parent
GRANJA = REPO / "nacho_farm"
PAUSA = .45
FPS = 30
GH_REPO = "leadflowautomatizacion-eng/dev-al-grano-engine"

# visual del guion → (archivo de escena, plano). Los planos de un mismo archivo comparten escena abierta.
VISUALES = {
    "fachada": ("escenas/edificio.py", "fachada"),
    "seccion": ("escenas/seccion.py", "seccion"),
    "enchufe": ("escenas/tabique.py", "enchufe"),
    "ondas": ("escenas/tabique.py", "ondas"),
    "cifra": ("escenas/cifra.html", None),
}


def sh(*a, **k):
    return subprocess.run(a, check=True, text=True, capture_output=True, **k).stdout


def voz(t: dict, d: Path):
    vd = d / "voz"
    if all((vd / f"{e['id']}.mp3").exists() for e in t["escenas"]):
        return
    vd.mkdir(parents=True, exist_ok=True)
    lineas = REPO / "canal_casa" / "lineas" / f"{t['id']}.json"
    lineas.write_text(json.dumps([{"id": e["id"], "voz": t["voz"], "rate": t.get("rate", "+0%"), "texto": e["texto"]}
                                  for e in t["escenas"]], ensure_ascii=False, indent=1))
    rel = lineas.relative_to(REPO).as_posix()
    print(f"[máquina] voz: sube {rel} a main y lanza el workflow de edge-tts", flush=True)
    subprocess.run(["git", "-C", str(REPO), "add", rel], check=True)
    if subprocess.run(["git", "-C", str(REPO), "diff", "--cached", "--quiet"]).returncode:
        subprocess.run(["git", "-C", str(REPO), "commit", "-qm", f"Voz: líneas de {t['id']}"], check=True)
        subprocess.run(["git", "-C", str(REPO), "push", "-q", "origin", "HEAD:main"], check=True)
    antes = json.loads(sh("gh", "api", f"repos/{GH_REPO}/actions/workflows/tts_lineas.yml/runs?per_page=1"))["workflow_runs"]
    ultimo = antes[0]["id"] if antes else 0
    sh("gh", "api", "-X", "POST", f"repos/{GH_REPO}/actions/workflows/tts_lineas.yml/dispatches", "-f", "ref=main", "-f", f"inputs[lineas]={rel}")
    for _ in range(120):
        time.sleep(10)
        r = json.loads(sh("gh", "api", f"repos/{GH_REPO}/actions/workflows/tts_lineas.yml/runs?per_page=1"))["workflow_runs"]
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


def duracion(f: Path) -> float:
    return float(sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)))


def planificar(t: dict, d: Path) -> dict:
    tiempos, esc, t0, linea = {}, [], 0.0, []
    por_archivo: dict[str, int] = {}
    for e in t["escenas"]:
        dv = duracion(d / "voz" / f"{e['id']}.mp3")
        n = round((dv + PAUSA) * FPS)
        arch, plano = VISUALES[e["visual"]]
        if plano:
            tiempos[plano] = n
            ini = por_archivo.get(arch, 0) + 1
            por_archivo[arch] = ini + n - 1
            esc.append({"id": e["id"], "motor": "blender", "modo": "vuelo", "archivo": f"../../{arch}", "desde": ini, "hasta": ini + n - 1})
        else:
            esc.append({"id": e["id"], "motor": "web", "archivo": f"../../{arch}", "segundos": n / FPS, "datos": e.get("datos", {})})
        linea.append({"id": e["id"], "t0": t0, "t1": t0 + n / FPS, "voz": t0 + .12, "sub": e.get("sub", e["texto"]), "visual": e["visual"]})
        t0 += n / FPS
    (d / "tiempos.json").write_text(json.dumps(tiempos))
    proyecto = {"id": t["id"], "fps": FPS, "ancho": 1920, "alto": 1080, "kbps": 20000, "escenas": esc}
    (d / "proyecto.json").write_text(json.dumps(proyecto, ensure_ascii=False, indent=1))
    (d / "linea.json").write_text(json.dumps(linea, ensure_ascii=False, indent=1))
    return {"linea": linea, "dur": t0}


def imagen(d: Path):
    env = {**os.environ, "CASA_TIEMPOS": str(d / "tiempos.json")}
    r = subprocess.run([sys.executable, str(GRANJA / "granja.py"), "hacer", "proyecto.json", "--blender-aqui"], cwd=d, env=env)
    if r.returncode not in (0,):
        raise SystemExit(f"Nacho Farm terminó con código {r.returncode}")


def montar(t: dict, d: Path, plan: dict) -> Path:
    import numpy as np
    import skia
    sys.path.insert(0, str(REPO / "stickman"))
    from motor import P, Subs, mezclar, W, H
    linea, dur = plan["linea"], plan["dur"]
    fuente = d / "produccion" / t["id"] / f"{t['id']}.mp4"
    subs = Subs()
    for l in linea:
        subs.add(l["voz"], l["t1"] - .15, l["sub"])
    wavs = []
    for l in linea:
        w = d / "voz" / f"{l['id']}.wav"
        if not w.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(d / "voz" / f"{l['id']}.mp3"), "-ar", "48000", str(w)], check=True)
        wavs.append((str(w), l["voz"]))
    audio = d / "mezcla.wav"
    mezclar(str(audio), wavs, dur, ambiente="interior", golpes=[(l["t0"] - .25, "silbido") for l in linea[1:]])
    ondas = [l for l in linea if l["visual"] == "ondas"]
    salida = d / f"{t['id']}.mp4"
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(fuente), "-f", "rawvideo", "-pix_fmt", "rgba", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-i", str(audio), "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(salida)], stdin=subprocess.PIPE)
    n = int(round(dur * FPS))
    for f in range(n):
        raw = dec.stdout.read(W * H * 4)
        if len(raw) < W * H * 4:
            break
        buf = np.frombuffer(raw, np.uint8).reshape(H, W, 4).copy()
        c = skia.Surface(buf, colorType=skia.kRGBA_8888_ColorType).getCanvas()
        tt = f / FPS
        for o in ondas:                                  # ondas de sonido: cruzan por el enchufe, el resto del tabique frena
            if o["t0"] <= tt < o["t1"]:
                u = tt - o["t0"]
                for k in range(7):
                    r = (u * 380 - k * 120)
                    if r <= 0:
                        continue
                    a = max(0.0, 1 - r / 1500)
                    for ang in range(-60, 61, 3):
                        x0 = 260 + r * math.cos(math.radians(ang))
                        y0 = 560 + r * math.sin(math.radians(ang))
                        paso = abs(y0 - 560) < 95            # altura de la caja del enchufe
                        if x0 > 800 and not paso:
                            continue
                        aa = a * (1.0 if paso else .55)
                        c.drawCircle(x0, y0, 5 if paso else 3.5, P("#5fd1ff" if paso else "#ffb45a", int(220 * aa), blur=2))
                c.drawString("RUIDO", 120, 470, skia.Font(None, 44), P("#ffb45a", int(255 * min(1, u * 2))))
        subs.draw(c, tt)
        if tt < .5:
            c.drawRect(skia.Rect(0, 0, W, H), P("#000000", int(255 * (1 - tt / .5))))
        if tt > dur - .6:
            c.drawRect(skia.Rect(0, 0, W, H), P("#000000", int(255 * min(1, (tt - dur + .6) / .6))))
        enc.stdin.write(buf.tobytes())
    enc.stdin.close()
    enc.wait()
    dec.wait()
    return salida


def qa(t: dict, d: Path, salida: Path, plan: dict) -> bool:
    info = json.loads(sh("ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration", "-of", "json", str(salida)))
    v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    a = any(s["codec_type"] == "audio" for s in info["streams"])
    fallos = []
    if (v["width"], v["height"]) != (1920, 1080):
        fallos.append("resolución")
    if v["r_frame_rate"] != "30/1":
        fallos.append("fps")
    if not a:
        fallos.append("sin audio")
    if abs(float(info["format"]["duration"]) - plan["dur"]) > .5:
        fallos.append("duración")
    q = d / "qa"
    q.mkdir(exist_ok=True)
    for l in plan["linea"]:
        tm = (l["t0"] + l["t1"]) / 2
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{tm:.2f}", "-i", str(salida), "-frames:v", "1", "-vf", "scale=640:-1", str(q / f"{l['id']}.png")], check=True)
    print("QA: OK" if not fallos else "QA: FAIL " + ", ".join(fallos), flush=True)
    return not fallos


def main():
    ruta = Path(sys.argv[1]).resolve()
    t = json.loads(ruta.read_text(encoding="utf-8"))
    d = RAIZ / "produccion" / t["id"]
    d.mkdir(parents=True, exist_ok=True)
    voz(t, d)
    plan = planificar(t, d)
    if "--solo-montaje" not in sys.argv:
        imagen(d)
    salida = montar(t, d, plan)
    ok = qa(t, d, salida, plan)
    print(f"[máquina] {salida}", flush=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
