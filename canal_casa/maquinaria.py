"""Maquinaria y obra, todo por código (sin descargas): grúa torre, excavadora, camión hormigonera, andamio, valla,
edificio en construcción, palés, conos. Las piezas que se mueven cuelgan de «pivotes» (empties) para animarlas.
Cada animación cierra en bucle exacto de B fotogramas (1 → B+1 igual)."""
import math
import random

import bpy
from mathutils import Vector

import piezas
from piezas import caja, cilindro, mat

AMARILLO = "#f2b705"


def _m():
    return dict(
        amarillo=mat("obra_amarillo", AMARILLO, rug=.35, ruido=.08),
        naranja=mat("obra_naranja", "#e8731a", rug=.4, ruido=.08),
        blanco=mat("obra_blanco", "#e9e9e4", rug=.4, ruido=.05),
        negro=mat("obra_negro", "#1c1c1e", rug=.6, ruido=.05),
        goma=mat("obra_goma", "#151515", rug=.9, ruido=.1),
        acero=mat("obra_acero", "#8e949a", rug=.35, metal=.9, ruido=.1),
        galva=mat("obra_galva", "#b7bcc0", rug=.3, metal=.85, ruido=.15),
        cristal=mat("obra_cristal", "#24323c", rug=.08),
        hormigon=mat("obra_hormigon", "#a9a59c", rug=.9, ruido=.35, escala_ruido=9),
        tierra=mat("obra_tierra", "#7a5a3a", rug=1, ruido=.5, escala_ruido=5),
        ferralla=mat("obra_ferralla", "#6b3b22", rug=.6, metal=.6, ruido=.2),
        madera=mat("obra_madera", "#b08a55", rug=.8, ruido=.4, escala_ruido=20),
        malla=mat("obra_malla", "#2f8f4e", rug=.9, ruido=.1),
        ladrillo=mat("obra_ladrillo", "#b5603a", rug=.9, ruido=.3),
        luz=mat("obra_baliza", "#ff6a00", emite=6, ruido=0),
    )


def biselar(raiz, ancho=.06, segmentos=3):
    """cantos redondeados en todas las cajas que cuelgan de raiz (las máquinas dejan de parecer de cartón)"""
    pila = [raiz]
    while pila:
        o = pila.pop()
        pila += list(o.children)
        if o.type == "MESH" and len(o.data.vertices) == 8 and not o.modifiers:
            d = min(o.dimensions)
            bv = o.modifiers.new("bisel", "BEVEL")
            bv.width, bv.segments, bv.limit_method = min(ancho, d * .3), segmentos, "ANGLE"
            o.modifiers.new("normales", "WEIGHTED_NORMAL")
            for pl in o.data.polygons:
                pl.use_smooth = True


def pivote(nombre, pos=(0, 0, 0), padre=None):
    o = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(o)
    o.location = pos
    if padre:
        o.parent = padre
    return o


def _a(o, padre):
    o.parent = padre
    return o


def barra(p0, p1, r, m, padre=None, v=8):
    """tubo de p0 a p1 (coordenadas locales del padre)"""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, vertices=v, location=(p0 + p1) / 2)
    o = bpy.context.object
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    o.data.materials.append(m)
    if padre:
        o.parent = padre
    return o


def celosia(a, b, ancho, alto, tramos, m, padre, r=.045, tri=False):
    """viga de celosía de a a b (eje X local), sección cuadrada (o triangular) con diagonales"""
    L = b - a
    paso = L / tramos
    if tri:
        esquinas = [(-ancho / 2, 0), (ancho / 2, 0), (0, alto)]
    else:
        esquinas = [(-ancho / 2, 0), (ancho / 2, 0), (ancho / 2, alto), (-ancho / 2, alto)]
    for y, z in esquinas:
        barra((a, y, z), (b, y, z), r * 1.3, m, padre)
    n = len(esquinas)
    for k in range(tramos):
        x0, x1 = a + k * paso, a + (k + 1) * paso
        for i in range(n):
            (y0, z0), (y1, z1) = esquinas[i], esquinas[(i + 1) % n]
            barra((x0, y0, z0), (x0, y1, z1), r, m, padre)
            barra((x0, y0, z0) if k % 2 == 0 else (x1, y0, z0), (x1, y1, z1) if k % 2 == 0 else (x0, y1, z1), r * .8, m, padre)


def mastil(alto, lado, m, padre, tramo=2.5):
    """torre de celosía vertical (eje Z local) desde z=0"""
    n = max(1, int(alto / tramo))
    h = alto / n
    c = [(-lado / 2, -lado / 2), (lado / 2, -lado / 2), (lado / 2, lado / 2), (-lado / 2, lado / 2)]
    for x, y in c:
        barra((x, y, 0), (x, y, alto), .07, m, padre)
    for k in range(n):
        for i in range(4):
            (x0, y0), (x1, y1) = c[i], c[(i + 1) % 4]
            barra((x0, y0, k * h), (x1, y1, k * h), .04, m, padre)
            barra((x0, y0, k * h), (x1, y1, (k + 1) * h), .035, m, padre)


# ───────────────────────── grúa torre ─────────────────────────
def grua_torre(x, y, alto=32.0, pluma=40.0, contra=12.0, nombre="grua"):
    """grúa torre amarilla. Devuelve dict(giro=pivote de giro, carro=pivote del carro, gancho=pivote del gancho)."""
    M = _m()
    raiz = pivote(nombre, (x, y, 0))
    _a(caja(-2.2, -2.2, 0, 2.2, 2.2, .8, M["hormigon"], "zapata_grua"), raiz)
    mastil(alto, 1.7, M["amarillo"], raiz)
    giro = pivote(f"{nombre}_giro", (0, 0, alto), raiz)
    _a(caja(-1.2, -1.2, 0, 1.2, 1.2, .9, M["amarillo"], "corona_giro"), giro)
    _a(caja(.9, -1.9, .1, 2.6, -.5, 2.2, M["blanco"], "cabina_grua"), giro)
    _a(caja(2.55, -1.85, 1.0, 2.62, -.55, 2.05, M["cristal"], "luna_grua"), giro)
    torre = pivote(f"{nombre}_cuspide", (0, 0, .9), giro)                     # cúspide con los tirantes
    for sx in (-1, 1):
        barra((sx * .8, -.8, 0), (0, 0, 6.5), .08, M["amarillo"], torre)
        barra((sx * .8, .8, 0), (0, 0, 6.5), .08, M["amarillo"], torre)
    barra((0, 0, 6.5), (pluma * .62, 0, .6 + 1.4), .03, M["acero"], torre)   # tirante de la pluma
    barra((0, 0, 6.5), (-contra * .8, 0, .6 + 1.2), .03, M["acero"], torre)
    _a(caja(0, 0, 0, 0, 0, 0, M["amarillo"], "ref"), torre)
    p = pivote(f"{nombre}_pluma", (0, 0, .9), giro)
    celosia(0, pluma, 1.4, 1.6, int(pluma / 2.5), M["amarillo"], p, tri=True)
    cp = pivote(f"{nombre}_contrapluma", (0, 0, .9), giro)
    celosia(-contra, 0, 1.8, .9, int(contra / 2.5), M["amarillo"], cp)
    for k in range(4):                                                     # contrapesos de hormigón
        _a(caja(-contra + .3 + k * .75, -1.1, -1.8, -contra + .95 + k * .75, 1.1, .2, M["hormigon"], "contrapeso"), cp)
    _a(cilindro(-contra + 4, 0, 1.2, .5, 1.4, M["negro"], eje="Y"), cp)      # torno
    carro = pivote(f"{nombre}_carro", (pluma * .6, 0, .9), giro)
    _a(caja(-.7, -.6, -.35, .7, .6, 0, M["amarillo"], "carro"), carro)
    gancho = pivote(f"{nombre}_gancho", (0, 0, -12), carro)
    for s in (-1, 1):
        barra((0, s * .25, -.35), (0, s * .12, 12 + .0), .018, M["acero"], carro).location.z -= 12 * 0 + 0
    _a(caja(-.35, -.3, -.2, .35, .3, .5, M["naranja"], "polea_gancho"), gancho)
    _a(cilindro(0, 0, -.55, .12, .7, M["acero"]), gancho)
    # carga colgando: palé de ladrillos
    _a(caja(-.6, -.5, -2.2, .6, .5, -2.05, M["madera"], "pale_aire"), gancho)
    _a(caja(-.55, -.45, -2.05, .55, .45, -1.25, M["ladrillo"], "ladrillos_aire"), gancho)
    for sx in (-1, 1):
        for sy in (-1, 1):
            barra((sx * .55, sy * .45, -1.25), (0, 0, -.9), .012, M["acero"], gancho)
    _a(cilindro(0, 0, alto * 0 + 7.6, .18, .2, M["luz"]), torre)            # baliza
    _cables_gancho(carro, gancho, M)
    return dict(raiz=raiz, giro=giro, carro=carro, gancho=gancho, pluma=pluma)


def _cables_gancho(carro, gancho, M):
    """cable vertical que sigue al gancho: se estira con un driver sobre la escala Z"""
    for s in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(radius=.018, depth=1.0, vertices=6, location=(0, s * .2, -.5))
        o = bpy.context.object
        o.data.materials.append(M["acero"])
        o.parent = carro
        o.location = (0, s * .2, 0)
        bpy.ops.object.mode_set(mode="EDIT") if False else None
        me = o.data                                                      # origen arriba: la malla va de 0 a -1
        for v in me.vertices:
            v.co.z -= .5
        fc = o.driver_add("scale", 2)
        var = fc.driver.variables.new()
        var.name = "z"
        var.targets[0].id = gancho
        var.targets[0].data_path = "location.z"
        fc.driver.expression = "max(0.01, -z + 0.5)"


def animar_grua(g, B=120, giro_grados=35.0, carro=(0.35, 0.75), gancho=(-14, -8), fase=0.0):
    """giro de ida y vuelta, carro que entra y sale, gancho que sube y baja: cierra exacto en B fotogramas"""
    for f in range(1, B + 2, 3):
        u = 2 * math.pi * ((f - 1) / B + fase)
        g["giro"].rotation_euler.z = math.radians(giro_grados) * math.sin(u)
        g["giro"].keyframe_insert("rotation_euler", index=2, frame=f)
        g["carro"].location.x = g["pluma"] * (carro[0] + (carro[1] - carro[0]) * (.5 - .5 * math.cos(u)))
        g["carro"].keyframe_insert("location", index=0, frame=f)
        g["gancho"].location.z = gancho[0] + (gancho[1] - gancho[0]) * (.5 - .5 * math.cos(2 * u))
        g["gancho"].keyframe_insert("location", index=2, frame=f)


# ───────────────────────── excavadora ─────────────────────────
def excavadora(x, y, giro=0.0, nombre="excavadora"):
    """excavadora de cadenas: chasis, superestructura que gira, pluma, balancín y cazo articulados."""
    M = _m()
    raiz = pivote(nombre, (x, y, 0))
    raiz.rotation_euler.z = math.radians(giro)
    for s in (-1, 1):                                                       # cadenas
        _a(caja(-2.2, s * 1.05 - .35, .15, 2.2, s * 1.05 + .35, .85, M["goma"], "cadena"), raiz)
        for k in range(2):
            _a(cilindro((-2.2, 2.2)[k], s * 1.05, .5, .35, .7, M["goma"], eje="Y"), raiz)
        for k in range(5):
            _a(cilindro(-1.6 + k * .8, s * 1.05 + s * .36, .45, .16, .06, M["acero"], eje="Y"), raiz)
    _a(caja(-1.4, -.8, .6, 1.4, .8, 1.0, M["negro"], "bastidor"), raiz)
    sup = pivote(f"{nombre}_torreta", (0, 0, 1.05), raiz)
    _a(caja(-1.9, -1.2, 0, 1.2, 1.2, 1.1, M["amarillo"], "cuerpo"), sup)
    _a(caja(-2.4, -1.2, .05, -1.9, 1.2, 1.0, M["amarillo"], "contrapeso_exc"), sup)
    _a(caja(.0, .15, 1.1, 1.2, 1.15, 2.5, M["amarillo"], "cabina"), sup)
    _a(caja(1.19, .22, 1.3, 1.23, 1.08, 2.4, M["cristal"], "luna"), sup)
    _a(caja(.1, 1.14, 1.3, 1.1, 1.18, 2.4, M["cristal"], "lateral"), sup)
    _a(cilindro(-1.4, -.6, 1.6, .08, 1.0, M["negro"]), sup)                 # escape
    pl = pivote(f"{nombre}_pluma", (1.0, -.35, .8), sup)                  # pluma (gira en Y)
    _a(caja(0, -.25, -.3, 3.6, .25, .3, M["amarillo"], "pluma_a"), pl).rotation_euler.y = math.radians(-35)
    codo = pivote(f"{nombre}_codo", (3.6 * math.cos(math.radians(35)), 0, 3.6 * math.sin(math.radians(35))), pl)
    _a(caja(0, -.25, -.28, 2.6, .25, .28, M["amarillo"], "pluma_b"), codo).rotation_euler.y = math.radians(25)
    bal = pivote(f"{nombre}_balancin", (2.6 * math.cos(math.radians(25)), 0, -2.6 * math.sin(math.radians(25))), codo)
    _a(caja(-.2, -.2, -2.8, .2, .2, .2, M["amarillo"], "balancin"), bal)
    barra((-.2, 0, -1.0), (-1.2, 0, .6), .09, M["acero"], bal)               # cilindro hidráulico
    cazo = pivote(f"{nombre}_cazo", (0, 0, -2.8), bal)
    _a(caja(-.1, -.55, -.9, .9, .55, -.0, M["negro"], "cazo"), cazo)
    for k in range(5):
        _a(caja(.75, -.5 + k * .24, -1.05, .9, -.38 + k * .24, -.85, M["acero"], "diente"), cazo)
    tierra = _a(caja(0, -.45, -.8, .75, .45, -.2, M["tierra"], "tierra_cazo"), cazo)
    biselar(raiz, .09)
    return dict(raiz=raiz, torreta=sup, pluma=pl, balancin=bal, cazo=cazo, tierra=tierra)


def animar_excavadora(e, B=120):
    """ciclo de excavar: baja, carga, gira, descarga y vuelve. Cierra exacto en B fotogramas."""
    claves = [  # (u, giro torreta, pluma, balancín, cazo, tierra visible)
        (0.00, 0, 0, 0, 0, 0), (0.18, 0, 18, 35, 20, 0), (0.32, 0, 14, 10, -70, 1), (0.45, 0, -10, -10, -80, 1),
        (0.60, 85, -12, -15, -80, 1), (0.72, 85, -8, 10, 30, 0), (0.86, 30, -4, 5, 10, 0), (1.00, 0, 0, 0, 0, 0)]
    for u, gt, pl, ba, cz, ti in claves:
        f = 1 + round(u * B)
        e["torreta"].rotation_euler.z = math.radians(gt)
        e["torreta"].keyframe_insert("rotation_euler", index=2, frame=f)
        e["pluma"].rotation_euler.y = math.radians(pl)
        e["pluma"].keyframe_insert("rotation_euler", index=1, frame=f)
        e["balancin"].rotation_euler.y = math.radians(ba)
        e["balancin"].keyframe_insert("rotation_euler", index=1, frame=f)
        e["cazo"].rotation_euler.y = math.radians(cz)
        e["cazo"].keyframe_insert("rotation_euler", index=1, frame=f)
        e["tierra"].hide_render = not ti
        e["tierra"].keyframe_insert("hide_render", frame=f)


# ───────────────────────── camión hormigonera ─────────────────────────
def hormigonera(x, y, giro=0.0, nombre="hormigonera"):
    M = _m()
    raiz = pivote(nombre, (x, y, 0))
    raiz.rotation_euler.z = math.radians(giro)
    _a(caja(-3.6, -1.1, .9, 3.6, 1.1, 1.2, M["negro"], "chasis"), raiz)
    _a(caja(2.2, -1.2, 1.0, 3.9, 1.2, 3.1, M["blanco"], "cabina_camion"), raiz)
    _a(caja(3.88, -1.0, 2.0, 3.92, 1.0, 2.9, M["cristal"], "parabrisas"), raiz)
    for xr in (-2.6, -1.4, 2.9):
        for s in (-1, 1):
            _a(cilindro(xr, s * 1.0, .55, .55, .45, M["goma"], eje="Y", v=28), raiz)
            _a(cilindro(xr, s * 1.24, .55, .3, .02, M["acero"], eje="Y", v=20), raiz)
    bombo = pivote(f"{nombre}_bombo", (-.6, 0, 2.35), raiz)
    bombo.rotation_euler.y = math.radians(-14)
    bpy.ops.mesh.primitive_cone_add(radius1=1.35, radius2=.55, depth=2.6, vertices=48, location=(-1.3, 0, 0), rotation=(0, -math.pi / 2, 0))
    o1 = bpy.context.object
    bpy.ops.mesh.primitive_cone_add(radius1=1.35, radius2=.9, depth=1.6, vertices=48, location=(.8, 0, 0), rotation=(0, math.pi / 2, 0))
    o2 = bpy.context.object
    gir = pivote(f"{nombre}_giro", (0, 0, 0), bombo)
    for o in (o1, o2):
        o.data.materials.append(M["naranja"])
        o.parent = gir
    for k in range(6):                                                       # franjas en espiral para que se note el giro
        a = 2 * math.pi * k / 6
        _a(caja(-2.4, -.06, 1.18, 1.4, .06, 1.38, M["blanco"], "franja"), gir).rotation_euler.x = a
    _a(caja(-2.9, -.3, -.2, -2.5, .3, .2, M["acero"], "boca"), bombo)
    biselar(raiz, .08)
    return dict(raiz=raiz, bombo=gir)


def animar_hormigonera(h, B=120, vueltas=1):
    piezas_rot = h["bombo"]
    for f, a in ((1, 0.0), (B + 1, 2 * math.pi * vueltas)):
        piezas_rot.rotation_euler.x = a
        piezas_rot.keyframe_insert("rotation_euler", index=0, frame=f)
    for fc in _curvas(piezas_rot):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def _curvas(o):
    ad = o.animation_data.action
    try:
        return list(ad.fcurves)
    except AttributeError:
        return [fc for ly in ad.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]


# ───────────────────────── obra ─────────────────────────
def andamio(x0, y, z0, ancho, alto, nombre="andamio", malla=True):
    """andamio tubular delante de una fachada (en y), con plataformas cada 2 m y malla verde"""
    M = _m()
    raiz = pivote(nombre, (0, 0, 0))
    n, h = max(1, int(ancho / 2.5)), 2.0
    pisos = max(1, int(alto / h))
    for i in range(n + 1):
        for yy in (y, y - 1.0):
            barra((x0 + i * ancho / n, yy, z0), (x0 + i * ancho / n, yy, z0 + pisos * h), .03, M["galva"], raiz)
    for p in range(1, pisos + 1):
        z = z0 + p * h
        for yy in (y, y - 1.0):
            barra((x0, yy, z), (x0 + ancho, yy, z), .025, M["galva"], raiz)
            barra((x0, yy, z - 1.0), (x0 + ancho, yy, z - 1.0), .02, M["galva"], raiz)
        _a(caja(x0, y - .95, z - .05, x0 + ancho, y - .05, z, M["madera"], "plataforma"), raiz)
        for i in range(n):
            barra((x0 + i * ancho / n, y - 1.0, z - h), (x0 + (i + 1) * ancho / n, y - 1.0, z), .02, M["galva"], raiz)
    if malla:
        m = bpy.data.materials.get("obra_malla_tr")
        if not m:                                                      # malla de obra: verde y medio transparente
            m = bpy.data.materials.new("obra_malla_tr")
            m.use_nodes = True
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (.08, .35, .16, 1)
            b.inputs["Alpha"].default_value = .45
            b.inputs["Roughness"].default_value = .9
        _a(caja(x0, y - 1.08, z0 + 1.0, x0 + ancho, y - 1.06, z0 + pisos * h, m, "malla"), raiz)
    return raiz


def edificio_en_obra(x0, y0, ancho=18.0, fondo=12.0, plantas=5, hechas=3.6, alto_planta=3.0, semilla=3):
    """estructura de hormigón a medio hacer: pilares, forjados, cerramiento de ladrillo en las primeras plantas,
    ferralla asomando en la última y puntales debajo del forjado recién hormigonado."""
    M = _m()
    rnd = random.Random(semilla)
    nx, ny = int(ancho / 4.5), int(fondo / 4.0)
    for p in range(int(math.ceil(hechas))):
        z = p * alto_planta
        alto_pil = alto_planta if p + 1 <= hechas else alto_planta * .6
        for i in range(nx + 1):
            for j in range(ny + 1):
                x, y = x0 + i * ancho / nx, y0 + j * fondo / ny
                caja(x - .18, y - .18, z, x + .18, y + .18, z + alto_pil, M["hormigon"], "pilar")
                if p + 1 > hechas:                                     # ferralla de espera
                    for dx in (-.12, .12):
                        for dy in (-.12, .12):
                            cilindro(x + dx, y + dy, z + alto_pil + .5, .012, 1.0, M["ferralla"], v=6)
        if p + 1 <= hechas:
            caja(x0 - .3, y0 - .3, z + alto_planta - .3, x0 + ancho + .3, y0 + fondo + .3, z + alto_planta, M["hormigon"], "forjado")
        if p < hechas - 2:                                             # cerramiento en las plantas de abajo
            for i in range(nx):
                xa, xb = x0 + i * ancho / nx + .18, x0 + (i + 1) * ancho / nx - .18
                caja(xa, y0 - .12, z, xb, y0 + .0, z + alto_planta - .3, M["ladrillo"], "cerramiento")
                caja(xa + .6, y0 - .13, z + .9, xb - .6, y0 + .01, z + 2.2, M["negro"], "hueco")
        if p == int(hechas) - 1:                                       # puntales bajo el último forjado
            for _ in range(40):
                x, y = x0 + rnd.uniform(.5, ancho - .5), y0 + rnd.uniform(.5, fondo - .5)
                cilindro(x, y, z + alto_planta / 2, .03, alto_planta - .3, M["galva"], v=6)
    return dict(alto=hechas * alto_planta)


def valla_obra(x0, x1, y, alto=2.0):
    M = _m()
    for x in range(int(x0), int(x1), 3):
        caja(x, y - .02, 0, x + 2.9, y + .02, alto, M["blanco"], "valla")
        caja(x + 2.9, y - .1, 0, x + 3.0, y + .1, alto + .1, M["galva"], "poste")
    piezas.caja(x0, y - .03, alto * .45, x1, y + .03, alto * .6, M["naranja"], "franja_valla")


def pale_ladrillos(x, y, z=0.0):
    M = _m()
    caja(x - .6, y - .5, z, x + .6, y + .5, z + .15, M["madera"], "pale")
    caja(x - .55, y - .45, z + .15, x + .55, y + .45, z + .95, M["ladrillo"], "ladrillos")


def cono(x, y):
    M = _m()
    bpy.ops.mesh.primitive_cone_add(radius1=.18, radius2=.03, depth=.6, vertices=20, location=(x, y, .3))
    bpy.context.object.data.materials.append(M["naranja"])


def suelo_con_hueco(x0, y0, x1, y1, hueco, m, z=0.0):
    """suelo de x0..x1, y0..y1 con un rectángulo abierto (hueco = (hx0, hy0, hx1, hy1)) para zanjas y sótanos"""
    hx0, hy0, hx1, hy1 = hueco
    for a in ((x0, y0, hx0, y1), (hx1, y0, x1, y1), (hx0, y0, hx1, hy0), (hx0, hy1, hx1, y1)):
        caja(a[0], a[1], z - .2, a[2], a[3], z, m, "suelo")


def zanja(x0, y0, x1, y1, prof=2.0):
    """hueco excavado con montón de tierra al lado (usa suelo_con_hueco para el terreno de alrededor)"""
    M = _m()
    caja(x0, y0, -prof, x1, y1, -prof + .05, M["tierra"], "fondo_zanja")
    for a, b in (((x0, y0), (x1, y0 + .1)), ((x0, y1 - .1), (x1, y1)), ((x0, y0), (x0 + .1, y1)), ((x1 - .1, y0), (x1, y1))):
        caja(a[0], a[1], -prof, b[0], b[1], 0, M["tierra"], "talud")
    bpy.ops.mesh.primitive_uv_sphere_add(radius=2.2, location=(x1 + 2.5, (y0 + y1) / 2, -.9), segments=24, ring_count=12)
    o = bpy.context.object
    o.scale = (1.2, 1.5, .6)
    o.data.materials.append(M["tierra"])
