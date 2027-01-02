"""Piezas 3D del canal «Tu casa en España, explicada» (Blender por código, Cycles).
Se usan desde los guiones de escena: from piezas import *; luego escena_base(), bloque_70(), etc.
Unidades en metros. Todo determinista (semillas fijas)."""
import math
import random

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "maquinas"))
try:
    import recursos                       # texturas, cielos y muebles CC0 de Poly Haven (si no hay red, se usa lo de código)
except Exception:  # noqa: BLE001
    recursos = None
REALISTA = True                           # False = solo materiales de código (más rápido, sin descargas)

S = None


def escena_base(fr, muestras=16):
    global S
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S = bpy.context.scene
    S.render.engine = "CYCLES"
    S.cycles.samples, S.cycles.use_denoising = muestras, True
    S.cycles.max_bounces = 4
    S.frame_start, S.frame_end, S.render.fps = 1, fr, 30
    S.render.resolution_x, S.render.resolution_y = 1920, 1080
    S.view_settings.view_transform = "AgX"
    S.view_settings.look = "AgX - Medium High Contrast"
    return S


# ───────── materiales ─────────
_M = {}


def _rgb(h):
    h = h.lstrip("#")
    return tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))


def mat(nombre, color, rug=.8, emite=0.0, metal=0.0, ruido=.25, escala_ruido=6):
    if nombre in _M:
        return _M[nombre]
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    c = _rgb(color)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rug, metal
    if ruido:
        t = nt.nodes.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = escala_ruido
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs["Factor"].default_value = ruido
        mx.inputs[6].default_value = (*c, 1)
        co = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(co.outputs["Object"], t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], mx.inputs[7])
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*c, 1)
    if emite:
        b.inputs["Emission Color"].default_value = (*c, 1)
        b.inputs["Emission Strength"].default_value = emite
    _M[nombre] = m
    return m


def mat_ladrillo(nombre="ladrillo", c1="#9a4a2c", c2="#b8643c", mortero="#cdbfa8", escala=4.2):
    """ladrillo visto con llaga: textura real (Poly Haven) o, sin red, textura Brick sobre (x+y, z)"""
    if nombre in _M:
        return _M[nombre]
    if REALISTA and recursos and nombre == "ladrillo":
        m = recursos.mat_pbr("ladrillo_pbr", "ladrillo_visto", escala=1.0, tinte="#f0c8b0")
        if m:
            _M[nombre] = m
            return m
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = .9
    co = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    cb = nt.nodes.new("ShaderNodeCombineXYZ")
    ad = nt.nodes.new("ShaderNodeMath")
    ad.operation = "ADD"
    nt.links.new(co.outputs["Object"], sp.inputs[0])
    nt.links.new(sp.outputs[0], ad.inputs[0])
    nt.links.new(sp.outputs[1], ad.inputs[1])
    nt.links.new(ad.outputs[0], cb.inputs[0])
    nt.links.new(sp.outputs[2], cb.inputs[1])
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = escala
    br.inputs["Color1"].default_value = (*_rgb(c1), 1)
    br.inputs["Color2"].default_value = (*_rgb(c2), 1)
    br.inputs["Mortar"].default_value = (*_rgb(mortero), 1)
    br.inputs["Mortar Size"].default_value = .018
    br.inputs["Brick Width"].default_value = .5
    br.inputs["Row Height"].default_value = .25
    nt.links.new(cb.outputs[0], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .25
    nt.links.new(br.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    _M[nombre] = m
    return m


# ───────── geometría ─────────
def caja(x0, y0, z0, x1, y1, z1, m, nombre="caja"):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(v, [], f)
    me.materials.append(m)
    o = bpy.data.objects.new(nombre, me)
    S.collection.objects.link(o)
    return o


def cilindro(x, y, z, r, h, m, eje="Z", v=24):
    rot = {"Z": (0, 0, 0), "X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0)}[eje]
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=(x, y, z), rotation=rot, vertices=v)
    o = bpy.context.object
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


# ───────── luz y cámara ─────────
def atardecer(fuerza_sol=3.2, elev=14, azim=-38, cielo=.9):
    sol = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
    sol.data.energy, sol.data.angle = fuerza_sol, math.radians(1.2)
    sol.data.color = (1.0, .78, .55)
    sol.rotation_euler = (math.radians(90 - elev), 0, math.radians(azim))
    S.collection.objects.link(sol)
    if REALISTA and recursos and recursos.cielo("cielo_atardecer", fuerza=cielo * .55, giro=azim + 180):
        sol.data.energy = fuerza_sol * 1.05
        return sol
    w = bpy.data.worlds.new("cielo")
    S.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    gr = nt.nodes.new("ShaderNodeTexGradient")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    co = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, math.radians(-90), 0)
    nt.links.new(co.outputs["Generated"], mp.inputs[0])
    nt.links.new(mp.outputs[0], gr.inputs[0])
    nt.links.new(gr.outputs["Fac"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].color = (*_rgb("#f6b27a"), 1)
    ramp.color_ramp.elements[1].color = (*_rgb("#5d86c4"), 1)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .48, .62
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = cielo
    return sol


def camara(lente=32):
    c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    c.data.lens, c.data.clip_start, c.data.clip_end = lente, .01, 3000
    S.collection.objects.link(c)
    S.camera = c
    return c


def mirar(c, pos, obj):
    from mathutils import Vector
    c.location = pos
    c.rotation_euler = (Vector(obj) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()


def vuelo(c, claves):
    """claves: [(frame, pos, objetivo)] con interpolación suave"""
    for f, p, o in claves:
        mirar(c, p, o)
        c.keyframe_insert("location", frame=f)
        c.keyframe_insert("rotation_euler", frame=f)
    ad = c.animation_data
    if ad and ad.action:
        try:
            curvas = ad.action.fcurves
        except AttributeError:                          # Blender 5: acciones por capas
            curvas = [fc for ly in ad.action.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]
        for fc in curvas:
            for k in fc.keyframe_points:
                k.interpolation = "BEZIER"
                k.easing = "EASE_IN_OUT"


# ───────── edificio de los 70 ─────────
def bloque_70(x0=0.0, y0=0.0, plantas=7, ancho=16.0, fondo=12.0, alto_planta=2.85, semilla=1, cortar=None):
    """Bloque de ladrillo visto con balcones, toldos verdes y persianas. Fachada principal mirando a -Y.
    cortar=(planta0, planta1, x_corte0, x_corte1): quita la fachada en ese tramo para ver los pisos por dentro."""
    rnd = random.Random(semilla)
    lad = mat_ladrillo()
    forjado = mat("forjado", "#d9d2c3", ruido=.1)
    vidrio = mat("vidrio", "#1c2630", rug=.08)
    luz = mat("luz_ventana", "#ffd59a", emite=3.0, ruido=0)
    persiana = mat("persiana", "#c9c2b4", ruido=.15)
    toldo = mat("toldo", "#2f6b46", ruido=.2)
    hierro = mat("hierro", "#2b2b2e", rug=.5, metal=.6, ruido=0)
    bajo = mat("bajo", "#8d8679")
    cierre = mat("cierre", "#9aa0a6", rug=.4, metal=.5, ruido=.1)
    H = plantas * alto_planta + 3.6
    x1, y1 = x0 + ancho, y0 + fondo
    huecos = []
    # muros: si hay corte, la fachada se parte en tres trozos
    if cortar:
        p0, p1, cx0, cx1 = cortar
        z0, z1 = 3.6 + p0 * alto_planta, 3.6 + (p1 + 1) * alto_planta
        caja(x0, y0, 0, x1, y0 + .3, z0, lad, "fachada_baja")
        caja(x0, y0, z1, x1, y0 + .3, H, lad, "fachada_alta")
        caja(x0, y0, z0, x0 + cx0, y0 + .3, z1, lad, "fachada_izq")
        caja(x0 + cx1, y0, z0, x1, y0 + .3, z1, lad, "fachada_der")
    else:
        caja(x0, y0, 0, x1, y0 + .3, H, lad, "fachada")
    caja(x0, y1 - .3, 0, x1, y1, H, lad)
    caja(x0, y0, 0, x0 + .3, y1, H, lad)
    caja(x1 - .3, y0, 0, x1, y1, H, lad)
    caja(x0 - .2, y0 - .2, H, x1 + .2, y1 + .2, H + .35, forjado, "cornisa")
    caja(x0, y0 - .02, 0, x1, y0 + .32, 3.6, bajo, "bajo")
    for i in range(3):                                          # locales con cierre metálico
        lx = x0 + 1 + i * (ancho - 2) / 3
        caja(lx + .3, y0 - .05, .1, lx + (ancho - 2) / 3 - .3, y0 + .1, 2.9, cierre, "cierre")
    n = int(ancho // 4)
    for p in range(plantas):
        z = 3.6 + p * alto_planta
        caja(x0 - .05, y0 - .12, z - .12, x1 + .05, y0 + .05, z + .05, forjado, "canto")
        for k in range(n):
            wx = x0 + (k + .5) * ancho / n
            dentro = cortar and cortar[0] <= p <= cortar[1] and x0 + cortar[2] - .8 < wx < x0 + cortar[3] + .8
            if dentro:
                continue
            encendida = rnd.random() < .35
            caja(wx - .75, y0 - .01, z + .9, wx + .75, y0 + .02, z + 2.3, luz if encendida else vidrio, "ventana")
            bajada = rnd.uniform(.1, .7)
            caja(wx - .78, y0 - .04, z + 2.3 - 1.4 * bajada, wx + .78, y0 - .01, z + 2.35, persiana, "persiana")
            if k % 2 == 0:                                      # balcón con barandilla
                caja(wx - 1.1, y0 - 1.0, z - .02, wx + 1.1, y0, z + .12, forjado, "balcon")
                caja(wx - 1.1, y0 - 1.02, z + .95, wx + 1.1, y0 - .96, z + 1.0, hierro, "pasamanos")
                for b in range(12):
                    bx = wx - 1.05 + b * .19
                    caja(bx, y0 - 1.0, z + .12, bx + .025, y0 - .975, z + .96, hierro)
                if rnd.random() < .55:                          # toldo verde
                    caja(wx - 1.15, y0 - 1.05, z + 2.35, wx + 1.15, y0 - .05, z + 2.45, toldo, "toldo")
            huecos.append((wx, z))
    return dict(H=H, x0=x0, x1=x1, y0=y0, y1=y1, huecos=huecos, alto=alto_planta)


def calle(x0=-60, x1=80, y_acera=0.0):
    asf = mat("asfalto", "#3b3c3f", rug=.95, ruido=.35, escala_ruido=30)
    acera = mat("acera", "#a39c90", ruido=.3, escala_ruido=14)
    if REALISTA and recursos:
        asf = recursos.mat_pbr("asfalto_pbr", "asfalto", escala=3.0) or asf
        acera = recursos.mat_pbr("acera_pbr", "acera", escala=1.6, tinte="#e8e2d8") or acera
    bord = mat("bordillo", "#c8c2b6")
    caja(x0, y_acera - 14, -.2, x1, y_acera - 3.5, 0, asf, "asfalto")
    caja(x0, y_acera - 3.5, -.2, x1, y_acera + 30, .14, acera, "acera")
    caja(x0, y_acera - 3.6, -.2, x1, y_acera - 3.35, .16, bord, "bordillo")
    caja(x0, y_acera - 45, -.2, x1, y_acera - 14, .14, acera, "acera_frente")
    linea = mat("linea", "#e8e4da", ruido=0)
    for x in range(x0, x1, 6):
        caja(x, y_acera - 9.1, 0, x + 3, y_acera - 8.9, .005, linea)


def arbol(x, y, h=5.5, semilla=0):
    rnd = random.Random(semilla)
    tronco = mat("tronco", "#4a3a2a")
    hoja = mat("hoja", "#4f6b2f", ruido=.45, escala_ruido=3)
    cilindro(x, y, h * .35, .13, h * .7, tronco, v=10)
    for i in range(5):
        bpy.ops.mesh.primitive_ico_sphere_add(radius=rnd.uniform(1.1, 1.6), subdivisions=2,
                                              location=(x + rnd.uniform(-.7, .7), y + rnd.uniform(-.7, .7), h * .75 + rnd.uniform(-.4, .6)))
        o = bpy.context.object
        o.data.materials.append(hoja)
        bpy.ops.object.shade_smooth()


def coche(x, y, color, semilla=0):
    c = mat("coche" + color, color, rug=.3, metal=.3, ruido=0)
    v = mat("lunas", "#1d2329", rug=.1, ruido=0)
    r = mat("rueda", "#151515", ruido=0)
    caja(x - 2.0, y - .85, .3, x + 2.0, y + .85, 1.0, c, "coche")
    caja(x - 1.1, y - .78, 1.0, x + .9, y + .78, 1.45, v, "cabina")
    for dx in (-1.3, 1.3):
        for dy in (-.86, .86):
            cilindro(x + dx, y + dy, .32, .32, .22, r, eje="Y", v=16)


# ───────── interior: dos salones y el tabique con enchufes ─────────
def salones(x_tab, y0, y1, z, alto, ancho=4.2):
    """dos salones a los lados de un tabique en x = x_tab. Cada uno con sofá, tele encendida y lámpara."""
    pared = mat("pared_a", "#e9e1d2", ruido=.08)
    pared_b = mat("pared_b", "#dfe7e6", ruido=.08)
    terrazo = mat("terrazo", "#cfc6b6", rug=.35, ruido=.5, escala_ruido=60)
    tab = mat("tabique", "#efe9de", ruido=.06)
    caja(x_tab - ancho, y0, z, x_tab + ancho, y1, z + .04, terrazo, "suelo")
    caja(x_tab - .06, y0, z, x_tab + .06, y1, z + alto, tab, "tabique")
    caja(x_tab - ancho, y1 - .1, z, x_tab, y1, z + alto, pared, "fondo_a")
    caja(x_tab, y1 - .1, z, x_tab + ancho, y1, z + alto, pared_b, "fondo_b")
    caja(x_tab - ancho, y0, z + alto - .02, x_tab + ancho, y1, z + alto + .2, mat("forjado", "#d9d2c3"), "techo")
    for lado, col_sofa, col_tv in ((-1, "#7b4b3a", "#8fd0ff"), (1, "#3f566b", "#ffd3a0")):
        s = mat("sofa" + col_sofa, col_sofa, ruido=.2)
        sx = x_tab + lado * (ancho - 1.0)
        real = REALISTA and recursos and recursos.modelo("Sofa_01" if lado < 0 else "sofa_02", (sx, y0 + 2.3, z), giro=90 if lado < 0 else -90, alto=.82)
        if not real:
            caja(sx - .45, y0 + 1.2, z, sx + .45, y0 + 3.4, z + .45, s, "sofa")
            caja(sx + lado * .3 - .15, y0 + 1.2, z, sx + lado * .3 + .15, y0 + 3.4, z + .9, s, "respaldo")
        if REALISTA and recursos:
            recursos.modelo("potted_plant_01", (x_tab + lado * (ancho - .45), y0 + .6, z), alto=.9)
            recursos.modelo("modern_coffee_table_01", (x_tab + lado * (ancho - 2.0), y0 + 2.3, z), giro=90, alto=.42)
        tx = x_tab + lado * .35                                  # la tele, pegada al tabique
        caja(tx - .04, y0 + 1.6, z + .9, tx + .04, y0 + 2.9, z + 1.65, mat("marco_tv", "#111111", ruido=0), "tv")
        caja(tx - lado * .045 - .005, y0 + 1.65, z + .94, tx - lado * .045 + .005, y0 + 2.85, z + 1.61,
             mat("pantalla" + col_tv, col_tv, emite=5, ruido=0), "pantalla")
        caja(tx - .25, y0 + 1.5, z, tx + .25, y0 + 3.0, z + .5, mat("mueble", "#6b5440", ruido=.2), "mueble")
        lp = bpy.data.objects.new("lampara", bpy.data.lights.new("lampara", "POINT"))
        lp.data.energy, lp.data.color, lp.data.shadow_soft_size = 120, (1, .8, .6), .3
        lp.location = (x_tab + lado * ancho * .55, y0 + 2.5, z + alto - .5)
        S.collection.objects.link(lp)
    return dict(enchufe_z=z + .35, enchufe_y=y0 + 4.2)


def enchufe(x, y, z, lado, m_placa=None):
    """placa de enchufe schuko sobre el tabique; lado = -1 (mira a -X) o 1"""
    placa = m_placa or mat("placa", "#f3f1ec", rug=.3, ruido=0)
    hueco = mat("hueco_enchufe", "#2a2a2a", ruido=0)
    caja(x + lado * .06, y - .042, z - .042, x + lado * .07, y + .042, z + .042, placa, "placa")
    cilindro(x + lado * .071, y, z, .02, .004, mat("pozo", "#d8d5cf", ruido=0), eje="X", v=20)
    for dy in (-.0095, .0095):
        cilindro(x + lado * .0735, y + dy, z, .0025, .003, hueco, eje="X", v=8)


def tabique_corte(x_tab, y, z, largo=1.4, alto=.9):
    """tabique de ladrillo hueco cortado por el plano y = y (el corte mira a -Y), con dos cajas de mecanismo
    espalda con espalda cortadas por la mitad. Escala real: 7 cm de ladrillo + 1,2 cm de yeso por cara."""
    cer = mat("ceramica", "#b5603a", ruido=.25, escala_ruido=20)
    hueco = mat("hueco", "#24150e", ruido=0)
    yeso = mat("yeso", "#eee8dc", ruido=.08)
    caja_m = mat("caja_mec", "#3f7fbf", rug=.5, ruido=0)
    dentro = mat("caja_dentro", "#1c3a5a", ruido=0)
    cobre = mat("cobre", "#c87533", rug=.3, metal=1, ruido=0)
    fundas = [mat("funda_az", "#2f5fb0", rug=.5, ruido=0), mat("funda_mar", "#6b4328", rug=.5, ruido=0), mat("funda_am", "#c8b43a", rug=.5, ruido=0)]
    e, ey = .07, .012
    filas = int(alto / .08)
    for r in range(filas):
        bz = z - alto / 2 + r * .08
        k = 0
        by = y - (.125 if r % 2 else 0)
        while by < y + largo:
            y0_, y1_ = max(by, y), min(by + .24, y + largo)
            if y1_ - y0_ > .02 and not (y0_ < y + .05 and abs(bz + .035 - z) < .085):
                caja(x_tab - e / 2, y0_, bz, x_tab + e / 2, y1_, bz + .07, cer, "ladrillo_hueco")
                if y0_ == y:                                    # cara cortada: se ven las perforaciones
                    for hx in (-.022, 0, .022):
                        for hz in (.018, .042):
                            caja(x_tab + hx - .008, y - .0015, bz + hz - .009, x_tab + hx + .008, y + .0005, bz + hz + .009, hueco)
            by += .25
    for lado in (-1, 1):
        caja(x_tab + lado * e / 2, y, z - alto / 2, x_tab + lado * (e / 2 + ey), y + largo, z + alto / 2, yeso, "yeso")
        xa, xb = sorted((x_tab, x_tab + lado * (e / 2 + ey)))
        caja(xa, y, z - .034, xb, y + .034, z + .034, caja_m, "caja_mecanismo")       # 4,2 cm de fondo: llegan al centro
        ia, ib = sorted((x_tab + lado * .004, x_tab + lado * (e / 2 + ey - .004)))
        caja(ia, y - .0015, z - .028, ib, y + .0005, z + .028, dentro)
        enchufe(x_tab + lado * (e / 2 + ey) - lado * .06, y + .042, z, lado)
    for i, f in enumerate(fundas):                              # cables que bajan por dentro del tabique
        cilindro(x_tab + (i - 1) * .011, y + .02, z + .25, .0045, .44, f, v=8)
    return e
