"""Lo que tiene cualquier casa, por código y animado: canalón con bajante (con agua), toldo que sale y se recoge,
ventana de aluminio corredera que se abre, rejas, puerta de garaje seccional que sube, radiador, caldera de pared
con la llama encendida, estufa de leña / pellets, brasero bajo la mesa camilla y chimenea con fuego.
Animaciones en bucle exacto de B fotogramas."""
import math
import random

import bpy

from piezas import caja, cilindro, mat, _rgb
from maquinaria import barra, biselar, pivote, _curvas
from vivienda import _vidrio


def M():
    return dict(
        alu=mat("eq_aluminio", "#d9dcdf", rug=.3, metal=.85, ruido=.05),
        alu_os=mat("eq_aluminio_oscuro", "#3a3d40", rug=.35, metal=.7, ruido=.05),
        blanco=mat("eq_blanco", "#f2f2ef", rug=.4, ruido=.04),
        hierro=mat("eq_hierro", "#1e1f21", rug=.5, metal=.7, ruido=.15),
        zinc=mat("eq_zinc", "#9aa3a8", rug=.35, metal=.8, ruido=.1),
        lona=mat("eq_lona", "#2f7d6b", rug=.85, ruido=.15, escala_ruido=30),
        lona2=mat("eq_lona_raya", "#efe8d8", rug=.85, ruido=.15, escala_ruido=30),
        ladrillo_ref=mat("eq_refractario", "#6e3524", rug=.9, ruido=.4, escala_ruido=10),
        piedra=mat("eq_piedra", "#9b948a", rug=.9, ruido=.5, escala_ruido=4),
        madera=mat("eq_madera", "#7a5232", rug=.6, ruido=.4, escala_ruido=25),
        tela=mat("eq_faldas", "#8a2f2a", rug=.95, ruido=.3, escala_ruido=40),
        negro=mat("eq_negro", "#121212", rug=.6),
        leña=mat("eq_lena", "#4a3322", rug=.9, ruido=.6, escala_ruido=15),
        brasa=mat("eq_brasa", "#ff4a10", emite=8, ruido=.6, escala_ruido=18),
        agua=mat("eq_agua", "#bfe9ff", rug=.05, emite=.4, ruido=0),
        led=mat("eq_led", "#7fd3ff", emite=5, ruido=0),
        vidrio=_vidrio("eq_vidrio", "#d4e6ee", .03),
    )


def _lineal(o):
    for fc in _curvas(o):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def _llama_mat(nombre="llama", color="#ff8a1c", fuerza=14):
    m = bpy.data.materials.get(nombre)
    if m:
        return m
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*_rgb(color), 1)
    em.inputs["Strength"].default_value = fuerza
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = .35
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Facing"], mx.inputs["Fac"])
    nt.links.new(em.outputs[0], mx.inputs[1])                     # centro de la llama opaco, bordes transparentes
    nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return m


def fuego(x, y, z, ancho=.6, fondo=.3, alto=.45, n=9, B=120, semilla=1, luz=120.0, azul=False):
    """llamas que bailan (conos emisivos con escala en seno, bucle exacto) + luz que parpadea"""
    rnd = random.Random(semilla)
    m = _llama_mat("llama_azul", "#2f7dff", 1.6) if azul else _llama_mat("llama", "#ff3000", 1.6)
    m2 = _llama_mat("llama_amarilla", "#ffa000", 2.2)
    raiz = pivote("fuego", (x, y, z))
    for k in range(n):
        h = alto * rnd.uniform(.55, 1.0)
        bpy.ops.mesh.primitive_cone_add(radius1=ancho / n * rnd.uniform(1.2, 2.0), radius2=0, depth=h, vertices=12,
                                        location=(rnd.uniform(-ancho / 2, ancho / 2) * .85, rnd.uniform(-fondo / 2, fondo / 2) * .7, h / 2))
        o = bpy.context.object
        o.data.materials.append(m2 if (k % 3 == 0 and not azul) else m)
        bpy.ops.object.shade_smooth()
        o.parent = raiz
        o.rotation_mode = "XYZ"
        f1, f2, ph = rnd.choice((2, 3, 4)), rnd.choice((5, 6, 7)), rnd.random()
        for f in range(1, B + 2, 2):
            u = 2 * math.pi * (f - 1) / B
            s = .75 + .2 * math.sin(f1 * u + ph * 6.28) + .1 * math.sin(f2 * u + ph * 3)
            o.scale = (1 + .1 * math.sin(f2 * u), 1, s)
            o.rotation_euler.y = .12 * math.sin(f1 * u + ph * 5)
            o.keyframe_insert("scale", frame=f)
            o.keyframe_insert("rotation_euler", index=1, frame=f)
        _lineal(o)
    l = bpy.data.objects.new("luz_fuego", bpy.data.lights.new("luz_fuego", "POINT"))
    l.data.color = _rgb("#9ac8ff") if azul else _rgb("#ff9a40")
    l.data.shadow_soft_size = .2
    bpy.context.scene.collection.objects.link(l)
    l.parent = raiz
    l.location = (0, -fondo, alto * .6)
    for f in range(1, B + 2, 2):
        u = 2 * math.pi * (f - 1) / B
        l.data.energy = luz * (1 + .18 * math.sin(3 * u) + .1 * math.sin(7 * u + 1))
        l.data.keyframe_insert("energy", frame=f)
    return raiz


# ───────────────────────── fachada ─────────────────────────
def canalon(x0, x1, y, z, bajante_x=None, z_suelo=0.0, B=120, agua=True):
    """canalón de zinc media caña a lo largo de X en el alero (y = línea de fachada) y bajante hasta el suelo"""
    m = M()
    bpy.ops.mesh.primitive_cylinder_add(radius=.08, depth=x1 - x0, vertices=24, location=((x0 + x1) / 2, y - .09, z), rotation=(0, math.pi / 2, 0))
    o = bpy.context.object
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for v in o.data.vertices:                                      # media caña: los de arriba se bajan al centro
        if v.co.x < 0:
            v.co.x = 0
    o.modifiers.new("grosor", "SOLIDIFY").thickness = .006
    o.data.materials.append(m["zinc"])
    for xx in (x0 + .3, (x0 + x1) / 2, x1 - .3):                   # ganchos
        barra((xx, y, z + .05), (xx, y - .17, z - .02), .008, m["zinc"])
    bx = bajante_x if bajante_x is not None else x1 - .4
    cilindro(bx, y - .09, z - .12, .045, .16, m["zinc"])
    barra((bx, y - .09, z - .2), (bx, y - .06, z - .45), .045, m["zinc"])
    cilindro(bx, y - .06, (z - .45 + z_suelo + .25) / 2, .045, z - .45 - z_suelo - .25, m["zinc"])
    for zz in (z_suelo + 1.0, (z + z_suelo) / 2, z - .8):         # abrazaderas
        caja(bx - .06, y - .12, zz - .02, bx + .06, y, zz + .02, m["zinc"], "abrazadera")
    barra((bx, y - .06, z_suelo + .3), (bx, y - .22, z_suelo + .12), .045, m["zinc"])      # codo de salida
    if agua:                                                       # chorro que sale del codo
        for k in range(14):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=.025, segments=8, ring_count=5)
            g = bpy.context.object
            g.data.materials.append(m["agua"])
            for f in range(1, B + 2, 2):
                s = ((f - 1) / B * 8 + k / 14) % 1
                t = s * .22
                g.location = (bx, y - .24 - .9 * t, z_suelo + .1 - 4.9 * t * t)
                g.keyframe_insert("location", frame=f)
            _lineal(g)
        caja(bx - .3, y - .6, z_suelo - .005, bx + .3, y - .2, z_suelo + .003, mat("charco", "#52646d", rug=.02, metal=.3), "charco")


def toldo(x0, x1, y, z, salida=2.2, B=120, rayas=True, anima=True):
    """toldo de brazos extensibles: la lona sale de la caja y se recoge (bucle). Fachada en y, sale hacia -Y"""
    m = M()
    caja(x0 - .05, y - .22, z - .1, x1 + .05, y, z + .12, m["alu"], "cofre_toldo")
    barra_carga = pivote("barra_toldo", (0, y - .2, z - .05))
    caja(x0, -.05, -.06, x1, .05, .04, m["alu"], "barra_carga").parent = barra_carga
    n = 8 if rayas else 1
    w = (x1 - x0) / n
    lonas = []
    for k in range(n):                                             # la lona: franjas que se estiran con la barra
        bpy.ops.mesh.primitive_plane_add(size=1)
        o = bpy.context.object
        for v in o.data.vertices:
            v.co.x = x0 + k * w + (v.co.x + .5) * w
            v.co.y = (v.co.y + .5)                                  # de 0 (barra) a 1 (cofre)
            v.co.z = 0
        o.location = (0, 0, 0)
        o.data.materials.append(m["lona"] if k % 2 == 0 else m["lona2"])
        o.modifiers.new("grosor", "SOLIDIFY").thickness = .004
        lonas.append(o)
        hk = o.shape_key_add(name="base")
        hk.interpolation = "KEY_LINEAR"
        ab = o.shape_key_add(name="abierto")
        for i, v in enumerate(o.data.vertices):
            ab.data[i].co = (v.co.x, y - .2 - salida * (1 - v.co.y) * .94, z - .05 - salida * .36 * (1 - v.co.y))
            hk.data[i].co = (v.co.x, y - .2 - .03 * (1 - v.co.y), z - .05)
    bl = pivote("brazos_toldo", (0, 0, 0))
    claves = range(1, B + 2, 4)
    for f in claves:
        u = (f - 1) / B
        s = .5 - .5 * math.cos(2 * math.pi * u) if anima else 1.0
        s = min(1, max(0, (s - .05) / .9))
        for o in lonas:
            o.data.shape_keys.key_blocks["abierto"].value = s
            o.data.shape_keys.key_blocks["abierto"].keyframe_insert("value", frame=f)
        barra_carga.location = (0, y - .2 - salida * .94 * s, z - .05 - salida * .36 * s)
        barra_carga.keyframe_insert("location", frame=f)
    for xa in (x0 + .15, x1 - .15):                                # brazos articulados que siguen a la barra
        for lado in range(2):
            b = barra((0, 0, 0), (0, 0, 1), .018, m["alu"])
            b.name = "brazo_toldo"
            for f in claves:
                u = (f - 1) / B
                s = .5 - .5 * math.cos(2 * math.pi * u) if anima else 1.0
                s = min(1, max(0, (s - .05) / .9))
                p0 = (xa, y - .15, z - .1)
                p2 = (xa + (.0 if lado == 0 else 0), y - .2 - salida * .94 * s, z - .05 - salida * .36 * s)
                codo = ((p0[0] + p2[0]) / 2 + (-.5 if xa < (x0 + x1) / 2 else .5) * (1 - s) * .0 + (.35 if xa < (x0 + x1) / 2 else -.35) * (1 - s * .6),
                        (p0[1] + p2[1]) / 2, (p0[2] + p2[2]) / 2 - .05)
                a, c = (p0, codo) if lado == 0 else (codo, p2)
                from mathutils import Vector
                d = Vector(c) - Vector(a)
                b.location = (Vector(a) + Vector(c)) / 2
                b.rotation_mode = "QUATERNION"
                b.rotation_quaternion = d.to_track_quat("Z", "Y")
                b.scale = (1, 1, max(.01, d.length))
                b.keyframe_insert("location", frame=f)
                b.keyframe_insert("rotation_quaternion", frame=f)
                b.keyframe_insert("scale", frame=f)
    return barra_carga


def ventana_aluminio(x0, x1, y, z0, z1, B=120, abre=True, reja=False, persiana=True, oscuro=False):
    """ventana corredera de aluminio de dos hojas con cristal (la derecha se abre y se cierra), alféizar, persiana
    en su cajón y, si se pide, reja de forja"""
    m = M()
    al = m["alu_os"] if oscuro else m["alu"]
    caja(x0 - .06, y - .05, z0 - .06, x1 + .06, y + .02, z0, al, "marco_inf")
    caja(x0 - .06, y - .05, z1, x1 + .06, y + .02, z1 + .06, al, "marco_sup")
    caja(x0 - .06, y - .05, z0, x0, y + .02, z1, al, "marco_izq")
    caja(x1, y - .05, z0, x1 + .06, y + .02, z1, al, "marco_der")
    caja(x0 - .12, y - .25, z0 - .1, x1 + .12, y, z0 - .04, mat("alfeizar", "#cfc9bd", rug=.5), "alfeizar")
    w = (x1 - x0) / 2
    hojas = []
    for k in range(2):
        h = pivote(f"hoja{k}", (x0 + k * w, y - .012 - .022 * k, z0))
        for a in ((0, 0, w + .02, .05), (0, z1 - z0 - .05, w + .02, z1 - z0), (0, 0, .05, z1 - z0), (w - .03, 0, w + .02, z1 - z0)):
            caja(a[0], -.012, a[1], a[2], .012, a[3], al, "perfil_hoja").parent = h
        caja(.05, -.004, .05, w - .03, .004, z1 - z0 - .05, m["vidrio"], "cristal").parent = h
        caja(w - .07 if k == 0 else .06, -.03, (z1 - z0) * .45, (w - .05) if k == 0 else .08, -.012, (z1 - z0) * .58, m["negro"], "tirador").parent = h
        hojas.append(h)
    if abre:
        for f in range(1, B + 2, 4):
            u = (f - 1) / B
            s = min(1, max(0, ((.5 - .5 * math.cos(2 * math.pi * u)) - .1) / .8))
            hojas[1].location.x = x0 + w - (w - .08) * s
            hojas[1].keyframe_insert("location", index=0, frame=f)
    if persiana:
        caja(x0 - .06, y - .06, z1 + .06, x1 + .06, y + .2, z1 + .32, m["blanco"], "cajon_persiana")
        for k in range(3):
            caja(x0, y - .05, z1 - .04 - k * .045, x1, y - .03, z1 - k * .045, m["blanco"], "lama_persiana")
    if reja:
        rx0, rx1 = x0 - .02, x1 + .02
        caja(rx0, y - .22, z0 - .02, rx1, y - .2, z0 + .02, m["hierro"], "reja")
        caja(rx0, y - .22, z1 - .02, rx1, y - .2, z1 + .02, m["hierro"], "reja")
        caja(rx0, y - .22, (z0 + z1) / 2 - .015, rx1, y - .2, (z0 + z1) / 2 + .015, m["hierro"], "reja")
        n = max(3, int((x1 - x0) / .12))
        for k in range(n + 1):
            xx = rx0 + k * (rx1 - rx0) / n
            cilindro(xx, y - .21, (z0 + z1) / 2, .011, z1 - z0, m["hierro"], v=8)
        for k in range(n):                                          # volutas sencillas arriba
            xx = rx0 + (k + .5) * (rx1 - rx0) / n
            bpy.ops.mesh.primitive_torus_add(major_radius=.045, minor_radius=.007, location=(xx, y - .21, z1 - .06), rotation=(math.pi / 2, 0, 0))
            bpy.context.object.data.materials.append(m["hierro"])
        for zz in (z0 + .1, z1 - .1):
            for xx in (rx0, rx1):
                barra((xx, y - .21, zz), (xx, y, zz), .012, m["hierro"])
    return hojas


def garaje(x0, x1, y, alto=2.4, B=120, anima=True, fondo=6.0, coche=True):
    """hueco de garaje con puerta seccional que sube por sus guías (paneles que giran al entrar en el techo),
    motor en el techo, fotocélulas y luz ámbar"""
    m = M()
    ancho = x1 - x0
    caja(x0 - .12, y - .04, 0, x0, y + .1, alto + .12, m["alu_os"], "jamba")
    caja(x1, y - .04, 0, x1 + .12, y + .1, alto + .12, m["alu_os"], "jamba")
    caja(x0 - .12, y - .04, alto, x1 + .12, y + .1, alto + .12, m["alu_os"], "dintel")
    caja(x0, y, -.02, x1, y + fondo, 0, mat("suelo_garaje", "#8f8f8c", rug=.45, ruido=.2), "suelo_garaje")
    caja(x0, y, alto + .3, x1, y + fondo, alto + .35, m["blanco"], "techo_garaje")
    caja(x0 - .2, y, 0, x0, y + fondo, alto + .35, m["blanco"], "pared_garaje")
    caja(x1, y, 0, x1 + .2, y + fondo, alto + .35, m["blanco"], "pared_garaje")
    caja(x0, y + fondo, 0, x1, y + fondo + .2, alto + .35, m["blanco"], "fondo_garaje")
    for xx in (x0 + .03, x1 - .08):                                # guías verticales + horizontales
        caja(xx, y + .05, 0, xx + .05, y + .12, alto + .1, m["zinc"], "guia")
        caja(xx, y + .05, alto + .05, xx + .05, y + 3.2, alto + .12, m["zinc"], "guia_techo")
    caja((x0 + x1) / 2 - .15, y + 2.9, alto + .15, (x0 + x1) / 2 + .15, y + 3.3, alto + .3, m["negro"], "motor_garaje")
    caja((x0 + x1) / 2 - .02, y + .3, alto + .2, (x0 + x1) / 2 + .02, y + 2.9, alto + .24, m["zinc"], "carril_motor")
    for xx in (x0 + .05, x1 - .12):
        caja(xx, y - .06, .4, xx + .07, y - .02, .5, m["negro"], "fotocelula")
    caja(x1 + .2, y - .1, alto + .05, x1 + .35, y - .02, alto + .2, mat("destello", "#ffa000", emite=6), "luz_ambar")
    if coche:
        caja(x0 + .6, y + 1.5, .2, x1 - .6, y + 5.8, 1.35, mat("coche_garaje", "#2d4a6b", rug=.25, metal=.6), "coche_garaje")
        for yy in (y + 2.3, y + 5.0):
            for xx in (x0 + .6, x1 - .6):
                cilindro(xx, yy, .32, .32, .22, m["negro"], eje="X")
    n, hp = 5, alto / 5
    paneles = []
    for k in range(n):                                             # paneles: k=0 el de abajo
        p = pivote(f"panel_garaje{k}", (x0, y + .08, k * hp))
        caja(.0, -.02, 0, ancho, .02, hp - .01, m["blanco"], "panel").parent = p
        for j in range(1, 4):                                       # acanalado
            caja(0, -.025, j * hp / 4 - .006, ancho, -.02, j * hp / 4 + .006, mat("eq_blanco_sombra", "#dcdcd8", rug=.5), "acanalado").parent = p
        paneles.append(p)
    if anima:
        for f in range(1, B + 2, 2):
            u = (f - 1) / B
            s = min(1, max(0, ((.5 - .5 * math.cos(2 * math.pi * u)) - .08) / .84))
            sube = s * (alto + .2)                                 # recorrido de la puerta
            for k, p in enumerate(paneles):
                d = k * hp + sube                                  # posición a lo largo de la guía
                if d <= alto:                                      # tramo vertical
                    p.location = (x0, y + .08, d)
                    p.rotation_euler.x = 0
                else:                                              # tramo horizontal bajo el techo
                    p.location = (x0, y + .08 + (d - alto), alto + .02)
                    p.rotation_euler.x = -math.pi / 2
                p.keyframe_insert("location", frame=f)
                p.keyframe_insert("rotation_euler", index=0, frame=f)
        for p in paneles:
            _lineal(p)
    return paneles


# ───────────────────────── interior: calor ─────────────────────────
def radiador(x, y, z=.15, elementos=10, alto=.6, lado=1, color="#f4f4f2"):
    """radiador de aluminio por elementos, pegado a una pared en y (lado = 1: sobresale hacia -Y), con llave y detentor"""
    mr = mat("radiador", color, rug=.35, metal=.2, ruido=.03)
    m = M()
    e = .08
    for k in range(elementos):
        xx = x + k * e
        caja(xx, y - lado * .1, z, xx + e - .008, y - lado * .02, z + alto, mr, "elemento")
        caja(xx + .02, y - lado * .11, z + .05, xx + e - .028, y - lado * .1, z + alto - .05, mr, "aleta")
    for zz in (z + .04, z + alto - .04):
        cilindro(x + elementos * e / 2, y - lado * .06, zz, .02, elementos * e, mr, eje="X")
    cilindro(x - .06, y - lado * .06, z + alto - .04, .022, .1, m["zinc"], eje="X")
    cilindro(x - .09, y - lado * .06, z + alto + .02, .03, .05, m["blanco"])       # llave termostática
    cilindro(x - .09, y - lado * .06, z + alto + .09, .026, .08, m["blanco"])
    barra((x - .09, y - lado * .06, z + alto - .04), (x - .09, y - lado * .06, 0), .012, m["zinc"])
    barra((x + elementos * e + .06, y - lado * .06, z + .04), (x + elementos * e + .06, y - lado * .06, 0), .012, m["zinc"])
    cilindro(x + elementos * e + .04, y - lado * .06, z + .04, .02, .08, m["zinc"], eje="X")


def caldera(x, y, z=1.2, B=120, lado=1):
    """caldera mural de gas con la tapa transparente en el quemador para ver la llama azul, pantalla y tuberías"""
    m = M()
    caja(x - .22, y - lado * .3, z, x + .22, y, z + .72, m["blanco"], "caldera")
    caja(x - .16, y - lado * .305, z + .07, x + .16, y - lado * .3, z + .16, mat("panel_caldera", "#2a2e33", rug=.3), "mandos")
    caja(x - .07, y - lado * .31, z + .1, x + .01, y - lado * .305, z + .14, m["led"], "pantalla_caldera")
    for k in range(2):
        cilindro(x + .06 + k * .05, y - lado * .31, z + .115, .014, .01, m["negro"], eje="Y")
    caja(x - .13, y - lado * .3, z + .27, x + .13, y - lado * .34, z + .28, m["negro"], "marco_mirilla")
    caja(x - .13, y - lado * .3, z + .46, x + .13, y - lado * .34, z + .47, m["negro"], "marco_mirilla")
    caja(x - .12, y - lado * .345, z + .28, x + .12, y - lado * .34, z + .46, _vidrio("mirilla", "#c8d4da", .03), "mirilla")
    caja(x - .12, y - lado * .302, z + .28, x + .12, y - lado * .3, z + .46, m["negro"], "camara_combustion")
    fuego(x, y - lado * .32, z + .29, ancho=.2, fondo=.02, alto=.1, n=10, B=B, semilla=3, luz=2, azul=True)
    for k, c in enumerate(("#c98b4a", "#c98b4a", "#a0a0a0", "#c98b4a", "#c98b4a")):
        xx = x - .16 + k * .08
        barra((xx, y - lado * .12, z), (xx, y - lado * .12, z - .5), .011, mat(f"tubo_{c}", c, rug=.3, metal=.9))
    cilindro(x, y - lado * .15, z + .82, .05, .2, m["blanco"])                     # salida de humos
    barra((x, y - lado * .15, z + .9), (x, y + lado * .2, z + .9), .05, m["blanco"])
    biselar(None, 0) if False else None


def chimenea(x, y, B=120, lado=1, ancho=1.4):
    """chimenea de obra: embocadura de piedra, hogar de ladrillo refractario, leña ardiendo, repisa de madera y campana"""
    m = M()
    hx, prof = ancho, .55
    caja(x - hx / 2 - .25, y - lado * (prof + .1), 0, x + hx / 2 + .25, y, .12, m["piedra"], "base_chimenea")
    caja(x - hx / 2 - .25, y - lado * (prof + .05), .12, x - hx / 2, y, 1.1, m["piedra"], "jamba_ch")
    caja(x + hx / 2, y - lado * (prof + .05), .12, x + hx / 2 + .25, y, 1.1, m["piedra"], "jamba_ch")
    caja(x - hx / 2 - .25, y - lado * (prof + .05), 1.1, x + hx / 2 + .25, y, 1.35, m["piedra"], "dintel_ch")
    caja(x - hx / 2 - .35, y - lado * (prof + .14), 1.35, x + hx / 2 + .35, y, 1.43, m["madera"], "repisa")
    caja(x - hx / 2, y - lado * .02, .12, x + hx / 2, y, 1.1, m["ladrillo_ref"], "fondo_hogar")
    caja(x - hx / 2 + .25, y - lado * (prof + .02), 1.43, x + hx / 2 - .25, y, 2.6, m["blanco"], "campana")
    rnd = random.Random(5)
    for k in range(5):                                             # leña
        a = rnd.uniform(-.4, .4)
        o = cilindro(x + rnd.uniform(-.25, .25), y - lado * prof / 2, .2 + (k // 3) * .1, .06, .7, m["leña"], eje="X")
        o.rotation_euler.z = a
    caja(x - .35, y - lado * (prof * .75), .12, x + .35, y - lado * (prof * .25), .16, m["brasa"], "brasas")
    fuego(x, y - lado * prof / 2, .2, ancho=.7, fondo=.25, alto=.55, n=12, B=B, semilla=7, luz=260)
    for xx in (x - .35, x + .35):                                  # morillos
        caja(xx - .02, y - lado * (prof - .05), .12, xx + .02, y - lado * .1, .2, m["hierro"], "morillo")


def estufa(x, y, B=120, lado=1):
    """estufa de leña de hierro con puerta de cristal (fuego dentro), patas y tubo hasta el techo"""
    m = M()
    caja(x - .3, y - lado * .55, .25, x + .3, y - lado * .12, .95, m["hierro"], "estufa")
    caja(x - .3, y - lado * .62, .25, x - .25, y - lado * .55, .95, m["hierro"], "lado_puerta")
    caja(x + .25, y - lado * .62, .25, x + .3, y - lado * .55, .95, m["hierro"], "lado_puerta")
    caja(x - .3, y - lado * .62, .25, x + .3, y - lado * .55, .35, m["hierro"], "cenicero")
    caja(x - .3, y - lado * .62, .82, x + .3, y - lado * .55, .95, m["hierro"], "tapa_puerta")
    caja(x - .25, y - lado * .56, .35, x + .25, y - lado * .55, .82, m["ladrillo_ref"], "hogar_estufa")
    for sx in (-.25, .25):
        for sy in (.17, .57):
            caja(x + sx - .03, y - lado * sy - .03, 0, x + sx + .03, y - lado * sy + .03, .25, m["hierro"], "pata_estufa")
    caja(x - .25, y - lado * .625, .35, x + .25, y - lado * .62, .82, _vidrio("cristal_estufa", "#e0d2c4", .04), "cristal_estufa")
    caja(x - .25, y - lado * .63, .33, x + .25, y - lado * .62, .36, m["hierro"], "marco_puerta")
    caja(x - .25, y - lado * .63, .79, x + .25, y - lado * .62, .82, m["hierro"], "marco_puerta")
    cilindro(x + .27, y - lado * .66, .6, .015, .16, m["zinc"])
    fuego(x, y - lado * .585, .37, ancho=.36, fondo=.05, alto=.3, n=8, B=B, semilla=11, luz=60)
    cilindro(x, y - lado * .37, 1.9, .075, 1.9, m["hierro"])
    caja(x - .6, y - lado * .9, -.0, x + .6, y, .015, m["piedra"], "losa_estufa")


def mesa_camilla(x, y, B=120):
    """mesa camilla con faldas y el brasero eléctrico encendido debajo (las faldas recogidas para verlo)"""
    m = M()
    cilindro(x, y, .72, .5, .04, m["madera"], v=48)
    bpy.ops.mesh.primitive_cone_add(radius1=.75, radius2=.52, depth=.7, vertices=48, end_fill_type="NOTHING", location=(x, y, .36))
    f = bpy.context.object
    f.data.materials.append(m["tela"])
    f.modifiers.new("grosor", "SOLIDIFY").thickness = .01
    bo = f.modifiers.new("abierto", "BOOLEAN")                     # faldas recogidas por delante
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y - .6, .3))
    cor = bpy.context.object
    cor.scale = (.7, .6, .6)
    cor.hide_render = True
    cor.display_type = "WIRE"
    bo.object = cor
    for a in range(4):
        aa = math.pi / 4 + a * math.pi / 2
        caja(x + .4 * math.cos(aa) - .025, y + .4 * math.sin(aa) - .025, 0, x + .4 * math.cos(aa) + .025, y + .4 * math.sin(aa) + .025, .7, m["madera"], "pata_mesa")
    cilindro(x, y, .2, .38, .02, m["madera"], v=48)                # tarima del brasero
    cilindro(x, y, .24, .22, .06, m["zinc"], v=32)
    cilindro(x, y, .275, .18, .01, m["brasa"], v=32)
    for k in range(8):                                             # rejilla protectora
        barra((x + .22 * math.cos(k * math.pi / 4), y + .22 * math.sin(k * math.pi / 4), .27), (x, y, .36), .006, m["zinc"])
    l = bpy.data.objects.new("luz_brasero", bpy.data.lights.new("luz_brasero", "POINT"))
    l.data.color, l.data.shadow_soft_size = _rgb("#ff5a20"), .15
    bpy.context.scene.collection.objects.link(l)
    l.location = (x, y, .35)
    for fr in range(1, B + 2, 4):
        l.data.energy = 40 * (1 + .06 * math.sin(2 * math.pi * 2 * (fr - 1) / B))
        l.data.keyframe_insert("energy", frame=fr)
