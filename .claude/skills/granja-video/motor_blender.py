#!/usr/bin/env python3
"""Renderiza en Blender solo las imágenes que hacen falta y guarda con cada una su profundidad y su cámara.

  python motor_blender.py escena.blend salida/ --desde 1 --hasta 240            # vuelo: pocas imágenes reales
  python motor_blender.py escena.blend salida/ --desde 1 --hasta 240 --todo     # todas (gente, agua u obras en movimiento)
«escena» puede ser un .blend o un .py que la construya. No toca las muestras ni los materiales del archivo."""
import argparse
import json
import runpy
import sys
import time
from pathlib import Path

import bpy
import numpy as np
import OpenEXR

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vuelo import huecos  # noqa: E402

CERCA = (384, 216)                           # tamaño del ensayo de profundidad con que se eligen las imágenes


def abrir(ruta: str):
    if ruta.endswith(".py"):
        runpy.run_path(ruta, run_name="escena")
    else:
        bpy.ops.wm.open_mainfile(filepath=str(Path(ruta).resolve()))


def gpu() -> str:
    p = bpy.context.preferences.addons["cycles"].preferences
    for tipo in ("OPTIX", "CUDA"):
        try:
            p.compute_device_type = tipo
            p.get_devices()
        except TypeError:
            continue
        ds = [d for d in p.devices if d.type == tipo]
        if ds:
            for d in p.devices:
                d.use = d.type == tipo        # con CPU a la vez, la GPU espera
            bpy.context.scene.cycles.device = "GPU"
            return f"{tipo} {ds[0].name}"
    bpy.context.scene.cycles.device = "CPU"
    return "CPU"


def camara(f: int, an: int, al: int) -> dict:
    s = bpy.context.scene
    s.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    c = s.camera.evaluated_get(dg)
    P = np.array(c.calc_matrix_camera(dg, x=an, y=al))
    return {"f": f, "mundo": np.array(c.matrix_world).tolist(), "fx": float(P[0, 0] * an / 2), "fy": float(P[1, 1] * al / 2),
            "cx": float(an / 2 * (1 - P[0, 2])), "cy": float(al / 2 * (1 + P[1, 2]))}


def limpiar(c: dict, destino: Path):
    """Quita el ruido fuera de Blender, con la escena ya descargada: así cabe en 16 GB. Mismo color que el archivo."""
    import pyoidn
    s = bpy.context.scene

    def canal(n, ejes):
        return np.ascontiguousarray(np.stack([c[next(k for k in c if f".{n}." in k and k.endswith("." + e))] for e in ejes], -1).astype(np.float32))
    o = pyoidn.denoise(canal("Combined", "RGB"), albedo=canal("Denoising Albedo", "RGB"), normal=canal("Denoising Normal", "XYZ"), hdr=True)
    h, w = o.shape[:2]
    b = bpy.data.images.new("limpia", w, h, float_buffer=True)
    b.colorspace_settings.name = "Linear Rec.709"
    b.pixels.foreach_set(np.dstack([o, np.ones((h, w), np.float32)])[::-1].astype(np.float32).ravel())
    b.save_render(str(destino), scene=s)
    bpy.data.images.remove(b)


def render(destino: Path | None, tmp: Path, con_z: bool) -> np.ndarray | None:
    s = bpy.context.scene
    fuera = bool(destino) and s.view_layers[0].cycles.denoising_store_passes
    con_z, quiere_z = con_z or fuera, con_z
    r = s.render
    bpy.ops.render.render()
    img = bpy.data.images["Render Result"]
    im = r.image_settings
    if destino and not fuera:
        if hasattr(im, "media_type"):
            im.media_type = "IMAGE"
        im.file_format, im.color_mode, im.color_depth, im.compression = "PNG", "RGB", "8", 15
        img.save_render(str(destino) + ".tmp.png", scene=s)
    z, todos = None, {}
    if con_z:
        if hasattr(im, "media_type"):
            im.media_type = "MULTI_LAYER_IMAGE"
        im.file_format, im.color_depth = "OPEN_EXR_MULTILAYER", "32"
        e = str(tmp / "z.exr")
        img.save_render(e, scene=s)
        for parte in OpenEXR.File(e, separate_channels=True).parts:
            for k, c in parte.channels.items():
                todos[k] = c.pixels
                if k.endswith("Depth.Z") and "Denoising" not in k:
                    z = np.minimum(c.pixels.astype(np.float32), 1e6)
        if z is None:
            raise SystemExit("El render no trae profundidad")
    if fuera:
        if hasattr(im, "media_type"):
            im.media_type = "IMAGE"
        im.file_format, im.color_mode, im.color_depth, im.compression = "PNG", "RGB", "8", 15
        limpiar(todos, Path(str(destino) + ".tmp.png"))
    if destino:
        Path(str(destino) + ".tmp.png").replace(destino)      # a medias nunca cuenta como hecha
    return z if quiere_z else None


def elegir(desde: int, hasta: int, paso: int, tmp: Path, tope: float, maximo: int) -> tuple[list[int], dict]:
    """Empieza con la primera y la última y añade imágenes donde se vería un hueco."""
    s = bpy.context.scene
    r, cy = s.render, s.cycles
    antes = (r.resolution_x, r.resolution_y, r.resolution_percentage, cy.samples, cy.use_denoising, cy.use_adaptive_sampling, cy.max_bounces)
    r.resolution_x, r.resolution_y, r.resolution_percentage = *CERCA, 100
    cy.samples, cy.use_denoising, cy.use_adaptive_sampling, cy.max_bounces = 1, False, False, 0
    fs = sorted({*range(desde, hasta + 1, paso), hasta})
    zs, ca = {}, {}
    for f in fs:
        ca[f] = camara(f, *CERCA)
        zs[f] = render(None, tmp, True)
    r.resolution_x, r.resolution_y, r.resolution_percentage, cy.samples, cy.use_denoising, cy.use_adaptive_sampling, cy.max_bounces = antes
    claves, peor = [desde, hasta], 0
    while len(claves) < min(maximo, len(fs)):
        peor, donde = 0, None
        for f in fs:
            if f in claves:
                continue
            a, b = max(k for k in claves if k < f), min(k for k in claves if k > f)
            h = huecos(ca[f], zs[f], [(ca[a], zs[a]), (ca[b], zs[b])])
            if h > peor:
                peor, donde = h, f
        if peor <= tope or donde is None:
            break
        claves.append(donde)
    return sorted(claves), {"peor_hueco": round(peor, 4)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("escena")
    p.add_argument("salida", type=Path)
    p.add_argument("--desde", type=int)
    p.add_argument("--hasta", type=int)
    p.add_argument("--todo", action="store_true")
    p.add_argument("--parte", default="0/1", help="reparto entre máquinas: 0/4, 1/4…")
    p.add_argument("--hueco", type=float, default=.004, help="parte de la imagen que puede quedar sin dato real")
    p.add_argument("--maximo", type=int, default=60)
    p.add_argument("--ancho", type=int, default=1920)
    p.add_argument("--alto", type=int, default=1080)
    p.add_argument("--examen", type=int, default=1, help="imágenes reales de más para medir el error")
    p.add_argument("--planos", help="varios planos con la escena abierta una sola vez: id:desde:hasta[:todo],…  Cada uno va a salida/id")
    a = p.parse_args()
    t0 = time.time()
    a.salida.mkdir(parents=True, exist_ok=True)
    abrir(a.escena)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = a.ancho, a.alto, 100
    s.render.use_persistent_data = True       # no reconstruye la ciudad en cada imagen
    s.view_layers[0].use_pass_z = True
    disp = gpu()
    if disp == "CPU":                         # sin GPU manda la memoria: nada se queda cargado entre imágenes
        s.render.use_persistent_data = False
        if s.cycles.use_denoising:
            s.cycles.use_denoising, s.view_layers[0].cycles.denoising_store_passes = False, True
    print(f"[blender] {disp} · {s.cycles.samples} muestras · escena lista en {time.time() - t0:.0f} s", flush=True)
    if a.planos:
        for x in a.planos.split(","):
            i, d, h, *m = x.split(":")
            plano(a, a.salida / i, int(d), int(h), m == ["todo"], disp)
    else:
        plano(a, a.salida, a.desde or s.frame_start, a.hasta or s.frame_end, a.todo, disp)


def plano(a, sal: Path, desde: int, hasta: int, todo: bool, disp: str):
    s, t0 = bpy.context.scene, time.time()
    sal.mkdir(parents=True, exist_ok=True)
    (sal / "camaras.json").write_text(json.dumps([camara(f, a.ancho, a.alto) for f in range(desde, hasta + 1)]))
    plan = sal / "plan.json"
    viejo = json.loads(plan.read_text()) if plan.exists() else {}
    if todo:
        claves, info, examen = list(range(desde, hasta + 1)), {}, []
    elif viejo.get("rango") == [desde, hasta] and not viejo["todo"]:
        claves, info, examen = viejo["claves"], viejo, viejo["examen"]
    else:
        claves, info = elegir(desde, hasta, max(1, (hasta - desde) // 40), sal, a.hueco, a.maximo)
        tr = sorted(zip(claves, claves[1:]), key=lambda x: x[0] - x[1])[:a.examen]
        examen = [(x + y) // 2 for x, y in tr if y - x > 1]
    plan.write_text(json.dumps({**info, "rango": [desde, hasta], "claves": claves, "examen": examen, "todo": todo}))
    i, n = map(int, a.parte.split("/"))
    print(f"[blender] {sal.name}: {hasta - desde + 1} fotogramas → {len(claves)} imágenes reales {'' if todo else claves}", flush=True)
    ts = []
    for f in sorted({*claves, *examen})[i::n]:
        d = sal / f"{f:06d}.png"
        if d.exists() and (todo or d.with_suffix(".npy").exists()):
            continue
        t = time.time()
        s.frame_set(f)
        z = render(d, sal, not todo)
        if z is not None:
            np.save(d.with_suffix(".npy"), z.astype(np.float32))
        ts.append(time.time() - t)
        print(f"[blender] {sal.name} {f} en {ts[-1]:.1f} s", flush=True)
    (sal / "z.exr").unlink(missing_ok=True)
    (sal / f"tiempos_{i}.json").write_text(json.dumps({"equipo": disp, "segundos": ts, "total": time.time() - t0}))


if __name__ == "__main__":
    main()
