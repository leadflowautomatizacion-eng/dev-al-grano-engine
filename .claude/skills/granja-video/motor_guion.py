#!/usr/bin/env python3
"""Ejecuta un guion de Blender en Python TAL CUAL y se mete solo en el momento del render.

  python motor_guion.py SALIDA -- bash t5.sh carpeta 6       # una orden cualquiera que acabe llamando a python3
Cada bpy.ops.render.render() del guion deja además en SALIDA la imagen (000606.png), su profundidad (.npy) y su cámara (.json).
Sin GPU: pasa a CPU, limpia el ruido con la escena descargada y usa copias reducidas de las texturas (--textura). No toca el guion,
ni sus muestras, ni sus archivos. --env A=B manda sobre lo que exporte el guion. La memoria máxima queda en memoria.json."""
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def lanzar():
    import argparse
    i = sys.argv.index("--")
    p = argparse.ArgumentParser()
    p.add_argument("salida", type=Path)
    p.add_argument("--env", action="append", default=[])
    p.add_argument("--textura", type=int, default=512, help="lado máximo sin GPU; 0 = originales")
    p.add_argument("--carpeta", default=".")
    p.add_argument("--tam", default="1920x1080", help="tamaño de salida, mande lo que mande el guion")
    a = p.parse_args(sys.argv[1:i])
    a.salida.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        for n in ("python3", "python"):
            s = Path(t) / n
            s.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{AQUI / "motor_guion.py"}" --dentro "$@"\n')
            s.chmod(0o755)
        manda = dict(x.split("=", 1) for x in a.env)
        e = {**os.environ, **manda, "PATH": f"{t}:{os.environ['PATH']}", "GRANJA_SALIDA": str(a.salida.resolve()),
             "GRANJA_TEX": str(a.textura), "GRANJA_TAM": a.tam, "GRANJA_ENV": json.dumps(manda)}
        r = subprocess.run(sys.argv[i + 1:], cwd=a.carpeta, env=e).returncode
    sys.exit(r)


class Render:
    """Hace de bpy.ops.render: todo pasa igual, menos render()."""
    def __init__(self, bpy):
        self.bpy, self.ops, self.sal = bpy, bpy.ops.render, Path(os.environ["GRANJA_SALIDA"])
        self.tex, self.disp = int(os.environ.get("GRANJA_TEX", 512)), None

    def __getattr__(self, n):
        return getattr(self.ops, n)

    def aligerar(self):
        """Apunta cada textura a una copia reducida. El cielo no se toca: reducido, sale borroso."""
        import cv2
        bpy = self.bpy
        cielo = {n.image for w in bpy.data.worlds if w.node_tree for n in w.node_tree.nodes if getattr(n, "image", None)}
        d, k = self.sal / "texturas", 0
        d.mkdir(exist_ok=True)
        for im in bpy.data.images:
            r = Path(bpy.path.abspath(im.filepath)) if im.filepath else None
            if im in cielo or im.source != "FILE" or not r or r.suffix.lower() not in (".jpg", ".jpeg", ".png") or not r.exists():
                continue
            o = d / f"{re.sub(r'[^A-Za-z0-9]', '_', str(r.resolve().parent))[-60:]}_{r.stem}_{self.tex}.png"
            if not o.exists():
                x = cv2.imread(str(r), cv2.IMREAD_UNCHANGED)
                if x is None or max(x.shape[:2]) <= self.tex:
                    continue
                s = self.tex / max(x.shape[:2])
                t = o.with_suffix(f".{os.getpid()}.png")
                cv2.imwrite(str(t), cv2.resize(x, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_PNG_COMPRESSION, 1])
                t.replace(o)
            im.filepath = str(o)
            k += 1
        if k:
            print(f"[guion] {k} texturas reducidas a {self.tex} px (copias)", flush=True)

    def render(self, *x, **kw):
        import gc
        from motor_blender import camara, gpu, render
        import numpy as np
        bpy = self.bpy
        s = bpy.context.scene
        r, ruta = s.render, Path(bpy.path.abspath(s.render.filepath))
        m = re.findall(r"\d+", ruta.stem)
        if not m or r.engine != "CYCLES" or kw.get("animation"):
            return self.ops.render(*x, **kw)
        f = int(m[-1])
        if not self.disp:
            self.disp = gpu()
            print(f"[guion] {self.disp} · {s.cycles.samples} muestras", flush=True)
            if self.disp == "CPU" and self.tex:
                self.aligerar()
        s.view_layers[0].use_pass_z = True
        if self.disp == "CPU":
            r.use_persistent_data = False
            if s.cycles.use_denoising:
                s.cycles.use_denoising, s.view_layers[0].cycles.denoising_store_passes = False, True
        an, al = map(int, os.environ.get("GRANJA_TAM", "1920x1080").split("x"))
        if abs(r.resolution_x / r.resolution_y - an / al) > .01:
            raise SystemExit(f"El guion encuadra en {r.resolution_x}x{r.resolution_y} y el proyecto pide {an}x{al}: no se recorta a ciegas")
        r.resolution_x, r.resolution_y, r.resolution_percentage = an, al, 100
        gc.collect()
        try:
            import ctypes
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except OSError:
            pass
        e = r.resolution_percentage / 100
        c = camara(s.frame_current, int(r.resolution_x * e), int(r.resolution_y * e))
        fuera, antes = self.sal / f"{f:06d}.png", (r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth)
        bpy.ops.render = self.ops               # render() tiene que llamar al de Blender, no a este
        try:
            z = render(fuera, self.sal, True)
        finally:
            bpy.ops.render = self
        if hasattr(r.image_settings, "media_type"):
            r.image_settings.media_type = "IMAGE"
        r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = antes
        np.save(fuera.with_suffix(".npy"), z.astype(np.float32))
        fuera.with_suffix(".json").write_text(json.dumps({**c, "f": f}))
        if kw.get("write_still"):                # el guion espera su archivo donde lo pidió
            import shutil
            ruta.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(fuera, ruta if ruta.suffix else ruta.with_suffix(".png"))
        pico = int(re.search(r"VmHWM:\s+(\d+)", Path("/proc/self/status").read_text())[1]) // 1024
        (self.sal / "memoria.json").write_text(json.dumps({"pico_mb": pico}))
        print(f"[guion] imagen {f} · pico de memoria {pico} MB", flush=True)
        return {"FINISHED"}


def dentro():
    """Sustituye a python3 dentro de la orden del usuario."""
    os.environ.update(json.loads(os.environ.get("GRANJA_ENV", "{}")))
    os.environ["PATH"] = os.environ["PATH"].split(":", 1)[1]
    a = sys.argv[2:]
    while a and a[0].startswith("-") and a[0] not in ("-c", "-m", "-"):
        a = a[2:] if a[0] in ("-W", "-X") else a[1:]
    if not a or a[0] in ("-c", "-m", "-"):
        os.execv(sys.executable, [sys.executable, *a])
    import warnings
    warnings.simplefilter("ignore")
    guion = Path(a[0]).resolve()
    sys.argv = a
    sys.path[0] = str(guion.parent)
    sys.path.append(str(AQUI))
    if "bpy" in guion.read_text(errors="ignore") or "base3d" in guion.read_text(errors="ignore"):
        import bpy
        bpy.ops.render = Render(bpy)
    runpy.run_path(str(guion), run_name="__main__")


if __name__ == "__main__":
    dentro() if sys.argv[1:2] == ["--dentro"] else lanzar()
