"""Recursos reales y gratuitos (CC0) para las escenas de Blender: cielos HDRI, texturas PBR y modelos 3D de Poly Haven.
CC0 = dominio público: se pueden usar en vídeos monetizados sin pagar ni citar (se citan igualmente en la descripción).
Se descargan una vez y se guardan en ~/.cache/maquinas (o en MAQUINAS_CACHE). Sin red, cada función devuelve None y
la escena sigue con sus materiales de código: nunca se rompe un render por un recurso.

  cielo("kloofendal_48d_partly_cloudy_puresky", fuerza=1, giro=0)   # HDRI: luz y cielo de verdad
  mat_pbr("ladrillo_visto", "red_brick_03", escala=1.2)              # color + normal + rugosidad, sin UV (proyección caja)
  modelo("Sofa_01", (x, y, z), giro=90, alto=.85)                    # mueble o pieza real, a la altura pedida
"""
from __future__ import annotations

import json
import math
import os
import urllib.request
from pathlib import Path

CACHE = Path(os.environ.get("MAQUINAS_CACHE", Path.home() / ".cache" / "maquinas"))
API = "https://api.polyhaven.com"
USADOS: dict[str, str] = {}          # asset → tipo; la máquina lo vuelca en creditos.json para la descripción

# catálogo elegido para cada canal (nombres reales de Poly Haven, comprobados)
CATALOGO = {
    # cielos
    "cielo_tarde": "kloofendal_48d_partly_cloudy_puresky",
    "cielo_atardecer": "belfast_sunset_puresky",
    "estudio": "studio_small_09",
    "estudio_suave": "brown_photostudio_02",
    "taller": "industrial_sunset_puresky",
    # casa
    "ladrillo_visto": "red_brick_03",
    "ladrillo_claro": "brick_4",
    "revoco": "painted_plaster_wall",
    "yeso": "grey_plaster",
    "hormigon": "concrete",
    "asfalto": "asphalt_02",
    "acera": "square_brick_paving",
    "terrazo": "terrazzo_tiles",
    "parquet": "oak_wood_planks",
    "teja": "clay_roof_tiles",
    "madera": "fine_grained_wood",
    "metal_oxidado": "rusty_metal_02",
    "persiana": "painted_metal_shutter",
    "cesped": "leafy_grass",
    # coches
    "goma": "rubber_tiles",
    "chapa": "metal_plate",
    "cuero": "brown_leather",
    "suelo_taller": "concrete_floor_painted",
}


UA = {"User-Agent": "maquinas-render/1.0"}


def _abrir(url, timeout):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout)


def _json(url: str):
    with _abrir(url, 30) as r:
        return json.loads(r.read())


def _bajar(url: str) -> Path | None:
    d = CACHE / url.split("/ph-assets/")[-1]
    if d.exists() and d.stat().st_size:
        return d
    d.parent.mkdir(parents=True, exist_ok=True)
    try:
        with _abrir(url, 120) as r:
            d.with_suffix(".part").write_bytes(r.read())
        d.with_suffix(".part").rename(d)
        return d
    except Exception as e:  # noqa: BLE001
        print(f"[recursos] sin descarga {url}: {e}")
        return None


def archivos(asset: str) -> dict | None:
    asset = CATALOGO.get(asset, asset)
    f = CACHE / "api" / f"{asset}.json"
    if f.exists():
        return json.loads(f.read_text())
    try:
        d = _json(f"{API}/files/{asset}")
    except Exception as e:  # noqa: BLE001
        print(f"[recursos] sin API para {asset}: {e}")
        return None
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d))
    return d


def textura(asset: str, res="1k") -> dict | None:
    d = archivos(asset)
    if not d:
        return None
    out = {}
    for clave, nombre in (("Diffuse", "color"), ("nor_gl", "normal"), ("Rough", "rugosidad"), ("AO", "oclusion"), ("Displacement", "relieve")):
        if clave in d and res in d[clave]:
            p = _bajar(d[clave][res]["jpg"]["url"] if "jpg" in d[clave][res] else d[clave][res]["png"]["url"])
            if p:
                out[nombre] = p
    if "color" in out:
        USADOS[CATALOGO.get(asset, asset)] = "textura"
        return out
    return None


# ───────────────────────── Blender ─────────────────────────
def _img(nt, ruta, no_color=False, caja=True):
    import bpy
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(str(ruta), check_existing=True)
    if no_color:
        n.image.colorspace_settings.name = "Non-Color"
    if caja:
        n.projection, n.projection_blend = "BOX", .25
    return n


_MATS: dict = {}


def mat_pbr(nombre: str, asset: str, escala=1.0, tinte=None, rug_extra=0.0, res="1k", relieve=.0, metal=None):
    """Material PBR real. `escala` = metros que ocupa una repetición de la textura (las de Poly Haven miden ~1-2 m).
    Proyección caja en coordenadas del objeto (las piezas de la biblioteca están en coordenadas de mundo): no hace falta UV.
    Devuelve None si no hay textura (el llamador usa su material de código)."""
    import bpy
    if nombre in _MATS:
        return _MATS[nombre]
    t = textura(asset, res)
    if not t:
        return None
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    co = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / escala,) * 3
    nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
    c = _img(nt, t["color"])
    nt.links.new(mp.outputs["Vector"], c.inputs["Vector"])
    col = c.outputs["Color"]
    if tinte:
        from_hex = tuple((int(tinte[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5))
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs["Factor"].default_value = 1
        nt.links.new(col, mx.inputs[6])
        mx.inputs[7].default_value = (*from_hex, 1)
        col = mx.outputs[2]
    if "oclusion" in t:
        ao = _img(nt, t["oclusion"], True)
        nt.links.new(mp.outputs["Vector"], ao.inputs["Vector"])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs["Factor"].default_value = .8
        nt.links.new(col, mx.inputs[6])
        nt.links.new(ao.outputs["Color"], mx.inputs[7])
        col = mx.outputs[2]
    nt.links.new(col, b.inputs["Base Color"])
    if "rugosidad" in t:
        r = _img(nt, t["rugosidad"], True)
        nt.links.new(mp.outputs["Vector"], r.inputs["Vector"])
        if rug_extra:
            ma = nt.nodes.new("ShaderNodeMath")
            ma.operation, ma.use_clamp = "ADD", True
            ma.inputs[1].default_value = rug_extra
            nt.links.new(r.outputs["Color"], ma.inputs[0])
            nt.links.new(ma.outputs[0], b.inputs["Roughness"])
        else:
            nt.links.new(r.outputs["Color"], b.inputs["Roughness"])
    if "normal" in t:
        n = _img(nt, t["normal"], True)
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.0
        nt.links.new(n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if metal is not None:
        b.inputs["Metallic"].default_value = metal
    if relieve and "relieve" in t:
        d = _img(nt, t["relieve"], True)
        nt.links.new(mp.outputs["Vector"], d.inputs["Vector"])
        dn = nt.nodes.new("ShaderNodeDisplacement")
        dn.inputs["Scale"].default_value = relieve
        nt.links.new(d.outputs["Color"], dn.inputs["Height"])
        nt.links.new(dn.outputs["Displacement"], nt.nodes["Material Output"].inputs["Displacement"])
        m.displacement_method = "BUMP"
    _MATS[nombre] = m
    return m


def cielo(asset="cielo_tarde", fuerza=1.0, giro=0.0, res="2k", fondo=None, fondo_fuerza=1.0):
    """HDRI como luz del mundo. `fondo` (#hex) pinta otro fondo para la cámara sin cambiar la luz (estudio limpio)."""
    import bpy
    d = archivos(asset)
    if not d or "hdri" not in d:
        return None
    p = _bajar(d["hdri"][res]["hdr"]["url"])
    if not p:
        return None
    USADOS[CATALOGO.get(asset, asset)] = "hdri"
    S = bpy.context.scene
    w = S.world or bpy.data.worlds.new("mundo")
    S.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(p), check_existing=True)
    co = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(giro))
    nt.links.new(co.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = fuerza
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    if fondo:
        bg2 = nt.nodes.new("ShaderNodeBackground")
        bg2.inputs["Color"].default_value = (*(((int(fondo[i:i + 2], 16) / 255) ** 2.2) for i in (1, 3, 5)), 1)
        bg2.inputs["Strength"].default_value = fondo_fuerza
        lp = nt.nodes.new("ShaderNodeLightPath")
        mx = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs["Fac"])
        nt.links.new(bg.outputs[0], mx.inputs[1])
        nt.links.new(bg2.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs["Surface"])
    else:
        nt.links.new(bg.outputs[0], out.inputs["Surface"])
    return w


def modelo(asset: str, pos=(0, 0, 0), giro=0.0, alto=None, escala=1.0, res="1k"):
    """Importa un modelo glTF de Poly Haven y lo deja apoyado en `pos` (z = suelo), girado `giro` grados en Z.
    `alto` escala el modelo para que mida eso en metros. Devuelve el objeto raíz o None."""
    import bpy
    from mathutils import Vector
    d = archivos(asset)
    if not d or "gltf" not in d or res not in d["gltf"]:
        return None
    g = d["gltf"][res]["gltf"]
    base = _bajar(g["url"])
    if not base:
        return None
    for rel, info in g.get("include", {}).items():           # texturas del modelo, junto al .gltf
        dst = base.parent / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            p = _bajar(info["url"])
            if p and p != dst:
                dst.write_bytes(p.read_bytes())
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(base))
    nuevos = [o for o in bpy.data.objects if o not in antes]
    if not nuevos:
        return None
    USADOS[asset] = "modelo"
    raiz = bpy.data.objects.new(f"m_{asset}", None)
    bpy.context.scene.collection.objects.link(raiz)
    for o in nuevos:
        if o.parent is None:
            o.parent = raiz
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in nuevos if o.type == "MESH" for c in o.bound_box]
    zmin = min(p.z for p in pts)
    h = max(p.z for p in pts) - zmin
    cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2
    cy = (min(p.y for p in pts) + max(p.y for p in pts)) / 2
    s = (alto / h if alto and h > 0 else 1) * escala
    for o in nuevos:
        if o.parent is raiz:
            o.location = (o.location - Vector((cx, cy, zmin)))
    raiz.scale = (s, s, s)
    raiz.rotation_euler = (0, 0, math.radians(giro))
    raiz.location = pos
    return raiz


def creditos(ruta: Path):
    """Vuelca los recursos usados (para la descripción del vídeo)."""
    viejo = json.loads(ruta.read_text()) if ruta.exists() else {}
    viejo.update(USADOS)
    ruta.write_text(json.dumps(viejo, indent=1, ensure_ascii=False))
