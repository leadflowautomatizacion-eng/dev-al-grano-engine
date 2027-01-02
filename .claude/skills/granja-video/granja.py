#!/usr/bin/env python3
"""Granja propia de vídeo. Cada escena usa el motor más barato que la hace bien; todo se reparte, se retoma y se revisa.

  python granja.py plan    proyecto.json        # cuántas imágenes reales, cuánto tarda y cuánto cuesta. No gasta nada
  python granja.py hacer   proyecto.json        # produce el vídeo. Si se corta, repite: sigue donde iba
  python granja.py revisar proyecto.json        # examen del resultado

Motores: blender (vuelo | todo), guion (tu propio script de Blender en Python, sin tocarlo), web (HTML, Three.js, mapas, gráficos, textos), imagen, video."""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
TANDA = 90                                   # fotogramas por trozo: si se corta, solo se pierde uno
GPU_HORA = {"T4": .54, "L4": .74, "A10": .99, "L40S": 1.99}      # modal.com/pricing, ene-2027; aparte van CPU y memoria
RESTO_HORA = .32                             # 4 núcleos (0,0473 $/h cada uno) + 16 GiB


def leer(ruta: Path) -> dict:
    p = json.loads(ruta.read_text(encoding="utf-8"))
    p.setdefault("fps", 30)
    p.setdefault("ancho", 1920)
    p.setdefault("alto", 1080)
    p.setdefault("kbps", 80000)
    p["_base"], p["_dir"] = ruta.resolve().parent, Path.cwd() / "produccion" / p["id"]
    vistos = set()
    if any(not str(e["id"]).replace("_", "").replace("-", "").isalnum() for e in p["escenas"]):
        raise SystemExit("Los id de escena, solo con letras, números, - y _")
    for e in p["escenas"]:
        if e["id"] in vistos:
            raise SystemExit(f"Escena repetida: {e['id']}")
        vistos.add(e["id"])
        if e["motor"] not in MOTORES:
            raise SystemExit(f"{e['id']}: motor «{e['motor']}» desconocido. Hay: {', '.join(MOTORES)}")
        if not (p["_base"] / e["archivo"]).exists():
            raise SystemExit(f"{e['id']}: no existe {e['archivo']}")
        if e["motor"] == "guion":              # desde/hasta/cada, en la numeración del guion, que va a «fps» imágenes por segundo
            e.setdefault("cada", e["fps"])
            e.setdefault("extra", 0)
            e["n"] = round((e["hasta"] - e["desde"]) / e["fps"] * p["fps"]) + 1
        elif e["motor"] == "blender":
            e.setdefault("modo", "vuelo")
            e["n"] = e["hasta"] - e["desde"] + 1
        else:
            e["n"] = round(e["segundos"] * p["fps"])
    return p


# ------------------------------------------------------------------ motores: dan el fotograma i (0…n-1) en BGR

class Web:
    """Página HTML con window.pintar(segundo, datos). Nada de animaciones sueltas: el reloj lo lleva la granja."""
    def __init__(self, p, e):
        from playwright.sync_api import sync_playwright
        self.p, self.e, self.pw = p, e, sync_playwright().start()
        o = {"args": ["--allow-file-access-from-files", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]}
        otro = next((x for x in ("/opt/pw-browsers/chromium", "/usr/bin/chromium", "/usr/bin/google-chrome") if Path(x).exists()), None)
        try:
            self.b = self.pw.chromium.launch(**o)
        except Exception:  # noqa: BLE001      # Playwright y navegador de versiones distintas
            if not otro:
                raise RuntimeError(f"{e['id']}: no hay navegador. Instálalo con «playwright install chromium»") from None
            self.b = self.pw.chromium.launch(executable_path=otro, **o)
        self.g = self.b.new_page(viewport={"width": p["ancho"], "height": p["alto"]})
        fallos = []
        self.g.on("pageerror", lambda x: fallos.append(str(x)))
        self.g.goto((p["_base"] / e["archivo"]).resolve().as_uri())
        self.g.wait_for_function("typeof window.pintar==='function'", timeout=20000)
        self.g.evaluate("()=>document.fonts.ready")
        if fallos:
            raise RuntimeError(f"{e['id']}: {fallos[0]}")

    def __call__(self, i):
        self.g.evaluate("([t,d,x])=>window.pintar(t,d,x)", [i / self.p["fps"], self.e["n"] / self.p["fps"], self.e.get("datos") or {}])
        return cv2.imdecode(np.frombuffer(self.g.screenshot(type="jpeg", quality=97), np.uint8), 1)

    def fin(self):
        self.b.close()
        self.pw.stop()


class Imagen:
    """Foto o render fijo con movimiento de cámara suave. "de" y "a": [zoom, centro x, centro y]."""
    def __init__(self, p, e):
        self.im, self.p, self.e = cv2.imread(str(p["_base"] / e["archivo"])), p, e
        if self.im is None:
            raise RuntimeError(f"{e['id']}: imagen ilegible")

    def __call__(self, i):
        W, H, (h, w) = self.p["ancho"], self.p["alto"], self.im.shape[:2]
        t = i / max(1, self.e["n"] - 1)
        t = t * t * (3 - 2 * t)
        z, cx, cy = ((1 - t) * np.array(self.e.get("de", [1, .5, .5])) + t * np.array(self.e.get("a", [1.12, .5, .5])))
        s = max(W / w, H / h) * max(1, z)
        mx, my = W / 2 / s, H / 2 / s
        x, y = np.clip(cx * w, mx, w - mx), np.clip(cy * h, my, h - my)
        M = np.float32([[s, 0, W / 2 - x * s], [0, s, H / 2 - y * s]])
        src, k = self.im, 1
        while s * k < .55:                     # reducir mucho de golpe da parpadeo
            src, k = cv2.pyrDown(src), k * 2
        M[:, :2] *= k
        return cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

    def fin(self):
        pass


class Video:
    """Clip ya hecho (cámara, pantalla o IA): lo ajusta a tamaño, fps y duración. Nunca congela el final en silencio."""
    def __init__(self, p, e):
        self.p, self.e, self.q, self.i = p, e, None, None

    def __call__(self, i):
        W, H = self.p["ancho"], self.p["alto"]
        if self.i != i:
            self.fin()
            t = self.e.get("desde", 0) + i / self.p["fps"]
            self.q = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{t:.4f}", "-i", str(self.p["_base"] / self.e["archivo"]), "-an", "-vf",
                                       f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps={self.p['fps']}",
                                       "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
            self.i = i
        d = self.q.stdout.read(W * H * 3)
        if len(d) < W * H * 3:
            raise RuntimeError(f"{self.e['id']}: el clip dura menos de lo pedido (se acaba en el fotograma {i} de {self.e['n']})")
        self.i += 1
        return np.frombuffer(d, np.uint8).reshape(H, W, 3)

    def fin(self):
        if self.q:
            self.q.kill()
            self.q.wait()


class Blender:
    def __init__(self, p, e):
        from vuelo import Vuelo
        self.v, self.e = Vuelo(carpeta(p, e)), e

    def __call__(self, i):
        im, h = self.v.fotograma(self.e["desde"] + i)
        if im is None:
            raise RuntimeError(f"{self.e['id']}: falta la imagen {self.e['desde'] + i}")
        return im

    def fin(self):
        pass


class Guion:
    """Vuelo entre las imágenes reales que dejó un script propio. La cámara de en medio sale de una curva por las reales."""
    def __init__(self, p, e):
        from vuelo import camaras_entre
        self.b = Blender(p, e)
        self.t = [e["desde"] + i / p["fps"] * e["fps"] for i in range(e["n"])]
        d = carpeta(p, e)
        self.b.v.cams.update(camaras_entre([json.loads((d / f"{k:06d}.json").read_text()) for k in self.b.v.claves], self.t))

    def __call__(self, i):
        t = self.t[i]
        im, _ = self.b.v.fotograma(round(t) if abs(t - round(t)) < 1e-6 else t)
        if im is None:
            raise RuntimeError(f"{self.b.e['id']}: falta la imagen {t}")
        return im

    def fin(self):
        pass


MOTORES = {"blender": Blender, "guion": Guion, "web": Web, "imagen": Imagen, "video": Video}


def carpeta(p, e) -> Path:
    return p["_dir"] / e["id"]


def huella(p, e) -> str:
    """Si cambia la escena o su archivo, los trozos viejos no valen."""
    import hashlib
    h = hashlib.sha1(json.dumps([{k: v for k, v in e.items()}, p["fps"], p["ancho"], p["alto"], p["kbps"]], sort_keys=True).encode())
    a = p["_base"] / e["archivo"]
    h.update(f"{a.stat().st_size}{a.stat().st_mtime_ns}".encode())
    if e["motor"] == "guion" and (carpeta(p, e) / "plan.json").exists():
        h.update((carpeta(p, e) / "plan.json").read_bytes())
    return h.hexdigest()[:10]


def codificador(p, destino: Path, hilos: int):
    k = p["kbps"]
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{p['ancho']}x{p['alto']}", "-r", str(p["fps"]), "-i", "-",
                             "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx265", "-preset", "ultrafast" if k >= 40000 else "medium", "-b:v", f"{k}k", "-maxrate", f"{k}k", "-bufsize", f"{k}k",
                             "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-tag:v", "hvc1",
                             "-x265-params", f"log-level=error:pools={hilos}:keyint={p['fps'] * 2}:open-gop=0:repeat-headers=1", "-f", "mp4", str(destino)], stdin=subprocess.PIPE)


def trozo(ruta: str, k: int, a: int, b: int, hilos: int) -> tuple[str, int, float]:
    cv2.setNumThreads(hilos)
    p = leer(Path(ruta))
    e = p["escenas"][k]
    d = carpeta(p, e) / f"{huella(p, e)}_{a:06d}_{b:06d}.mp4"
    if d.exists():
        return e["id"], 0, 0.
    d.parent.mkdir(parents=True, exist_ok=True)
    t, tmp, m = time.time(), d.with_suffix(".parcial"), MOTORES[e["motor"]](p, e)
    q = codificador(p, tmp, hilos)
    try:
        for i in range(a, b):
            im = m(i)
            if im.shape[:2] != (p["alto"], p["ancho"]):
                raise RuntimeError(f"{e['id']}: fotograma de {im.shape[1]}x{im.shape[0]}")
            q.stdin.write(im.tobytes())
        q.stdin.close()
        if q.wait():
            raise RuntimeError(f"{e['id']}: FFmpeg ha fallado")
    finally:
        m.fin()
        if q.poll() is None:
            q.kill()
    tmp.rename(d)
    return e["id"], b - a, time.time() - t


def trozos(e) -> list[tuple[int, int]]:
    return [(a, min(a + TANDA, e["n"])) for a in range(0, e["n"], TANDA)]


def falta_blender(p, e) -> bool:
    f = carpeta(p, e) / "plan.json"
    if not f.exists():
        return True
    d = json.loads(f.read_text())
    if d["rango"] != [e["desde"], e["hasta"]] or d["todo"] != (e["modo"] == "todo"):
        return True
    return any(not (carpeta(p, e) / f"{k:06d}.png").exists() for k in d["claves"])


def ordenes_blender(p, es, base: str, salida: str) -> list[list[str]]:
    """Una orden por archivo: la escena se abre una vez y salen todos sus planos."""
    g = {}
    for e in es:
        g.setdefault((e["archivo"], e.get("hueco", .004)), []).append(e)
    return [[f"{base}/{a}", salida, "--ancho", str(p["ancho"]), "--alto", str(p["alto"]), "--hueco", str(h), "--planos",
             ",".join(f"{e['id']}:{e['desde']}:{e['hasta']}" + (":todo" if e["modo"] == "todo" else "") for e in l)] for (a, h), l in g.items()]


def claves_guion(e) -> list[int]:
    return sorted({*range(e["desde"], e["hasta"] + 1, e["cada"]), e["hasta"]})


def intercambio(p) -> bool:
    """Una ciudad grande pasa de 14 GB. Si se ha quedado sin memoria y se puede, añade 12 GB en disco."""
    import shutil
    if os.geteuid() or len(Path("/proc/swaps").read_text().splitlines()) > 1 or shutil.disk_usage(p["_dir"]).free < 25e9:
        return False
    f = p["_dir"] / "intercambio.bin"
    o = f"dd if=/dev/zero of='{f}' bs=1M count=12288 && chmod 600 '{f}' && mkswap '{f}' && swapon '{f}'"
    if subprocess.run(["sh", "-c", o], capture_output=True).returncode:
        f.unlink(missing_ok=True)
        return False
    print("[granja] sin memoria: añado 12 GB en disco y sigo", flush=True)
    return True


def hacer_guion(p, e) -> bool:
    """Lanza el script del usuario con la lista de imágenes que faltan. Si se queda sin memoria, sigue; luego añade imágenes donde más cambia."""
    from vuelo import Vuelo, cambio
    d = carpeta(p, e)
    d.mkdir(parents=True, exist_ok=True)
    claves, reg = claves_guion(e), d / "registro.txt"
    hecha = lambda f: (d / f"{f:06d}.png").exists() and (d / f"{f:06d}.json").exists()  # noqa: E731
    i = len(claves) // 2                       # examen a un tercio entre dos reales del centro: ni pegado a una ni donde irá una extra
    ex = claves[i - 1] + (claves[i] - claves[i - 1] + 1) // 3 if i else None
    ex = ex if ex not in claves else None
    previos = json.loads((d / "plan.json").read_text())["claves"] if (d / "plan.json").exists() else []
    claves = sorted({*claves, *[k for k in previos if e["desde"] <= k <= e["hasta"]]})
    for vuelta in range(2 if e["extra"] else 1):
        if vuelta:                             # dónde se ve nacer o caer más cosas entre dos imágenes
            (d / "camaras.json").write_text(json.dumps([json.loads((d / f"{k:06d}.json").read_text()) for k in claves]))
            w = Vuelo(d)
            nuevas = max(0, e["extra"] - (len(claves) - len(claves_guion(e))))
            m = sorted(((cambio(w, a, b), (a + b) // 2) for a, b in zip(claves, claves[1:]) if b - a > 1), reverse=True)[:nuevas]
            print(f"[granja] {e['id']}: {len(m)} imágenes más donde más crece", flush=True)
            claves = sorted({*claves, *[f for _, f in m]})
        while True:
            faltan = [f for f in sorted({*claves, *([ex] if ex else [])}) if not hecha(f)]
            if not faltan:
                break
            print(f"[granja] {e['id']}: faltan {len(faltan)} imágenes reales", flush=True)
            tmp = d / "guion"                  # donde escribe el script; lo que vale es la copia de la granja
            tmp.mkdir(exist_ok=True)
            o = [sys.executable, str(AQUI / "motor_guion.py"), str(d), "--carpeta", str((p["_base"] / e["archivo"]).resolve().parent), "--textura", str(e.get("textura", 512)), "--tam", f"{p['ancho']}x{p['alto']}"]
            for k, v in {**e.get("env", {}), e.get("lista", "F"): ",".join(map(str, faltan))}.items():
                o += ["--env", f"{k}={v}"]
            with reg.open("a") as sal:
                fin = subprocess.run([*o, "--", *[x.replace("{salida}", str(tmp.resolve())) for x in e["orden"]]], stdout=sal, stderr=sal).returncode
            if fin in (-9, 137, 247) and intercambio(p):
                continue
            if all(not hecha(f) for f in faltan):
                print(f"{e['id']}: el guion no ha dado ninguna imagen nueva. Mira {reg}:\n" + reg.read_text()[-1200:], file=sys.stderr)
                return False
        (d / "plan.json").write_text(json.dumps({"rango": [e["desde"], e["hasta"]], "claves": claves, "examen": [ex] if ex and ex not in claves else [], "todo": False}))
        (d / "camaras.json").write_text(json.dumps([json.loads((d / f"{k:06d}.json").read_text()) for k in sorted({*claves, *([ex] if ex else [])})]))
    return True


def hacer(ruta: Path, a) -> int:
    p = leer(ruta)
    p["_dir"].mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    pend = [e for e in p["escenas"] if e["motor"] == "blender" and falta_blender(p, e)]
    if pend and not a.blender_aqui:
        print("Faltan los renders de Blender de: " + ", ".join(e["id"] for e in pend) + "\nLánzalos en la GPU de Modal (ver SKILL.md) o usa --blender-aqui, que va lento con CPU.", file=sys.stderr)
        return 3
    for o in ordenes_blender(p, pend, str(p["_base"]), str(p["_dir"])):
        print(f"[granja] Blender: {o[-1]}", flush=True)
        hechas = -1
        while True:
            r = subprocess.run([sys.executable, str(AQUI / "motor_blender.py"), *o], capture_output=True, text=True)
            n = len(list(p["_dir"].glob("*/??????.png")))
            if r.returncode != -9 or n <= hechas:      # -9: sin memoria. Si avanzó, se reanuda solo
                break
            hechas = n
            print(f"[granja] sin memoria con {n} imágenes hechas: sigo donde iba", flush=True)
        if r.returncode:
            print(r.stdout[-800:], r.stderr[-1500:], file=sys.stderr)
            return 1
    for e in p["escenas"]:
        if e["motor"] == "guion" and not hacer_guion(p, e):
            return 1
    n = a.obreros or max(1, (os.cpu_count() or 2))
    cola = [(k, x, y) for k, e in enumerate(p["escenas"]) for x, y in trozos(e)]
    print(f"[granja] {len(cola)} trozos, {sum(e['n'] for e in p['escenas'])} fotogramas, {n} obreros", flush=True)
    malos, hechos = [], 0
    with ProcessPoolExecutor(n, mp_context=get_context("spawn")) as ex:      # con fork, OpenCV se bloquea si ya se usó antes
        fs = {ex.submit(trozo, str(ruta), *c, max(1, (os.cpu_count() or 2) // n)): c for c in cola}
        for f in as_completed(fs):
            try:
                i, m, s = f.result()
                hechos += 1
                if m:
                    print(f"[granja] {hechos}/{len(cola)} {i}: {m} fotogramas en {s:.0f} s", flush=True)
            except Exception as x:  # noqa: BLE001
                malos.append(str(x))
    if malos:
        print("No se entrega. " + " · ".join(dict.fromkeys(malos)), file=sys.stderr)
        return 1
    montar(p)
    print(f"[granja] vídeo listo en {time.time() - t0:.0f} s → {p['_dir'] / (p['id'] + '.mp4')}", flush=True)
    return revisar(p)


def montar(p):
    lista = p["_dir"] / "lista.txt"
    lista.write_text("".join(f"file '{carpeta(p, e) / f'{huella(p, e)}_{a:06d}_{b:06d}.mp4'}'\n" for e in p["escenas"] for a, b in trozos(e)))
    fin = p["_dir"] / f"{p['id']}.mp4"
    o = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista)]
    if p.get("audio"):
        o += ["-i", str(p["_base"] / p["audio"]), "-map", "0:v", "-map", "1:a", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,apad", "-ar", "48000", "-c:a", "aac", "-b:a", "320k", "-shortest"]
    subprocess.run([*o, "-c:v", "copy", "-tag:v", "hvc1", "-movflags", "+faststart", str(fin)], check=True)


def revisar(p) -> int:
    """Examen: duración, tamaño, códec, sonido, negros y, en cada vuelo, lo calculado frente a un render real."""
    from vuelo import Vuelo, parecido, peor_zona
    fin, mal, av = p["_dir"] / f"{p['id']}.mp4", [], []
    d = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_streams", "-show_format", "-of", "json", str(fin)], capture_output=True, text=True).stdout or "{}")
    v = next((s for s in d.get("streams", []) if s["codec_type"] == "video"), None)
    n = sum(e["n"] for e in p["escenas"])
    if not v:
        mal.append("no hay vídeo")
    else:
        if (v["width"], v["height"], v["codec_name"]) != (p["ancho"], p["alto"], "hevc"):
            mal.append(f"formato {v['codec_name']} {v['width']}x{v['height']}")
        if int(v["nb_read_packets"]) != n:
            mal.append(f"{v['nb_read_packets']} fotogramas en vez de {n}")
    au = any(s["codec_type"] == "audio" for s in d.get("streams", []))
    if p.get("audio") and not au:
        mal.append("falta el audio")
    if not p.get("audio"):
        av.append("vídeo sin audio: el proyecto no trae pista")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(fin), "-vf", "scale=320:-2,blackdetect=d=0.3:pix_th=0.06", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    mal += [f"negro en {x.split('black_start:')[1].split()[0]} s" for x in r.splitlines() if "black_start:" in x]
    ex = p["_dir"] / "examen"
    ex.mkdir(exist_ok=True)
    for e in p["escenas"]:
        if e["motor"] not in ("blender", "guion") or e.get("modo") == "todo":
            continue
        w = Vuelo(carpeta(p, e))
        for f in w.plan["examen"]:
            real = cv2.imread(str(carpeta(p, e) / f"{f:06d}.png"))
            im, h = w.fotograma(f)
            (db, ss), zona = parecido(*(cv2.resize(x, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA) for x in (im, real))), peor_zona(im, real)      # a mitad: el grano de cada render no cuenta; 2 px de desajuste ya bajan a 80 %
            cv2.imwrite(str(ex / f"{e['id']}_{f}.jpg"), np.vstack([im, real]))
            linea = f"{e['id']}: calculado frente a real, {ss:.1%} parecido, {db} dB, {h:.1%} sin dato, peor zona {zona:.0f}/255"
            crece = e["motor"] == "guion" and zona > 25 and ss >= .9      # obra a otra altura: se mira, no se suspende
            malo = ss < .9 or (zona > 25 and not crece)
            (mal if malo else av).append(linea + (" → hay algo en movimiento o brillos fuertes: usa modo «todo» o baja «cada»" if malo else
                                                  f" → MIRA examen/{e['id']}_{f}.jpg (arriba calculado, abajo real): algo crece o se mueve" if crece else ""))
    t = 0
    for e in p["escenas"]:                     # una captura del centro de cada escena para mirarla
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{(t + e['n'] / 2) / p['fps']:.3f}", "-i", str(fin), "-frames:v", "1", "-q:v", "3", str(ex / f"escena_{e['id']}.jpg")])
        t += e["n"]
    for x in av:
        print("  ·", x)
    print("QA: OK" if not mal else "QA: FALLO\n" + "\n".join(f"  ✗ {x}" for x in mal))
    return int(bool(mal))


def plan(p, a) -> int:
    fps, tot, reales = p["fps"], 0, 0
    print(f"{p['id']}: {sum(e['n'] for e in p['escenas']) / fps / 60:.1f} min, {p['ancho']}x{p['alto']} a {fps} fps\n")
    for e in p["escenas"]:
        r = 0
        if e["motor"] == "blender":
            f = carpeta(p, e) / "plan.json"
            r = e["n"] if e["modo"] == "todo" else (len(json.loads(f.read_text())["claves"]) + 1 if f.exists() else math.ceil(e["n"] / fps * a.por_segundo) + 2)
        if e["motor"] == "guion":
            r = len(claves_guion(e)) + e["extra"] + 1
        tot, reales = tot + e["n"], reales + r
        print(f"  {e['id']:<22}{e['motor']:<9}{e['n'] / fps:6.1f} s   {r or '—':>6} renders reales")
    h = (reales * a.segundos + len({e["archivo"] for e in p["escenas"] if e["motor"] in ("blender", "guion")}) * a.carga) / 3600
    c = h * (GPU_HORA[a.gpu] + RESTO_HORA)
    print(f"\n{reales} renders reales de {tot} fotogramas\nGPU {a.gpu}: {h:.2f} h, unos {c:.2f} $ por vídeo; con 30 $ de crédito al mes, {int(30 / c)} vídeos.\nSupone {a.segundos:g} s por render: mídelo en esa GPU con una escena antes de fiarte" if reales else "\nSin GPU: 0 $")
    return 0


def main() -> int:
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = q.add_subparsers(dest="cmd", required=True)
    for c in ("plan", "hacer", "revisar"):
        s = sp.add_parser(c)
        s.add_argument("proyecto", type=Path)
        if c == "plan":
            s.add_argument("--gpu", choices=GPU_HORA, default="A10")
            s.add_argument("--segundos", type=float, default=10, help="lo que tarda un render real")
            s.add_argument("--carga", type=float, default=150, help="segundos de abrir cada escena")
            s.add_argument("--por-segundo", type=float, default=1.5, help="renders reales por segundo de vuelo, si aún no hay plan")
        if c == "hacer":
            s.add_argument("--obreros", type=int)
            s.add_argument("--blender-aqui", action="store_true")
    a = q.parse_args()
    if a.cmd == "hacer":
        return hacer(a.proyecto, a)
    p = leer(a.proyecto)
    return plan(p, a) if a.cmd == "plan" else revisar(p)


if __name__ == "__main__":
    sys.exit(main())
