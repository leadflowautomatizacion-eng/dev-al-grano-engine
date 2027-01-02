"""Biblioteca ampliada del canal «Tu casa en España, explicada». Se apoya en piezas.py (materiales y primitivas).
Catálogo (todas en metros, fachada principal mirando a -Y, deterministas):

EDIFICIOS POR ÉPOCA
  bloque_50(...)          corrala/bloque de posguerra: revoco claro, balcones de forja, contraventanas, 4-5 plantas
  bloque_90(...)          ladrillo caravista claro, terrazas corridas, aluminio, 6-8 plantas
  bloque_actual(...)      SATE blanco/gris, grandes ventanales, barandillas de vidrio
  unifamiliar(...)        chalet adosado con tejado a dos aguas y jardín
  tejado(...)             a dos aguas de teja árabe / plano con grava
CONSTRUCCIÓN EN SECCIÓN
  muro_capuchina(...)     ladrillo visto + cámara de aire (con o sin aislante) + tabique interior
  forjado_seccion(...)    viguetas, bovedillas, capa de compresión, solado
  tabique_pladur(...)     montantes de acero, placas de yeso y lana mineral
  aislante(...)           panel de lana mineral o XPS
FONTANERÍA Y SANEAMIENTO
  tuberia(...)            tramo recto de cobre, PVC o plomo; codos con codo(...)
  cisterna_alta(...)      cisterna de techo con cadena (años 50-70)
  vater(...)              inodoro con cisterna baja
  bajante(...)            bajante de PVC o fibrocemento con injertos
  calentador(...)         calentador de gas con salida de humos
ELECTRICIDAD
  cuadro_electrico(...)   cuadro con ICP, diferencial y magnetotérmicos
  cable(...)              manguera por un tubo corrugado
  enchufe / tabique_corte (en piezas.py)
VENTANAS Y CLIMA
  ventana(...)            madera, aluminio sin rotura de puente térmico o PVC con doble vidrio
  radiador(...)           radiador de hierro fundido o aluminio
  aire_acondicionado(...) split interior y máquina exterior
  chimenea(...)           chimenea de obra
HABITACIONES Y MUEBLES
  habitacion(...)         caja de habitación con suelo, paredes, techo y hueco de ventana
  cama, mesa, silla, armario, estanteria, nevera, encimera
EFECTOS (escenas; el montaje añade lo animado encima)
  flecha(...)             flecha 3D (calor, frío, aire, agua)
  mancha_humedad(...)     mancha oscura de humedad/moho en una pared
  termometro(...)         termómetro con nivel
  etiqueta(...)           cartel 3D con texto (Blender Text)
"""
import math
import random

import bpy

from piezas import _rgb, caja, cilindro, mat, mat_ladrillo


# ───────────────────────── edificios por época ─────────────────────────
def _ventanas_fachada(x0, y0, ancho, plantas, alto_planta, z_base, rnd, m_vidrio, m_luz, marco, extra=None):
    n = int(ancho // 3.6)
    for p in range(plantas):
        z = z_base + p * alto_planta
        for k in range(n):
            wx = x0 + (k + .5) * ancho / n
            caja(wx - .7, y0 - .02, z + .85, wx + .7, y0 + .02, z + 2.25, m_luz if rnd.random() < .3 else m_vidrio, "ventana")
            caja(wx - .76, y0 - .05, z + .8, wx + .76, y0 - .01, z + .86, marco, "alfeizar")
            if extra:
                extra(wx, z, k, p)


def bloque_50(x0=0.0, y0=0.0, plantas=4, ancho=14.0, fondo=11.0, alto_planta=3.1, semilla=1, color="#e8d9b5"):
    rnd = random.Random(semilla)
    revoco = mat("revoco50" + color, color, ruido=.3, escala_ruido=3)
    zocalo = mat("zocalo50", "#8c7a63", ruido=.3)
    forja = mat("forja", "#1e1e20", rug=.5, metal=.5, ruido=0)
    contra = mat("contraventana", "#4f6b3e", ruido=.2)
    vidrio, luz = mat("vidrio", "#1c2630", rug=.08), mat("luz_ventana", "#ffd59a", emite=3.0, ruido=0)
    blanco = mat("moldura", "#f4efe4", ruido=.05)
    H = 3.4 + plantas * alto_planta
    x1, y1 = x0 + ancho, y0 + fondo
    caja(x0, y0, 0, x1, y1, H, revoco, "bloque50")
    caja(x0 - .02, y0 - .02, 0, x1 + .02, y0 + .3, 1.0, zocalo, "zocalo")
    caja(x0 - .25, y0 - .25, H, x1 + .25, y0 + .1, H + .3, blanco, "cornisa")

    def balcon(wx, z, k, p):
        caja(wx - .9, y0 - .6, z - .02, wx + .9, y0, z + .1, blanco, "balcon")
        caja(wx - .9, y0 - .62, z + 1.0, wx + .9, y0 - .58, z + 1.04, forja)
        for b in range(14):
            bx = wx - .88 + b * .13
            caja(bx, y0 - .6, z + .1, bx + .018, y0 - .58, z + 1.0, forja)
        for lado in (-1, 1):
            caja(wx + lado * .72 - .32, y0 - .08, z + .8, wx + lado * .72 + .32, y0 - .04, z + 2.3, contra, "contraventana")

    _ventanas_fachada(x0, y0, ancho, plantas, alto_planta, 3.4, rnd, vidrio, luz, blanco, balcon)
    tejado(x0, y0, x1, y1, H + .3, tipo="teja")
    return dict(H=H, x0=x0, x1=x1, y0=y0, y1=y1, alto=alto_planta)


def bloque_90(x0=0.0, y0=0.0, plantas=6, ancho=18.0, fondo=13.0, alto_planta=2.9, semilla=1):
    rnd = random.Random(semilla)
    lad = mat_ladrillo("caravista90", c1="#c99a6b", c2="#d8ad7e", mortero="#e6dccb", escala=4.2)
    alu = mat("aluminio", "#c9ccd0", rug=.35, metal=.7, ruido=0)
    vidrio, luz = mat("vidrio", "#1c2630", rug=.08), mat("luz_ventana", "#ffd59a", emite=3.0, ruido=0)
    hormigon = mat("hormigon", "#cfcac0", ruido=.25, escala_ruido=10)
    H = 3.6 + plantas * alto_planta
    x1, y1 = x0 + ancho, y0 + fondo
    caja(x0, y0, 0, x1, y1, H, lad, "bloque90")
    caja(x0, y0 - .03, 0, x1, y0 + .3, 3.6, hormigon, "bajo90")
    for p in range(plantas):                                   # terrazas corridas con antepecho de obra
        z = 3.6 + p * alto_planta
        caja(x0 + 1, y0 - 1.4, z - .05, x1 - 1, y0, z + .12, hormigon, "terraza")
        caja(x0 + 1, y0 - 1.42, z + .12, x1 - 1, y0 - 1.3, z + .95, lad, "antepecho")
        for k in range(int(ancho // 3)):
            wx = x0 + 1.5 + k * 3
            caja(wx, y0 - .02, z + .2, wx + 2.2, y0 + .02, z + 2.3, luz if rnd.random() < .25 else vidrio, "ventanal")
            caja(wx - .04, y0 - .05, z + .2, wx + 2.24, y0 - .02, z + 2.34, alu, "marco_alu")
    tejado(x0, y0, x1, y1, H, tipo="plano")
    return dict(H=H, x0=x0, x1=x1, y0=y0, y1=y1, alto=alto_planta)


def bloque_actual(x0=0.0, y0=0.0, plantas=6, ancho=20.0, fondo=14.0, alto_planta=3.0, semilla=1):
    rnd = random.Random(semilla)
    sate = mat("sate", "#eeeeec", ruido=.06)
    gris = mat("gris_antracita", "#3d4146", ruido=.05)
    vid_bar = mat("vidrio_barandilla", "#a8c3cf", rug=.05)
    vidrio, luz = mat("vidrio", "#1c2630", rug=.08), mat("luz_ventana", "#ffd59a", emite=3.0, ruido=0)
    madera = mat("lamas", "#a0764a", ruido=.3, escala_ruido=30)
    H = 4 + plantas * alto_planta
    x1, y1 = x0 + ancho, y0 + fondo
    caja(x0, y0, 0, x1, y1, H, sate, "bloque_actual")
    caja(x0, y0 - .02, 0, x1, y0 + .3, 4, gris, "bajo_actual")
    for p in range(plantas):
        z = 4 + p * alto_planta
        caja(x0, y0 - 1.8, z - .1, x1, y0, z + .08, sate, "losa_vuelo")
        caja(x0, y0 - 1.82, z + .08, x1, y0 - 1.78, z + 1.05, vid_bar, "barandilla_vidrio")
        for k in range(int(ancho // 5)):
            wx = x0 + .6 + k * 5
            caja(wx, y0 - .02, z + .1, wx + 3.8, y0 + .02, z + 2.6, luz if rnd.random() < .3 else vidrio, "ventanal")
            caja(wx + 3.9, y0 - .1, z + .1, wx + 4.6, y0 - .02, z + 2.6, madera, "lamas")
    tejado(x0, y0, x1, y1, H, tipo="plano")
    return dict(H=H, x0=x0, x1=x1, y0=y0, y1=y1, alto=alto_planta)


def unifamiliar(x0=0.0, y0=0.0, ancho=7.0, fondo=10.0, plantas=2, color="#f1e8d6", semilla=1):
    revoco = mat("revoco_uni" + color, color, ruido=.25, escala_ruido=3)
    cesped = mat("cesped", "#5d7d38", ruido=.5, escala_ruido=20)
    valla = mat("valla", "#f4f1ea", ruido=.05)
    H = plantas * 2.9
    caja(x0 - 1, y0 - 5, -.05, x0 + ancho + 1, y0 + fondo + 4, .02, cesped, "jardin")
    caja(x0, y0, 0, x0 + ancho, y0 + fondo, H, revoco, "unifamiliar")
    for p in range(plantas):
        for wx in (x0 + 1.6, x0 + ancho - 1.6):
            ventana(wx, y0, p * 2.9 + 1.0, tipo="pvc" if semilla % 2 else "aluminio")
    caja(x0 + ancho / 2 - .5, y0 - .03, 0, x0 + ancho / 2 + .5, y0 + .02, 2.1, mat("puerta", "#6b4a2e", ruido=.2), "puerta")
    caja(x0 - 1, y0 - 5, 0, x0 + ancho + 1, y0 - 4.95, 1.0, valla, "valla")
    tejado(x0, y0, x0 + ancho, y0 + fondo, H, tipo="teja", eje="Y")
    return dict(H=H)


def tejado(x0, y0, x1, y1, z, tipo="teja", eje="X", pendiente=.5):
    """tipo: teja (dos aguas, teja árabe), plano (grava y peto)"""
    if tipo == "plano":
        grava = mat("grava", "#9b958a", ruido=.6, escala_ruido=80)
        peto = mat("peto", "#d9d2c3", ruido=.1)
        caja(x0, y0, z, x1, y1, z + .08, grava, "cubierta_plana")
        for a, b, c_, d_ in ((x0, y0, x1, y0 + .25), (x0, y1 - .25, x1, y1), (x0, y0, x0 + .25, y1), (x1 - .25, y0, x1, y1)):
            caja(a, b, z, c_, d_, z + 1.0, peto, "peto")
        return
    teja = bpy.data.materials.get("teja") or _mat_teja()
    if eje == "X":
        ym, h = (y0 + y1) / 2, (y1 - y0) / 2 * pendiente
        v = [(x0 - .3, y0 - .4, z), (x1 + .3, y0 - .4, z), (x1 + .3, ym, z + h), (x0 - .3, ym, z + h),
             (x0 - .3, y1 + .4, z), (x1 + .3, y1 + .4, z)]
        f = [(0, 1, 2, 3), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)]
    else:
        xm, h = (x0 + x1) / 2, (x1 - x0) / 2 * pendiente
        v = [(x0 - .4, y0 - .3, z), (x0 - .4, y1 + .3, z), (xm, y1 + .3, z + h), (xm, y0 - .3, z + h),
             (x1 + .4, y0 - .3, z), (x1 + .4, y1 + .3, z)]
        f = [(0, 3, 2, 1), (3, 4, 5, 2), (0, 4, 3), (1, 2, 5)]
    me = bpy.data.meshes.new("tejado")
    me.from_pydata(v, [], f)
    me.materials.append(teja)
    o = bpy.data.objects.new("tejado", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _mat_teja():
    m = bpy.data.materials.new("teja")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = .85
    w = nt.nodes.new("ShaderNodeTexWave")
    w.inputs["Scale"].default_value = 18
    w.wave_type = "BANDS"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*_rgb("#8e3f22"), 1)
    ramp.color_ramp.elements[1].color = (*_rgb("#c0643a"), 1)
    co = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(co.outputs["Object"], w.inputs["Vector"])
    nt.links.new(w.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .5
    nt.links.new(w.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


# ───────────────────────── construcción en sección ─────────────────────────
def muro_capuchina(x, y0, y1, z0, z1, aislante_cm=0, camara_cm=5):
    """Muro visto en sección (corte en y = y0): de fuera (x) hacia dentro (+X).
    ladrillo visto 11,5 cm + cámara + (aislante) + tabique 7 cm + yeso 1,5 cm. Devuelve el x de la cara interior."""
    lad = mat_ladrillo()
    cer = mat("ceramica", "#b5603a", ruido=.25, escala_ruido=20)
    yeso = mat("yeso", "#eee8dc", ruido=.08)
    xa = x
    caja(xa, y0, z0, xa + .115, y1, z1, lad, "hoja_exterior")
    xa += .115
    if aislante_cm:
        aislante(xa, y0, y1, z0, z1, aislante_cm / 100)
        xa += aislante_cm / 100
    xa += max(0, camara_cm - aislante_cm) / 100                # lo que queda de cámara de aire
    caja(xa, y0, z0, xa + .07, y1, z1, cer, "hoja_interior")
    xa += .07
    caja(xa, y0, z0, xa + .015, y1, z1, yeso, "enlucido")
    return xa + .015


def aislante(x, y0, y1, z0, z1, e, tipo="lana"):
    m = mat("lana", "#e9c84a", rug=1, ruido=.6, escala_ruido=90) if tipo == "lana" else mat("xps", "#8fb8de", rug=.6, ruido=.1)
    return caja(x, y0, z0, x + e, y1, z1, m, "aislante_" + tipo)


def forjado_seccion(x0, x1, y0, y1, z, canto=.30, solado="terrazo"):
    """forjado unidireccional visto en corte: viguetas cada 70 cm, bovedillas, capa de compresión, mortero y solado"""
    horm = mat("hormigon", "#cfcac0", ruido=.25, escala_ruido=10)
    bov = mat("bovedilla", "#b0603a", ruido=.3, escala_ruido=15)
    mort = mat("mortero", "#a9a196", ruido=.3, escala_ruido=30)
    sol = mat("terrazo", "#cfc6b6", rug=.35, ruido=.5, escala_ruido=60) if solado == "terrazo" else mat("parquet", "#a27a4e", rug=.4, ruido=.4, escala_ruido=25)
    yeso = mat("yeso", "#eee8dc", ruido=.08)
    hb = canto - .05
    x = x0
    while x < x1:
        caja(x, y0, z, x + .12, y1, z + hb, horm, "vigueta")
        caja(x + .12, y0, z + .02, min(x + .70, x1), y1, z + hb, bov, "bovedilla")
        x += .70
    caja(x0, y0, z + hb, x1, y1, z + canto, horm, "capa_compresion")
    caja(x0, y0, z + canto, x1, y1, z + canto + .04, mort, "mortero")
    caja(x0, y0, z + canto + .04, x1, y1, z + canto + .06, sol, "solado")
    caja(x0, y0, z - .015, x1, y1, z, yeso, "techo_yeso")


def tabique_pladur(x, y0, y1, z0, z1, lana=True):
    acero = mat("acero_galv", "#b8bcc0", rug=.4, metal=.8, ruido=0)
    placa = mat("placa_yeso", "#f2f0ea", ruido=.05)
    caja(x - .0625, y0, z0, x - .05, y1, z1, placa, "placa")
    caja(x + .05, y0, z0, x + .0625, y1, z1, placa, "placa")
    y = y0
    while y < y1:
        caja(x - .024, y, z0, x + .024, y + .05, z1, acero, "montante")
        y += .6
    if lana:
        aislante(x - .045, y0, y1, z0, z1, .09)


# ───────────────────────── fontanería ─────────────────────────
MATERIAL_TUBO = {"cobre": ("#c87533", .3, 1), "pvc": ("#d9d9d4", .5, 0), "plomo": ("#6f7378", .6, .6), "hierro": ("#5b4a3c", .7, .3),
                 "multicapa": ("#f1f1ee", .4, 0), "fibrocemento": ("#9a9a92", .9, 0)}


def tuberia(p0, p1, r=.011, tipo="cobre"):
    c, rug, met = MATERIAL_TUBO[tipo]
    m = mat("tubo_" + tipo, c, rug=rug, metal=met, ruido=.1)
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=L, vertices=16,
                                        location=((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (p0[2] + p1[2]) / 2))
    o = bpy.context.object
    o.rotation_mode = "QUATERNION"
    from mathutils import Vector
    o.rotation_quaternion = Vector((dx, dy, dz)).to_track_quat("Z", "Y")
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


def codo(p, r=.011, tipo="cobre"):
    c, rug, met = MATERIAL_TUBO[tipo]
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r * 1.25, location=p, segments=16, ring_count=8)
    o = bpy.context.object
    o.data.materials.append(mat("tubo_" + tipo, c, rug=rug, metal=met, ruido=.1))
    bpy.ops.object.shade_smooth()
    return o


def recorrido(puntos, r=.011, tipo="cobre"):
    """tubería por una lista de puntos, con codos en las esquinas"""
    for a, b in zip(puntos, puntos[1:]):
        tuberia(a, b, r, tipo)
    for p in puntos[1:-1]:
        codo(p, r, tipo)


def vater(x, y, z=0.0, mira=1):
    loza = mat("loza", "#f7f7f4", rug=.15, ruido=0)
    cilindro(x, y, z + .2, .17, .4, loza, v=28)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.22, location=(x + mira * .12, y, z + .4), segments=28, ring_count=14)
    o = bpy.context.object
    o.scale = (1.2, .85, .3)
    o.data.materials.append(loza)
    bpy.ops.object.shade_smooth()
    caja(x + mira * .12 - .2, y - .19, z + .45, x + mira * .12 + .26, y + .19, z + .48, mat("tapa_wc", "#fbfbf8", rug=.2, ruido=0), "tapa")


def cisterna_alta(x, y, z_techo=2.6, pared_x=None, tubo="plomo"):
    """cisterna de hierro fundido o loza colgada a 2 m, con tubo de bajada y cadena (típica hasta los 70)"""
    hierro = mat("cisterna_hierro", "#3a3f44", rug=.5, metal=.4, ruido=.15)
    cadena = mat("cadena", "#c9b26a", rug=.3, metal=1, ruido=0)
    zc = z_techo - .55
    caja(x - .22, y - .12, zc, x + .22, y + .12, zc + .3, hierro, "cisterna")
    tuberia((x, y, zc), (x + .12, y, .5), r=.02, tipo=tubo)
    for i in range(14):
        cilindro(x + .16, y + .13, zc - .05 - i * .06, .006, .05, cadena, v=6)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.03, location=(x + .16, y + .13, zc - .9), segments=10, ring_count=6)
    bpy.context.object.data.materials.append(mat("tirador", "#f1efe8", ruido=0))


def bajante(x, y, z0, z1, tipo="pvc", r=.055, injertos=()):
    tuberia((x, y, z0), (x, y, z1), r=r, tipo=tipo)
    for zi in injertos:
        tuberia((x, y, zi), (x + .5, y, zi + .06), r=r * .6, tipo=tipo)


def calentador(x, y, z=1.4):
    blanco = mat("chapa_blanca", "#f2f2ee", rug=.3, ruido=0)
    caja(x - .18, y - .12, z, x + .18, y + .12, z + .6, blanco, "calentador")
    caja(x - .06, y - .125, z + .12, x + .06, y - .12, z + .18, mat("visor_llama", "#2b6fd6", emite=4, ruido=0), "visor")
    tuberia((x, y, z + .6), (x, y, z + 1.0), r=.05, tipo="hierro")
    tuberia((x, y, z + 1.0), (x, y + .6, z + 1.0), r=.05, tipo="hierro")


# ───────────────────────── electricidad ─────────────────────────
def cuadro_electrico(x, y, z=1.7, modulos=8, antiguo=False):
    caja_m = mat("cuadro", "#efeee9" if not antiguo else "#5a5a55", rug=.4, ruido=0)
    palanca = mat("palanca", "#1d1d1d", ruido=0)
    caja(x - .03, y - .02 - modulos * .018, z - .2, x, y + .02 + modulos * .018, z + .2, caja_m, "cuadro")
    for i in range(modulos):
        yy = y - modulos * .018 + i * .036 + .018
        caja(x - .045, yy - .016, z - .06, x - .03, yy + .016, z + .06, mat("modulo", "#f7f7f5", ruido=0), "automatico")
        caja(x - .06, yy - .006, z - .005, x - .045, yy + .006, z + .025, palanca, "palanca")
        if i == 0:
            caja(x - .046, yy - .016, z + .06, x - .031, yy + .016, z + .09, mat("icp", "#c8402c", ruido=0), "icp")


def cable(p0, p1, color="#2f5fb0", r=.006, corrugado=True):
    if corrugado:
        tuberia(p0, p1, r=r * 3, tipo="pvc")
    c = mat("funda_" + color, color, rug=.5, ruido=0)
    o = tuberia(p0, p1, r=r)
    o.data.materials.clear()
    o.data.materials.append(c)
    return o


# ───────────────────────── ventanas y clima ─────────────────────────
def ventana(x, y, z, ancho=1.2, alto=1.3, tipo="aluminio", abierta=0.0):
    """tipo: madera (vidrio simple), aluminio (sin rotura de puente térmico), pvc (doble vidrio)"""
    marco = {"madera": mat("marco_madera", "#7a5232", ruido=.35, escala_ruido=25), "aluminio": mat("aluminio", "#c9ccd0", rug=.35, metal=.7, ruido=0),
             "pvc": mat("pvc_blanco", "#f4f4f0", rug=.3, ruido=0)}[tipo]
    vid = mat("vidrio_ventana", "#8fb3c4", rug=.05, ruido=0)
    g = {"madera": .06, "aluminio": .04, "pvc": .08}[tipo]
    caja(x - ancho / 2, y - .04, z, x + ancho / 2, y + .04, z + g, marco, "marco")
    caja(x - ancho / 2, y - .04, z + alto - g, x + ancho / 2, y + .04, z + alto, marco, "marco")
    caja(x - ancho / 2, y - .04, z, x - ancho / 2 + g, y + .04, z + alto, marco, "marco")
    caja(x + ancho / 2 - g, y - .04, z, x + ancho / 2, y + .04, z + alto, marco, "marco")
    caja(x - g / 2, y - .04, z, x + g / 2, y + .04, z + alto, marco, "marco")
    hojas = 2 if tipo == "pvc" else 1
    for lado in (-1, 1):
        cx = x + lado * ancho / 4 + (abierta * ancho / 4 if lado < 0 else 0)
        for k in range(hojas):
            yy = -.01 + k * .018
            caja(cx - ancho / 4 + g / 2, y + yy - .003, z + g, cx + ancho / 4 - g / 2, y + yy + .003, z + alto - g, vid, "vidrio")


def radiador(x, y, z=.15, elementos=10, tipo="hierro"):
    m = mat("rad_hierro", "#e9e4d6", rug=.5, metal=.2, ruido=.1) if tipo == "hierro" else mat("rad_alu", "#f4f4f2", rug=.3, metal=.3, ruido=0)
    paso = .06 if tipo == "hierro" else .08
    for i in range(elementos):
        caja(x + i * paso, y - .04, z, x + i * paso + paso * .8, y + .04, z + .6, m, "elemento")
    tuberia((x - .05, y, z + .05), (x + elementos * paso + .05, y, z + .05), r=.012, tipo="cobre")


def aire_acondicionado(x, y, z=2.2, exterior=None):
    b = mat("split", "#f6f6f4", rug=.3, ruido=0)
    caja(x - .45, y - .12, z, x + .45, y, z + .3, b, "split")
    caja(x - .4, y - .125, z + .02, x + .4, y - .12, z + .06, mat("rejilla", "#9a9a9a", ruido=0), "rejilla")
    if exterior:
        ex, ey, ez = exterior
        caja(ex - .4, ey - .3, ez, ex + .4, ey, ez + .6, mat("condensadora", "#e1e1dc", ruido=.05), "condensadora")
        cilindro(ex, ey - .305, ez + .3, .22, .01, mat("ventilador", "#2a2a2a", ruido=0), eje="Y")


def chimenea(x, y, z=0.0):
    lad = mat_ladrillo("chim", c1="#9b5a3a", c2="#b06a45", escala=7)
    caja(x - .8, y, z, x + .8, y + .5, z + 1.2, lad, "hogar")
    caja(x - .5, y - .01, z + .1, x + .5, y + .3, z + .9, mat("hollin", "#141110", ruido=0), "boca")
    caja(x - .9, y - .05, z + 1.2, x + .9, y + .55, z + 1.3, mat("repisa", "#e9e3d6", ruido=0), "repisa")
    caja(x - .3, y + .1, z + 1.3, x + .3, y + .5, z + 2.7, mat("campana", "#eee8dc", ruido=.05), "campana")


# ───────────────────────── habitaciones y muebles ─────────────────────────
def habitacion(x0, y0, z0, ancho=4.0, fondo=3.5, alto=2.6, pared="#ece6da", suelo="terrazo", abierta="-Y"):
    """caja de habitación abierta por un lado (para ver dentro): abierta = -Y (por defecto), +X o -X"""
    mp = mat("pared_" + pared, pared, ruido=.06)
    ms = mat("terrazo", "#cfc6b6", rug=.35, ruido=.5, escala_ruido=60) if suelo == "terrazo" else mat("parquet", "#a27a4e", rug=.4, ruido=.4, escala_ruido=25)
    x1, y1 = x0 + ancho, y0 + fondo
    caja(x0, y0, z0 - .05, x1, y1, z0, ms, "suelo_hab")
    caja(x0, y0, z0 + alto, x1, y1, z0 + alto + .05, mat("techo_hab", "#f3efe7", ruido=.04), "techo_hab")
    caja(x0, y1, z0, x1, y1 + .1, z0 + alto, mp, "pared_fondo")
    if abierta != "-X":
        caja(x0 - .1, y0, z0, x0, y1, z0 + alto, mp, "pared_izq")
    if abierta != "+X":
        caja(x1, y0, z0, x1 + .1, y1, z0 + alto, mp, "pared_der")
    l = bpy.data.objects.new("luz_hab", bpy.data.lights.new("luz_hab", "POINT"))
    l.data.energy, l.data.color, l.data.shadow_soft_size = 150, (1, .85, .68), .4
    l.location = ((x0 + x1) / 2, (y0 + y1) / 2, z0 + alto - .4)
    bpy.context.scene.collection.objects.link(l)
    return dict(x0=x0, x1=x1, y0=y0, y1=y1, z0=z0, alto=alto)


def cama(x, y, z=0.0, ancho=1.5, largo=2.0, color="#8aa1b5"):
    madera = mat("madera_mueble", "#7b5a3c", ruido=.3, escala_ruido=20)
    caja(x - ancho / 2, y, z, x + ancho / 2, y + largo, z + .35, madera, "somier")
    caja(x - ancho / 2 + .03, y + .03, z + .35, x + ancho / 2 - .03, y + largo - .03, z + .55, mat("colchon" + color, color, ruido=.15), "colchon")
    caja(x - ancho / 2, y + largo - .05, z, x + ancho / 2, y + largo + .03, z + 1.0, madera, "cabecero")


def mesa(x, y, z=0.0, ancho=1.2, fondo=.8):
    m = mat("madera_mueble", "#7b5a3c", ruido=.3, escala_ruido=20)
    caja(x - ancho / 2, y - fondo / 2, z + .72, x + ancho / 2, y + fondo / 2, z + .76, m, "tablero")
    for dx in (-1, 1):
        for dy in (-1, 1):
            caja(x + dx * (ancho / 2 - .06) - .025, y + dy * (fondo / 2 - .06) - .025, z, x + dx * (ancho / 2 - .06) + .025, y + dy * (fondo / 2 - .06) + .025, z + .72, m, "pata")


def silla(x, y, z=0.0, mira=1):
    m = mat("madera_mueble", "#7b5a3c", ruido=.3, escala_ruido=20)
    caja(x - .22, y - .22, z + .44, x + .22, y + .22, z + .48, m, "asiento")
    for dx in (-1, 1):
        for dy in (-1, 1):
            caja(x + dx * .19 - .02, y + dy * .19 - .02, z, x + dx * .19 + .02, y + dy * .19 + .02, z + .44, m, "pata")
    caja(x - .22, y - mira * .22 - .02, z + .48, x + .22, y - mira * .22 + .02, z + .95, m, "respaldo")


def armario(x, y, z=0.0, ancho=1.6, alto=2.3):
    m = mat("armario", "#e9e2d4", ruido=.05)
    caja(x - ancho / 2, y, z, x + ancho / 2, y + .6, z + alto, m, "armario")
    for i in range(int(ancho // .5)):
        caja(x - ancho / 2 + i * .5 + .4, y - .02, z + 1.0, x - ancho / 2 + i * .5 + .42, y, z + 1.2, mat("tirador_met", "#b8b8b8", metal=1, ruido=0), "tirador")


def estanteria(x, y, z=0.0, ancho=1.0, alto=1.8, baldas=5):
    m = mat("madera_mueble", "#7b5a3c", ruido=.3, escala_ruido=20)
    for i in range(baldas):
        caja(x - ancho / 2, y, z + i * alto / (baldas - 1), x + ancho / 2, y + .3, z + i * alto / (baldas - 1) + .025, m, "balda")
    for dx in (-1, 1):
        caja(x + dx * ancho / 2 - .012, y, z, x + dx * ancho / 2 + .012, y + .3, z + alto, m, "lateral")


def nevera(x, y, z=0.0):
    m = mat("nevera", "#f0f0ee", rug=.25, ruido=0)
    caja(x - .3, y, z, x + .3, y + .62, z + 1.85, m, "nevera")
    caja(x - .3, y - .005, z + 1.2, x + .3, y, z + 1.21, mat("junta", "#9a9a9a", ruido=0), "junta")


def encimera(x0, x1, y, z=0.0):
    mueble = mat("mueble_cocina", "#d9cbb2", ruido=.08)
    caja(x0, y, z + .1, x1, y + .6, z + .86, mueble, "bajo_cocina")
    caja(x0 - .02, y - .02, z + .86, x1 + .02, y + .62, z + .9, mat("encimera", "#3c3a37", rug=.3, ruido=.3, escala_ruido=40), "encimera")


# ───────────────────────── efectos ─────────────────────────
COLOR_EFECTO = {"calor": "#ff6a3d", "frio": "#4fb6ff", "aire": "#d8f1ff", "agua": "#2f8fe0", "ruido": "#ffb45a", "ok": "#4cd07d", "mal": "#e5484d"}


def flecha(p0, p1, tipo="calor", r=.05):
    m = mat("flecha_" + tipo, COLOR_EFECTO[tipo], emite=2.5, ruido=0)
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    from mathutils import Vector
    q = Vector((dx, dy, dz)).to_track_quat("Z", "Y")
    k = (L - r * 4) / L
    pm = (p0[0] + dx * k / 2, p0[1] + dy * k / 2, p0[2] + dz * k / 2)
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=L * k, vertices=16, location=pm)
    o = bpy.context.object
    o.rotation_mode, o.rotation_quaternion = "QUATERNION", q
    o.data.materials.append(m)
    pc = (p0[0] + dx * (k + (1 - k) / 2), p0[1] + dy * (k + (1 - k) / 2), p0[2] + dz * (k + (1 - k) / 2))
    bpy.ops.mesh.primitive_cone_add(radius1=r * 2.4, depth=r * 4, vertices=16, location=pc)
    c = bpy.context.object
    c.rotation_mode, c.rotation_quaternion = "QUATERNION", q
    c.data.materials.append(m)
    return o, c


def mancha_humedad(x, y, z, r=.5, lado=-1, semilla=0):
    """manchas de humedad sobre una pared que mira a `lado` en X"""
    rnd = random.Random(semilla)
    m = mat("humedad", "#5a5a3c", rug=.9, ruido=.6, escala_ruido=12)
    moho = mat("moho", "#2d3325", rug=1, ruido=.6, escala_ruido=40)
    for i in range(9):
        rr = r * rnd.uniform(.3, .8)
        bpy.ops.mesh.primitive_cylinder_add(radius=rr, depth=.004, vertices=24,
                                            location=(x + lado * (.002 + i * .0004), y + rnd.uniform(-r, r) * .7, z + rnd.uniform(-r, r) * .5),
                                            rotation=(0, math.pi / 2, 0))
        o = bpy.context.object
        o.scale = (1, rnd.uniform(.6, 1.3), 1)
        o.data.materials.append(moho if i % 3 == 0 else m)


def termometro(x, y, z, nivel=.5, alto=.6, tipo="calor"):
    vidrio = mat("vidrio_termo", "#e8f2f6", rug=.05, ruido=0)
    liquido = mat("liquido_" + tipo, COLOR_EFECTO[tipo], emite=1.5, ruido=0)
    cilindro(x, y, z + alto / 2, .035, alto, vidrio, v=20)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.06, location=(x, y, z), segments=20, ring_count=10)
    bpy.context.object.data.materials.append(liquido)
    cilindro(x, y, z + alto * nivel / 2, .018, alto * nivel, liquido, v=12)


def etiqueta(texto, x, y, z, tam=.3, color="#f6f1e7", mira_a=(0, -1, 0), fondo="#1b2433"):
    """cartel 3D con texto (Blender Text) y placa de fondo"""
    bpy.ops.object.text_add(location=(x, y - .011, z))
    t = bpy.context.object
    t.data.body = texto
    t.data.size = tam
    t.data.align_x, t.data.align_y = "CENTER", "CENTER"
    t.data.extrude = .005
    t.rotation_euler = (math.pi / 2, 0, 0)
    t.data.materials.append(mat("texto_" + color, color, emite=1.2, ruido=0))
    ancho = len(texto) * tam * .62 + tam
    caja(x - ancho / 2, y - .01, z - tam * .8, x + ancho / 2, y + .01, z + tam * .8, mat("placa_" + fondo, fondo, ruido=0), "placa_etiqueta")
    return t
