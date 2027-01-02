"""Obra nueva de hoy, todo por código: bloque de pisos actual (fachada blanca, ventanales, terrazas con barandilla de
cristal), placas solares en la cubierta, aire acondicionado / aerotermia con el ventilador girando, cerramiento de
terraza de cristal que se abre y se cierra, piscina, jardín con césped, setos y cipreses, riego automático con
aspersores que barren y pérgola. Las animaciones cierran en bucle exacto de B fotogramas."""
import math

import bpy

from piezas import caja, cilindro, mat, _rgb
from maquinaria import barra, biselar, pivote, _curvas


def _vidrio(nombre="vidrio_nuevo", color="#cfe6ee", rug=.02, alpha=1.0):
    m = bpy.data.materials.get(nombre)
    if m:
        return m
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*_rgb(color), 1)
    b.inputs["Roughness"].default_value = rug
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["IOR"].default_value = 1.45
    b.inputs["Alpha"].default_value = alpha
    return m


def _agua():
    m = bpy.data.materials.get("agua_piscina")
    if m:
        return m
    m = bpy.data.materials.new("agua_piscina")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*_rgb("#3fb8d8"), 1)
    b.inputs["Roughness"].default_value = .03
    b.inputs["Transmission Weight"].default_value = .85
    b.inputs["IOR"].default_value = 1.33
    ru = nt.nodes.new("ShaderNodeTexNoise")
    ru.inputs["Scale"].default_value = 3.5
    ru.inputs["Detail"].default_value = 3
    bu = nt.nodes.new("ShaderNodeBump")
    bu.inputs["Strength"].default_value = .12
    nt.links.new(ru.outputs["Fac"], bu.inputs["Height"])
    nt.links.new(bu.outputs["Normal"], b.inputs["Normal"])
    return m


def M():
    return dict(
        blanco=mat("nueva_blanco", "#f1f0ec", rug=.55, ruido=.06),
        gris=mat("nueva_gris", "#5c6166", rug=.5, ruido=.05),
        antracita=mat("nueva_antracita", "#2b2e31", rug=.45, metal=.6, ruido=.05),
        madera=mat("nueva_madera", "#9c6b43", rug=.6, ruido=.35, escala_ruido=25),
        porcelanico=mat("nueva_porcelanico", "#d7d2c8", rug=.35, ruido=.08),
        cesped=mat("nueva_cesped", "#4d8a2f", rug=.95, ruido=.5, escala_ruido=30),
        seto=mat("nueva_seto", "#2f5f24", rug=.95, ruido=.6, escala_ruido=12),
        tierra=mat("nueva_tierra", "#5b4330", rug=1, ruido=.4),
        panel=mat("placa_solar", "#14233f", rug=.12, metal=.3, ruido=.03),
        marco=mat("placa_marco", "#c4c8cc", rug=.3, metal=.9, ruido=.05),
        rejilla=mat("nueva_rejilla", "#1a1a1a", rug=.6),
        piscina=mat("nueva_gresite", "#2a9fc4", rug=.3, ruido=.15, escala_ruido=40),
        luz=mat("nueva_led", "#fff3da", emite=4, ruido=0),
        vidrio=_vidrio(),
        tintado=_vidrio("vidrio_ventanal", "#8fa7b3", .03),
        agua_gota=mat("gota_agua", "#bfe9ff", rug=.05, emite=.4, ruido=0),
    )


# ───────────────────────── bloque de pisos actual ─────────────────────────
def bloque_nuevo(x0=-12.0, y0=0.0, ancho=24.0, fondo=12.0, plantas=4, alto_planta=3.0, terraza=2.0):
    """Fachada a -Y. Devuelve dict con alturas de cubierta y las posiciones de las terrazas"""
    m = M()
    H = plantas * alto_planta
    caja(x0, y0, 0, x0 + ancho, y0 + fondo, H, m["blanco"], "bloque_nuevo")
    caja(x0 - .05, y0 - .05, 0, x0 + ancho + .05, y0 + fondo + .05, .9, m["gris"], "zocalo")
    caja(x0 - .1, y0 - .1, H, x0 + ancho + .1, y0 + fondo + .1, H + .9, m["blanco"], "peto_cubierta")
    caja(x0 + .2, y0 + .2, H + .05, x0 + ancho - .2, y0 + fondo - .2, H + .9 + .02, m["gris"], "cubierta_plana")
    caja(x0 - .05, y0 - terraza, H - .25, x0 + ancho + .05, y0, H + .05, m["blanco"], "vuelo_cubierta")
    viv = 3
    w = ancho / viv
    terrazas = []
    for p in range(plantas):
        z = p * alto_planta
        if p == 0:                                              # portal y locales
            caja(x0 + w + .6, y0 - .06, .2, x0 + 2 * w - .6, y0 + .02, 2.6, m["tintado"], "portal")
            caja(x0 + w + .4, y0 - .9, 2.8, x0 + 2 * w - .4, y0, 3.0, m["antracita"], "marquesina")
            continue
        caja(x0 - .05, y0 - terraza, z - .25, x0 + ancho + .05, y0, z, m["blanco"], "losa_terraza")
        for v in range(viv):
            xa, xb = x0 + v * w, x0 + (v + 1) * w
            caja(xa + .4, y0 - .04, z + .05, xb - .4, y0 + .02, z + alto_planta - .45, m["tintado"], "ventanal")
            for k in range(1, 4):                                # perfilería de la carpintería
                xx = xa + .4 + k * (w - .8) / 4
                caja(xx - .03, y0 - .06, z + .05, xx + .03, y0 - .03, z + alto_planta - .45, m["antracita"], "perfil")
            caja(xa + .4, y0 - .06, z + alto_planta - .5, xb - .4, y0 - .03, z + alto_planta - .42, m["antracita"], "perfil")
            caja(xa + .1, y0 - terraza + .05, z, xb - .1, y0 - terraza + .09, z + 1.05, m["vidrio"], "barandilla_cristal")
            caja(xa + .1, y0 - terraza + .03, z + 1.03, xb - .1, y0 - terraza + .11, z + 1.08, m["marco"], "pasamanos")
            if v < viv - 1:
                caja(xb - .08, y0 - terraza, z, xb + .08, y0, z + alto_planta - .25, m["blanco"], "separador")
            terrazas.append(dict(x0=xa, x1=xb, y0=y0 - terraza, y1=y0, z=z, alto=alto_planta - .25, planta=p, v=v))
            caja(xa + 1.0, y0 - terraza + .2, z + alto_planta - .3, xb - 1.0, y0 - terraza + .3, z + alto_planta - .27, m["luz"], "led_terraza")
    return dict(H=H + .05, x0=x0, y0=y0, ancho=ancho, fondo=fondo, terrazas=terrazas)


# ───────────────────────── placas solares ─────────────────────────
def placas_solares(x0, y0, x1, y1, z, filas=3, inclinacion=30.0, mirando=-1):
    """campo de placas en cubierta plana, inclinadas hacia el sur (-Y), con estructura de aluminio e inversor"""
    m = M()
    paso_y = (y1 - y0) / filas
    largo_panel, alto_panel = 1.13, 1.72
    raiz = pivote("placas", (0, 0, 0))
    a = math.radians(inclinacion)
    for f in range(filas):
        yb = y0 + f * paso_y + .3
        n = int((x1 - x0) / (largo_panel + .02))
        fila = pivote(f"fila_placas{f}", (x0, yb, z + .25), raiz)
        fila.rotation_euler.x = a * (-mirando)
        for i in range(n):
          for j in range(2):                                   # dos placas en vertical por fila
            xa, ya = i * (largo_panel + .02), j * (alto_panel + .02)
            o = caja(xa, ya, 0, xa + largo_panel, ya + alto_panel, .04, m["panel"], "placa")
            o.parent = fila
            for k in range(1, 6):                              # líneas de las células
                ln = caja(xa, ya + k * alto_panel / 6 - .004, .041, xa + largo_panel, ya + k * alto_panel / 6 + .004, .043, m["marco"], "celda")
                ln.parent = fila
            for xx in (xa, xa + largo_panel - .03):
                caja(xx, ya, -.005, xx + .03, ya + alto_panel, .045, m["marco"], "marco_placa").parent = fila
        for xx in (0.2, (x1 - x0) / 2, x1 - x0 - .2):       # patas traseras de la estructura
            barra((x0 + xx, yb + 2 * alto_panel * math.cos(a) - .05, z), (x0 + xx, yb + 2 * alto_panel * math.cos(a) - .05, z + .25 + 2 * alto_panel * math.sin(a)), .025, m["marco"], None)
            barra((x0 + xx, yb, z), (x0 + xx, yb, z + .25), .025, m["marco"], None)
    inv = caja(x1 - .6, y1 + .1, z, x1, y1 + .35, z + .7, mat("inversor", "#e6e8ea", rug=.4, ruido=.05), "inversor")
    caja(x1 - .45, y1 + .09, z + .45, x1 - .15, y1 + .1, z + .6, M()["luz"], "pantalla_inversor")
    return raiz


# ───────────────────────── aire acondicionado / aerotermia ─────────────────────────
def maquina_exterior(x, y, z, giro=0.0, ancho=.85, alto=.62, fondo=.32, nombre="split"):
    """unidad exterior de split o bomba de calor con rejilla y ventilador que gira (pivote «_ventilador»)"""
    m = M()
    raiz = pivote(nombre, (x, y, z))
    raiz.rotation_euler.z = math.radians(giro)
    cuerpo = caja(-ancho / 2, -fondo / 2, .08, ancho / 2, fondo / 2, .08 + alto, mat("split_blanco", "#eceeee", rug=.35, ruido=.04), "cuerpo_split")
    cuerpo.parent = raiz
    for sx in (-.3, .3):
        caja(sx * ancho - .03, -fondo / 2, 0, sx * ancho + .03, fondo / 2, .08, m["antracita"], "pata_split").parent = raiz
    cx = -ancho * .12
    r = alto * .36
    cilindro(cx, -fondo / 2 - .005, .08 + alto / 2, r + .02, .012, m["rejilla"], eje="Y").parent = raiz
    ven = pivote(f"{nombre}_ventilador", (cx, -fondo / 2 - .015, .08 + alto / 2), raiz)
    for k in range(4):
        aspa = caja(-.03, -.004, 0, .03, .004, r * .95, mat("aspa", "#3a3d40", rug=.5), "aspa")
        aspa.rotation_euler = (math.radians(12), k * math.pi / 2, 0)
        aspa.parent = ven
        aspa.rotation_mode = "XYZ"
    for k in range(7):                                          # rejilla delante del ventilador
        zz = .08 + alto / 2 - r + k * 2 * r / 6
        caja(cx - r, -fondo / 2 - .03, zz - .004, cx + r, -fondo / 2 - .025, zz + .004, m["antracita"], "rejilla").parent = raiz
    for k in range(8):                                          # lamas laterales
        caja(ancho * .22, -fondo / 2 - .01, .14 + k * alto / 9, ancho * .46, -fondo / 2, .16 + k * alto / 9, m["antracita"], "lama").parent = raiz
    biselar(raiz, .02)
    return dict(raiz=raiz, ventilador=ven)


def girar(piv, B=120, vueltas=6, eje=1):
    for f, a in ((1, 0.0), (B + 1, 2 * math.pi * vueltas)):
        piv.rotation_euler[eje] = a
        piv.keyframe_insert("rotation_euler", index=eje, frame=f)
    for fc in _curvas(piv):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


# ───────────────────────── cerramiento de terraza ─────────────────────────
def cerramiento_terraza(t, B=120, hojas=5, abre=True):
    """cortina de cristal sin perfiles verticales: hojas que se deslizan y se recogen a un lado (se abren y cierran)"""
    m = M()
    x0, x1, y, z, alto = t["x0"] + .15, t["x1"] - .15, t["y0"] + .12, t["z"], t["alto"]
    caja(x0, y - .04, z + alto - .08, x1, y + .04, z + alto, m["marco"], "carril_sup")
    caja(x0, y - .04, z, x1, y + .04, z + .04, m["marco"], "carril_inf")
    w = (x1 - x0) / hojas
    piezas = []
    for k in range(hojas):
        h = caja(0, -.012, 0, w - .01, .012, alto - .14, _vidrio("vidrio_cerramiento", "#b9d9e6", .05), "hoja_cristal")
        h.location = (x0 + k * w, y + (k % 2) * .03 - .015, z + .06)
        caja(0, -.014, alto - .16, w - .01, .014, alto - .14, m["marco"], "perfil_hoja").parent = h
        caja(w * .45, -.03, (alto - .14) * .45, w * .55, -.012, (alto - .14) * .5, m["antracita"], "tirador").parent = h if k == hojas - 1 else None
        piezas.append(h)
    if abre:
        for k, h in enumerate(piezas):                          # todas se recogen contra el lateral izquierdo
            cerrado = x0 + k * w
            abierto = x0 + k * .05
            for f in range(1, B + 2, 4):
                u = (f - 1) / B
                s = .5 - .5 * math.cos(2 * math.pi * u)         # 0 → 1 → 0
                s = min(1, max(0, (s - .1) / .8))
                h.location.x = cerrado + (abierto - cerrado) * s
                h.keyframe_insert("location", index=0, frame=f)
    return piezas


# ───────────────────────── jardín, piscina y riego ─────────────────────────
def piscina(x0, y0, x1, y1, prof=1.5):
    m = M()
    for a in ((x0 - 1.5, y0 - 1.5, x1 + 1.5, y0), (x0 - 1.5, y1, x1 + 1.5, y1 + 1.5), (x0 - 1.5, y0, x0, y1), (x1, y0, x1 + 1.5, y1)):
        caja(a[0], a[1], -.02, a[2], a[3], .02, m["porcelanico"], "playa_piscina")
    caja(x0, y0, -prof, x1, y1, -prof + .02, m["piscina"], "fondo_piscina")
    for a in ((x0, y0, x1, y0 + .05), (x0, y1 - .05, x1, y1), (x0, y0, x0 + .05, y1), (x1 - .05, y0, x1, y1)):
        caja(a[0], a[1], -prof, a[2], a[3], .021, m["piscina"], "vaso")
    caja(x0 + .05, y0 + .05, -prof, x1 - .05, y1 - .05, -.08, _agua(), "agua")
    caja(x0 - .3, y0 - .3, .02, x1 + .3, y0, .06, m["blanco"], "albardilla")
    caja(x0 - .3, y1, .02, x1 + .3, y1 + .3, .06, m["blanco"], "albardilla")
    caja(x0 - .3, y0, .02, x0, y1, .06, m["blanco"], "albardilla")
    caja(x1, y0, .02, x1 + .3, y1, .06, m["blanco"], "albardilla")
    for k in range(3):                                          # focos sumergidos
        cilindro(x0 + (k + 1) * (x1 - x0) / 4, y0 + .06, -.5, .09, .02, m["luz"], eje="Y")
    for s in (0, 1):                                            # escalera de acero
        barra((x1 - .8 + s * .5, y1 - .08, .9), (x1 - .8 + s * .5, y1 - .2, -.9), .02, m["marco"])
    return dict(x0=x0, y0=y0, x1=x1, y1=y1)


def hamaca(x, y, giro=0.0):
    m = M()
    r = pivote("hamaca", (x, y, 0))
    r.rotation_euler.z = math.radians(giro)
    caja(-.35, -1.0, .25, .35, .55, .32, mat("tela_hamaca", "#e9e4da", rug=.9), "hamaca").parent = r
    o = caja(-.35, .5, .3, .35, 1.2, .36, mat("tela_hamaca", "#e9e4da", rug=.9), "respaldo_hamaca")
    o.rotation_euler.x = math.radians(50)
    o.parent = r
    for sx in (-.3, .3):
        for sy in (-.9, .4):
            caja(sx - .03, sy - .03, 0, sx + .03, sy + .03, .25, m["antracita"], "pata").parent = r


def cesped(x0, y0, x1, y1, hueco=None):
    """césped; `hueco` = (hx0, hy0, hx1, hy1) deja sitio a la piscina"""
    if hueco:
        from maquinaria import suelo_con_hueco
        suelo_con_hueco(x0, y0, x1, y1, hueco, M()["cesped"], z=0)
    else:
        caja(x0, y0, -.1, x1, y1, 0, M()["cesped"], "cesped")


def seto(x0, y0, x1, y1, alto=1.1):
    o = caja(x0, y0, 0, x1, y1, alto, M()["seto"], "seto")
    d = o.modifiers.new("hojas", "DISPLACE")
    t = bpy.data.textures.new("seto_ruido", "CLOUDS")
    t.noise_scale = .25
    d.texture, d.strength = t, .08
    o.modifiers.new("sub", "SUBSURF").levels = 2
    o.modifiers.move(1, 0)
    o.modifiers["sub"].render_levels = 2
    return o


def cipres(x, y, h=4.5):
    bpy.ops.mesh.primitive_cone_add(radius1=.55, radius2=.05, depth=h, vertices=16, location=(x, y, h / 2 + .2))
    o = bpy.context.object
    o.data.materials.append(M()["seto"])
    bpy.ops.object.shade_smooth()
    cilindro(x, y, .1, .08, .2, M()["madera"])
    return o


def pergola(x0, y0, x1, y1, alto=2.6):
    m = M()
    for x in (x0, x1):
        for y in (y0, y1):
            caja(x - .07, y - .07, 0, x + .07, y + .07, alto, m["antracita"], "pilar_pergola")
    caja(x0 - .1, y0 - .07, alto - .15, x1 + .1, y0 + .07, alto, m["antracita"], "viga")
    caja(x0 - .1, y1 - .07, alto - .15, x1 + .1, y1 + .07, alto, m["antracita"], "viga")
    n = int((x1 - x0) / .25)
    for k in range(n + 1):                                      # lamas orientables
        xx = x0 + k * (x1 - x0) / n
        o = caja(-.09, y0, -.012, .09, y1, .012, m["blanco"], "lama_pergola")
        o.location = (xx, 0, alto - .05)
        o.rotation_euler.y = math.radians(35)


def aspersor(x, y, B=120, barrido=70.0, alcance=4.5, gotas=48, fase=0.0, centro=0.0):
    """aspersor emergente: el cabezal barre de lado a lado y lanza un chorro (gotas sobre una parábola) en bucle"""
    m = M()
    cilindro(x, y, .02, .05, .06, m["antracita"])
    raiz = pivote("aspersor", (x, y, .12))
    cilindro(0, 0, -.03, .025, .1, m["antracita"]).parent = raiz
    for f in range(1, B + 2, 4):
        u = 2 * math.pi * ((f - 1) / B + fase)
        raiz.rotation_euler.z = math.radians(centro + barrido / 2 * math.sin(u))
        raiz.keyframe_insert("rotation_euler", index=2, frame=f)
    v0 = math.sqrt(alcance * 9.81)                              # tiro a 45°: alcance = v²/g
    tv = alcance / (v0 * math.cos(math.radians(45)))
    for k in range(gotas):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.04, segments=8, ring_count=5)
        g = bpy.context.object
        g.data.materials.append(m["agua_gota"])
        g.parent = raiz
        for f in range(1, B + 2, 2):
            s = ((f - 1) / B * 6 + k / gotas) % 1.0             # 6 ciclos de vuelo por bucle
            t = s * tv
            g.location = (v0 * math.cos(math.radians(45)) * t, 0, v0 * math.sin(math.radians(45)) * t - 4.905 * t * t)
            sc = .6 + .8 * math.sin(math.pi * s)
            g.scale = (sc, sc, sc)
            g.keyframe_insert("location", frame=f)
            g.keyframe_insert("scale", frame=f)
        for fc in _curvas(g):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    return raiz
