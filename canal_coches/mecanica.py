"""Biblioteca de mecánica del automóvil para Blender (Cycles), 100 % por código y con movimiento físicamente correcto.

Todo en metros, eje de giro Z salvo que se diga otra cosa. Cada pieza animada recibe su ángulo como función LINEAL del
fotograma (dos claves con extrapolación lineal), así que cualquier plano puede durar lo que quiera y los bucles cierran.

ESTUDIO
  estudio(fondo, hdri)               luz de estudio real (HDRI CC0 de Poly Haven) + suelo oscuro con reflejo + luces de recorte
MATERIALES
  acero(), acero_pulido(), aluminio_fundido(), hierro_fundido(), cobre(), goma(), friccion(), pintura(color),
  aceite(color, brillo), rayos_x(color), corte(color)
ENGRANAJES (perfil de evolvente real, ángulo de presión 20°)
  engranaje(z, modulo, ancho, ...)              recto exterior con cubo, radios o aligerado
  corona_interior(z, modulo, ancho, borde)      engranaje interior (corona de un planetario)
  planetario(zs, zp, n, modulo, ...)            sol + satélites + corona + portasatélites, fases engranadas automáticamente
  animar_planetario(p, w_sol, w_porta, ...)     velocidades con la ecuación de Willis (cierra el bucle si se pide)
TRANSMISIÓN
  convertidor_par(r, ...)                       bomba, turbina y estátor con álabes, carcasa cortada y aceite circulando
  paquete_embragues(n, r, ...) + animar_embragues(...)   discos de acero y fricción que se aprietan y se sueltan
  caja_automatica(...)                          conjunto cortado: convertidor + planetarios + embragues + carcasa
  palanca_prnd(marcha)                          consola con selector P R N D iluminado
MOTOR
  motor_l4(...) + animar_motor(m, rpm_visual)   cigüeñal, bielas y pistones con la cinemática biela-manivela exacta,
                                                bloque en rayos X, bujías que se encienden en orden 1-3-4-2
FRENOS
  freno_disco(r, ...)                           disco ventilado y perforado, pinza, pastillas; temperatura = brillo
RUEDA
  rueda(r, ancho)                               neumático con dibujo y llanta de radios
AYUDAS
  anclas(objetos_o_puntos, ruta)                guarda la posición en pantalla de cada pieza por fotograma (etiquetas 2D)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ.parent / "canal_casa"))
sys.path.insert(0, str(RAIZ.parent / "maquinas"))
import piezas  # noqa: E402
from piezas import _rgb, camara, caja, cilindro, escena_base, mirar, vuelo  # noqa: E402,F401
import recursos  # noqa: E402

FPS = 30


# ───────────────────────── materiales ─────────────────────────
_M: dict = {}


def _principled(nombre, color, metal=0.0, rug=.4, **extra):
    if nombre in _M:
        return _M[nombre]
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*_rgb(color), 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rug
    for k, v in extra.items():
        b.inputs[k].default_value = v
    _M[nombre] = m
    return m


def _rayado(m, escala=180.0, fuerza=.08, anis=True):
    """micro-rayado de mecanizado: ruido estirado que modula la rugosidad y un bump muy fino"""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    co = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (escala, escala * (.04 if anis else 1), escala)
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 1.0
    n.inputs["Detail"].default_value = 8
    nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    ra = nt.nodes.new("ShaderNodeMapRange")
    ra.inputs["To Min"].default_value = max(0, b.inputs["Roughness"].default_value - fuerza)
    ra.inputs["To Max"].default_value = b.inputs["Roughness"].default_value + fuerza
    nt.links.new(n.outputs["Fac"], ra.inputs["Value"])
    nt.links.new(ra.outputs["Result"], b.inputs["Roughness"])
    bu = nt.nodes.new("ShaderNodeBump")
    bu.inputs["Strength"].default_value = .05
    bu.inputs["Distance"].default_value = .0005
    nt.links.new(n.outputs["Fac"], bu.inputs["Height"])
    nt.links.new(bu.outputs["Normal"], b.inputs["Normal"])
    return m


def acero():
    return _rayado(_principled("acero", "#a9adb2", 1.0, .32)) if "acero" not in _M else _M["acero"]


def acero_pulido():
    return _rayado(_principled("acero_pulido", "#d8dade", 1.0, .12), fuerza=.04) if "acero_pulido" not in _M else _M["acero_pulido"]


def aluminio_fundido():
    if "aluminio_fundido" in _M:
        return _M["aluminio_fundido"]
    m = _principled("aluminio_fundido", "#b9bcc0", 1.0, .5)
    nt = m.node_tree
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 900
    bu = nt.nodes.new("ShaderNodeBump")
    bu.inputs["Strength"].default_value = .25
    bu.inputs["Distance"].default_value = .0008
    co = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(co.outputs["Object"], n.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], bu.inputs["Height"])
    nt.links.new(bu.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


def hierro_fundido():
    return _principled("hierro_fundido", "#4a4d52", .9, .6)


def cobre():
    return _principled("cobre_m", "#c8794a", 1.0, .28)


def goma():
    return _principled("goma", "#141414", 0, .85)


def friccion():
    if "friccion" in _M:
        return _M["friccion"]
    m = _principled("friccion", "#7a4a26", 0, .9)
    nt = m.node_tree
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 400
    co = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(co.outputs["Object"], n.inputs["Vector"])
    bu = nt.nodes.new("ShaderNodeBump")
    bu.inputs["Strength"].default_value = .4
    nt.links.new(n.outputs["Fac"], bu.inputs["Height"])
    nt.links.new(bu.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


def pintura(color, nombre=None, rug=.25):
    return _principled(nombre or f"pintura_{color}", color, 0, rug, **{"Coat Weight": .6, "Coat Roughness": .08})


def aceite(color="#ff8a1f", brillo=14.0):
    return _principled(f"aceite_{color}", color, 0, .2, **{"Emission Color": (*_rgb(color), 1), "Emission Strength": brillo})


def luz_color(color, brillo=8.0):
    return _principled(f"luz_{color}_{brillo}", color, 0, .3, **{"Emission Color": (*_rgb(color), 1), "Emission Strength": brillo})


def rayos_x(color="#7fd3ff", opacidad=.12):
    """carcasa fantasma: se ve la silueta y lo de dentro (truco de los vídeos de mecánica)"""
    nombre = f"rayosx_{color}_{opacidad}"
    if nombre in _M:
        return _M[nombre]
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*_rgb(color), 1)
    em.inputs["Strength"].default_value = 1.2
    fr = nt.nodes.new("ShaderNodeLayerWeight")
    fr.inputs["Blend"].default_value = .35
    ra = nt.nodes.new("ShaderNodeMapRange")
    ra.inputs["To Min"].default_value = opacidad * .3
    ra.inputs["To Max"].default_value = opacidad * 3
    nt.links.new(fr.outputs["Facing"], ra.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(ra.outputs["Result"], mx.inputs["Fac"])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    _M[nombre] = m
    return m


def corte(color="#d94a3a"):
    """color liso para las caras cortadas de las carcasas (como en los dibujos técnicos)"""
    return _principled(f"corte_{color}", color, 0, .55)


# ───────────────────────── estudio ─────────────────────────
def estudio(fondo="#0b0f16", hdri="estudio", fuerza=1.0, suelo=True, suelo_z=0.0, recorte="#7fc8ff"):
    S = bpy.context.scene
    S.cycles.max_bounces = 6
    S.cycles.glossy_bounces = 4
    S.cycles.transparent_max_bounces = 16
    if not recursos.cielo(hdri, fuerza=fuerza, fondo=fondo, fondo_fuerza=1.0):
        w = bpy.data.worlds.new("fondo")
        S.world = w
        w.use_nodes = True
        w.node_tree.nodes["Background"].inputs[0].default_value = (*_rgb(fondo), 1)
        w.node_tree.nodes["Background"].inputs[1].default_value = 1
    if suelo:
        m = _principled("suelo_estudio", fondo, 0, .22)
        bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, suelo_z))
        p = bpy.context.object
        p.data.materials.append(m)
        p.name = "suelo_estudio"
    for pos, e, col, tam in (((-3.2, -2.6, 3.2), 900, (1, .93, .86), 3.0), ((3.6, 1.8, 2.2), 700, _rgb(recorte), 2.0),
                             ((0, 3.5, 4.5), 500, (1, 1, 1), 4.0)):
        l = bpy.data.objects.new("luz_estudio", bpy.data.lights.new("luz_estudio", "AREA"))
        l.data.energy, l.data.size, l.data.color = e, tam, col
        l.location = pos
        S.collection.objects.link(l)
        l.rotation_euler = (Vector((0, 0, .4)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()


def dof(c, objetivo, fstop=2.8):
    c.data.dof.use_dof = True
    if isinstance(objetivo, bpy.types.Object):
        c.data.dof.focus_object = objetivo
    else:
        e = bpy.data.objects.new("foco", None)
        e.location = objetivo
        bpy.context.scene.collection.objects.link(e)
        c.data.dof.focus_object = e
    c.data.dof.aperture_fstop = fstop


# ───────────────────────── mallas ─────────────────────────
def _enlazar(nombre, me, m=None, padre=None):
    if m is not None:
        me.materials.append(m)
    o = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(o)
    if padre:
        o.parent = padre
    return o


def _anillo_extruido(nombre, interior, exterior, z0, z1, m=None, padre=None, biselar=.0):
    """malla sólida entre dos contornos cerrados con el mismo número de puntos (p. ej. engranaje y agujero del cubo)"""
    n = len(interior)
    v, f = [], []
    for z in (z0, z1):
        v += [(x, y, z) for x, y in interior] + [(x, y, z) for x, y in exterior]
    I0, E0, I1, E1 = 0, n, 2 * n, 3 * n
    for i in range(n):
        j = (i + 1) % n
        f.append((I0 + i, I0 + j, E0 + j, E0 + i)[::-1])      # cara inferior
        f.append((I1 + i, I1 + j, E1 + j, E1 + i))            # cara superior
        f.append((E0 + i, E0 + j, E1 + j, E1 + i))            # pared exterior
        f.append((I0 + i, I1 + i, I1 + j, I0 + j))            # pared interior
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(v, [], f)
    me.validate()
    o = _enlazar(nombre, me, m, padre)
    if biselar:
        bv = o.modifiers.new("bisel", "BEVEL")
        bv.width, bv.segments, bv.limit_method, bv.angle_limit = biselar, 2, "ANGLE", math.radians(40)
    o.data.shade_flat() if hasattr(o.data, "shade_flat") else None
    return o


def _circulo(r, n, fase=0.0):
    return [(r * math.cos(fase + 2 * math.pi * i / n), r * math.sin(fase + 2 * math.pi * i / n)) for i in range(n)]


def _polar_a(puntos, r):
    """mismo número de puntos que `puntos`, sobre un círculo de radio r en sus mismos ángulos"""
    return [(r * math.cos(math.atan2(y, x)), r * math.sin(math.atan2(y, x))) for x, y in puntos]


# ───────────────────────── evolvente ─────────────────────────
def perfil_evolvente(z, modulo, ang_presion=20.0, pasos=8, addendum=1.0, dedendum=1.25, fase=0.0):
    """contorno cerrado (lista de (x, y)) de un engranaje recto exterior con diente de evolvente"""
    a = math.radians(ang_presion)
    r = modulo * z / 2
    rb = r * math.cos(a)
    ra = r + addendum * modulo
    rf = max(r - dedendum * modulo, modulo * .5)
    inv = lambda ang: math.tan(ang) - ang  # noqa: E731
    th_p = math.pi / (2 * z)
    off = th_p + inv(a)
    t_a = math.sqrt(max((ra / rb) ** 2 - 1, 0))
    r0 = max(rb, rf)
    t_0 = math.sqrt(max((r0 / rb) ** 2 - 1, 0))
    pts = []
    for k in range(z):
        c = fase + 2 * math.pi * k / z
        flanco = []
        for i in range(pasos + 1):
            t = t_0 + (t_a - t_0) * i / pasos
            rr = rb * math.sqrt(1 + t * t)
            phi = t - math.atan(t)
            flanco.append((rr, phi))
        der = [(rr, c - off + phi) for rr, phi in flanco]
        izq = [(rr, c + off - phi) for rr, phi in reversed(flanco)]
        if rf < rb:
            der = [(rf, c - off)] + der
            izq = izq + [(rf, c + off)]
        punta = [(ra, der[-1][1] + (izq[0][1] - der[-1][1]) * s / 3) for s in (1, 2)]
        diente = der + punta + izq
        sig = fase + 2 * math.pi * (k + 1) / z - off
        fondo = [(rf, izq[-1][1] + (sig - izq[-1][1]) * s / 4) for s in (1, 2, 3)]
        pts += [(rr * math.cos(an), rr * math.sin(an)) for rr, an in diente + fondo]
    return pts


def engranaje(z=24, modulo=.004, ancho=.02, agujero=None, m=None, nombre="engranaje", padre=None, fase=0.0, aligerado=False):
    m = m or acero()
    perfil = perfil_evolvente(z, modulo, fase=fase)
    r = modulo * z / 2
    agujero = agujero if agujero is not None else r * .28
    o = _anillo_extruido(nombre, _polar_a(perfil, agujero), perfil, -ancho / 2, ancho / 2, m, padre, biselar=modulo * .12)
    if aligerado and z >= 30:                                 # alma rebajada: se ve más "de verdad"
        ri, re_ = agujero * 1.6, r - 2.4 * modulo
        for s in (-1, 1):
            cara = _anillo_extruido(nombre + "_alma", _circulo(ri, 64), _circulo(re_, 64), s * ancho * .28, s * ancho * .5 + s * .0001,
                                    hierro_fundido(), o)
            cara.name = nombre + "_alma"
    o["radio_primitivo"], o["dientes"] = r, z
    return o


def perfil_interior(z, modulo, ang_presion=20.0, pasos=8, fase=0.0):
    """hueco de una corona interior: mismo perfil que un exterior con addendum y dedendum cambiados"""
    return perfil_evolvente(z, modulo, ang_presion, pasos, addendum=1.25, dedendum=1.0, fase=fase + math.pi / z)


def corona_interior(z=60, modulo=.004, ancho=.02, borde=.012, m=None, nombre="corona", padre=None, fase=0.0):
    m = m or acero()
    hueco = perfil_interior(z, modulo, fase=fase)
    r = modulo * z / 2
    o = _anillo_extruido(nombre, _polar_a(hueco, r + 1.25 * modulo + borde), hueco, -ancho / 2, ancho / 2, m, padre, biselar=modulo * .12)
    o["radio_primitivo"], o["dientes"] = r, z
    return o


# ───────────────────────── planetario ─────────────────────────
def _dentro(poligono, pts):
    """punto dentro de polígono (par-impar, vectorizado con numpy)"""
    import numpy as np
    P = np.asarray(poligono, float)
    q = np.asarray(pts, float)
    x, y = q[:, 0:1], q[:, 1:2]
    x1, y1 = P[:, 0], P[:, 1]
    x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
    cruza = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / np.where(y2 == y1, 1e-12, y2 - y1) + x1)
    return cruza.sum(axis=1) % 2 == 1


def _rot(pts, ang, cx=0.0, cy=0.0):
    c, s = math.cos(ang), math.sin(ang)
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in pts]


def _mejor_fase(fijo_pts, movil_local, z_movil, cx, cy, fuera=False, muestras=48):
    """fase del engranaje móvil (en su centro cx, cy) con menos interferencia con el fijo"""
    mejor, peor = 0.0, 1e9
    for i in range(muestras):
        f = 2 * math.pi / z_movil * i / muestras
        p = _rot(movil_local, f, cx, cy)
        d = _dentro(fijo_pts, p)
        malos = (~d).sum() if fuera else d.sum()
        if malos < peor:
            mejor, peor = f, malos
    return mejor


def planetario(zs=24, zp=18, n=3, modulo=.004, ancho=.022, z=0.0, m_sol=None, m_sat=None, m_cor=None, m_porta=None, nombre="pl"):
    """Tren epicicloidal. zr = zs + 2·zp. Comprueba que (zs + zr) / n sea entero (si no, los satélites no caben)."""
    zr = zs + 2 * zp
    if (zs + zr) % n:
        raise ValueError(f"planetario {zs}/{zp}/{n}: (zs+zr)/n no es entero")
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    raiz.location = (0, 0, z)
    rc = modulo * (zs + zp) / 2
    sol_pts = perfil_evolvente(zs, modulo)
    sat_pts = perfil_evolvente(zp, modulo)
    sol = engranaje(zs, modulo, ancho, m=m_sol or acero_pulido(), nombre=f"{nombre}_sol", padre=raiz)
    porta = bpy.data.objects.new(f"{nombre}_porta", None)
    bpy.context.scene.collection.objects.link(porta)
    porta.parent = raiz
    sats = []
    for i in range(n):
        th = 2 * math.pi * i / n
        cx, cy = rc * math.cos(th), rc * math.sin(th)
        f = _mejor_fase(sol_pts, sat_pts, zp, cx, cy)
        piv = bpy.data.objects.new(f"{nombre}_eje{i}", None)
        bpy.context.scene.collection.objects.link(piv)
        piv.parent, piv.location = porta, (cx, cy, 0)
        s = engranaje(zp, modulo, ancho * .96, m=m_sat or acero(), nombre=f"{nombre}_sat{i}", padre=piv)
        s.rotation_euler.z = f
        cilindro(cx, cy, 0, modulo * zp * .11, ancho * 1.6, acero_pulido()).parent = porta   # bulón
        sats.append((piv, s, f))
    # fase de la corona: la que menos choca con el satélite 0
    piv0, s0, f0 = sats[0]
    sat0 = _rot(sat_pts, f0, rc, 0)
    hueco = perfil_interior(zr, modulo)
    mejor, peor = 0.0, 1e9
    for i in range(48):
        f = 2 * math.pi / zr * i / 48
        malos = (~_dentro(_rot(hueco, f), sat0)).sum()
        if malos < peor:
            mejor, peor = f, malos
    cor = corona_interior(zr, modulo, ancho, m=m_cor or acero(), nombre=f"{nombre}_corona", padre=raiz)
    cor.rotation_euler.z = mejor
    # portasatélites: dos platos con agujeros donde van los bulones
    mp = m_porta or aluminio_fundido()
    plato = _anillo_extruido(f"{nombre}_plato", _circulo(modulo * zs * .2, 96), _circulo(rc + modulo * zp * .25, 96),
                             -ancho * .62 - .004, -ancho * .62, mp, porta)          # solo el de abajo: se ve el engrane
    plato.name = f"{nombre}_plato"
    for i in range(n):                                     # brazos arriba (araña), dejan ver sol y satélites
        th = 2 * math.pi * i / n
        b = caja(modulo * zs * .25, -modulo * 2.2, ancho * .62, rc, modulo * 2.2, ancho * .62 + .004, mp, f"{nombre}_brazo")
        b.rotation_euler.z = th
        b.parent = porta
    return dict(raiz=raiz, sol=sol, porta=porta, sats=sats, corona=cor, zs=zs, zp=zp, zr=zr, n=n, fase_corona=mejor)


def _lineal(o, prop, idx, v0, v1, f0, f1):
    """ángulo lineal en el tiempo con extrapolación: el plano puede durar lo que quiera"""
    arr = getattr(o, prop)
    arr[idx] = v0
    o.keyframe_insert(prop, index=idx, frame=f0)
    arr[idx] = v1
    o.keyframe_insert(prop, index=idx, frame=f1)
    ad = o.animation_data.action
    try:
        curvas = ad.fcurves
    except AttributeError:
        curvas = [fc for ly in ad.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]
    for fc in curvas:
        if fc.data_path == prop and fc.array_index == idx:
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"
            fc.extrapolation = "LINEAR"


def animar_planetario(p, w_sol=0.0, w_porta=0.0, f0=1, f1=31):
    """w en radianes por segundo. Ecuación de Willis: zs·(ws − wc) = −zr·(wr − wc). Los satélites giran con
    wp_rel = −(ws − wc)·zs/zp respecto al portasatélites. Devuelve la velocidad de la corona."""
    zs, zp, zr = p["zs"], p["zp"], p["zr"]
    wr = w_porta - (w_sol - w_porta) * zs / zr
    wp = -(w_sol - w_porta) * zs / zp
    dt = (f1 - f0) / FPS
    _lineal(p["sol"], "rotation_euler", 2, 0, w_sol * dt, f0, f1)
    _lineal(p["porta"], "rotation_euler", 2, 0, w_porta * dt, f0, f1)
    _lineal(p["corona"], "rotation_euler", 2, p["fase_corona"], p["fase_corona"] + wr * dt, f0, f1)
    for piv, s, f in p["sats"]:
        _lineal(s, "rotation_euler", 2, f, f + wp * dt, f0, f1)
    return wr


def bucle_planetario(p, dientes_sol_por_bucle=2, frames=60):
    """velocidad del sol (portasatélites quieto) para que el bucle de `frames` cierre exacto"""
    return 2 * math.pi * dientes_sol_por_bucle / p["zs"] / (frames / FPS)


# ───────────────────────── convertidor de par ─────────────────────────
def _alabes(nombre, n, r0, r1, z0, z1, curva, m, padre, grosor=.0025):
    """álabes curvos: placas finas entre r0 y r1, torcidas `curva` radianes"""
    piezas_ = []
    for i in range(n):
        a = 2 * math.pi * i / n
        v, f = [], []
        seg = 6
        for j in range(seg + 1):
            t = j / seg
            r = r0 + (r1 - r0) * t
            zt = z0 + (z1 - z0) * math.sin(t * math.pi) * .0 + (z1 - z0) * (1 - (2 * t - 1) ** 2) * .0
            ang = a + curva * (t - .5)
            for dz in (z0, z1):
                for dg in (-grosor / 2, grosor / 2):
                    v.append((r * math.cos(ang) - dg * math.sin(ang), r * math.sin(ang) + dg * math.cos(ang), dz + zt * 0))
        for j in range(seg):
            b = j * 4
            c = b + 4
            f += [(b, c, c + 1, b + 1), (b + 2, b + 3, c + 3, c + 2), (b, b + 2, c + 2, c), (b + 1, c + 1, c + 3, b + 3)]
        f += [(0, 1, 3, 2), (seg * 4, seg * 4 + 2, seg * 4 + 3, seg * 4 + 1)]
        me = bpy.data.meshes.new(nombre)
        me.from_pydata(v, [], f)
        piezas_.append(_enlazar(f"{nombre}{i}", me, m, padre))
    return piezas_


def convertidor_par(r=.15, prof=.11, alabes=28, cortar=True, z=0.0, nombre="conv", particulas=72):
    """Convertidor de par a lo largo del eje Z: bomba (unida al motor) en z<0, turbina (a la caja) en z>0, estátor en medio.
    Devuelve dict con raiz, bomba, turbina, estator, aceite (partículas) y cortes."""
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    raiz.location = (0, 0, z)
    partes = {}
    for clave, sgn, col in (("bomba", -1, "#c9cdd2"), ("turbina", 1, "#e0b457")):
        e = bpy.data.objects.new(f"{nombre}_{clave}", None)
        bpy.context.scene.collection.objects.link(e)
        e.parent = raiz
        m = _rayado(_principled(f"{nombre}_{clave}_m", col, 1.0, .3))
        # cuenco (media toroide) como anillo extruido escalonado
        for k in range(5):
            r0_ = r * (.42 + .11 * k)
            prof_k = prof * .5 * math.sin(math.pi * (k + .5) / 5) + .004
            _anillo_extruido(f"{nombre}_{clave}_cuenco", _circulo(r0_, 96), _circulo(r0_ + r * .11, 96),
                             sgn * prof_k, sgn * (prof_k + .003), m, e)
        _alabes(f"{nombre}_{clave}_alabe", alabes, r * .42, r * .97, sgn * .004, sgn * prof * .45, .5 * sgn, m, e)
        partes[clave] = e
    est = bpy.data.objects.new(f"{nombre}_estator", None)
    bpy.context.scene.collection.objects.link(est)
    est.parent = raiz
    _alabes(f"{nombre}_estator_alabe", 14, r * .22, r * .42, -prof * .16, prof * .16, 1.1, _principled("estator_m", "#5f8fd1", 1, .35), est)
    _anillo_extruido(f"{nombre}_estator_cubo", _circulo(r * .14, 64), _circulo(r * .22, 64), -prof * .18, prof * .18, aluminio_fundido(), est)
    partes["estator"] = est
    # carcasa exterior (se suelda a la bomba) en rayos X y eje
    carc = _anillo_extruido(f"{nombre}_carcasa", _circulo(r * 1.02, 128), _circulo(r * 1.06, 128), -prof * .62, prof * .62, rayos_x(), raiz)
    cilindro(0, 0, z, r * .12, prof * 3.2, acero_pulido()).parent = raiz
    # aceite: partículas que recorren el toro (bomba → turbina → estátor → bomba)
    ac = []
    mat_ac = aceite()
    for i in range(particulas):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r * .03, segments=12, ring_count=8)
        o = bpy.context.object
        o.data.materials.append(mat_ac)
        o.parent = raiz
        o.name = f"{nombre}_aceite{i}"
        ac.append(o)
    partes.update(raiz=raiz, carcasa=carc, aceite=ac, r=r, prof=prof, alabes=alabes)
    return partes


def animar_convertidor(c, w_bomba=12.0, w_turbina=0.0, caudal=1.0, f0=1, f1=61, bucle=True):
    """w en rad/s. Con la turbina quieta (D y freno pisado) el aceite circula fuerte y se calienta: caudal ~ deslizamiento.
    Si bucle, ajusta las velocidades para que el plano de f0 a f1 cierre exacto."""
    dt = (f1 - f0) / FPS
    if bucle:
        paso = 2 * math.pi / c["alabes"]
        w_bomba = round(w_bomba * dt / paso) * paso / dt
        w_turbina = round(w_turbina * dt / paso) * paso / dt
    _lineal(c["bomba"], "rotation_euler", 2, 0, w_bomba * dt, f0, f1)
    _lineal(c["turbina"], "rotation_euler", 2, 0, w_turbina * dt, f0, f1)
    r, prof = c["r"], c["prof"]
    n = len(c["aceite"])
    vueltas = 1 if caudal > .05 else 0                      # vuelta poloidal por bucle
    avance = 2 * math.pi * round(max(w_bomba, 0) * dt / (2 * math.pi) * 0.25 * n) / n   # arrastre toroidal, múltiplo del paso
    for i, o in enumerate(c["aceite"]):
        fase_p = 2 * math.pi * ((i * 7) % n) / n
        fase_t = 2 * math.pi * i / n
        for f in range(f0, f1 + 1):
            t = (f - f0) / (f1 - f0)
            b = fase_p + 2 * math.pi * vueltas * t * caudal if caudal > .05 else fase_p
            ph = fase_t + avance * t
            rr = r * .69 + r * .27 * math.cos(b)
            zz = prof * .33 * math.sin(b)
            o.location = (rr * math.cos(ph), rr * math.sin(ph), zz)
            o.keyframe_insert("location", frame=f)
        try:
            curvas = o.animation_data.action.fcurves
        except AttributeError:
            a = o.animation_data.action
            curvas = [fc for ly in a.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]
        for fc in curvas:
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"


# ───────────────────────── embragues ─────────────────────────
def paquete_embragues(n=5, r_in=.06, r_out=.11, z=0.0, eje="Z", nombre="emb"):
    """discos alternos: acero (dientes fuera, van a la carcasa) y fricción (dientes dentro, van al eje), pistón y tambor"""
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    raiz.location = (0, 0, z)
    if eje == "X":
        raiz.rotation_euler = (0, math.pi / 2, 0)
    discos = []
    for i in range(2 * n):
        acero_ = i % 2 == 0
        d = _anillo_extruido(f"{nombre}_disco{i}", _circulo(r_in * (1.08 if acero_ else 1.0), 96), _circulo(r_out * (1.0 if acero_ else .95), 96),
                             -.0012, .0012, acero() if acero_ else friccion(), raiz)
        if not acero_:                                   # ranuras de la fricción
            for k in range(24):
                a = 2 * math.pi * k / 24
                rr = (r_in + r_out * .95) / 2
                caja(rr * math.cos(a) - .0008, rr * math.sin(a) - .0008, .0012, rr * math.cos(a) + .0008, rr * math.sin(a) + .0008, .00125,
                     _principled("ranura", "#3a2414", 0, .9)).parent = d
        discos.append(d)
    piston = _anillo_extruido(f"{nombre}_piston", _circulo(r_in, 96), _circulo(r_out * 1.02, 96), -.004, .004, pintura("#d4473c", "piston_emb"), raiz)
    tambor = _anillo_extruido(f"{nombre}_tambor", _circulo(r_out * 1.05, 128), _circulo(r_out * 1.12, 128), -.03, .05, rayos_x("#ffd27f", .1), raiz)
    cubo = _anillo_extruido(f"{nombre}_cubo", _circulo(r_in * .4, 64), _circulo(r_in * .98, 64), -.03, .05, acero(), raiz)
    return dict(raiz=raiz, discos=discos, piston=piston, tambor=tambor, cubo=cubo)


def animar_embragues(e, claves, holgura=.0035):
    """claves: [(frame, apriete 0..1)]. Apretado = discos juntos (D). Suelto = separados (N). Interpolación suave."""
    nd = len(e["discos"])
    for f, a in claves:
        sep = holgura * (1 - a)
        for i, d in enumerate(e["discos"]):
            d.location.z = .0026 * i + sep * i
            d.keyframe_insert("location", index=2, frame=f)
        e["piston"].location.z = -.008 - sep * 1.5 + .0
        e["piston"].keyframe_insert("location", index=2, frame=f)
    del nd


# ───────────────────────── selector ─────────────────────────
def palanca_prnd(marcha="D", nombre="palanca"):
    """consola con selector P R N D; la letra de la marcha puesta se ilumina"""
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    cuero = recursos.mat_pbr("cuero_consola", "cuero", escala=.25) or _principled("cuero_liso", "#1a1816", 0, .6)
    negro = _principled("plastico_negro", "#0e0f11", 0, .45)
    cromo = acero_pulido()
    caja(-.12, -.3, 0, .12, .3, .09, negro, "consola").parent = raiz
    caja(-.1, -.26, .09, .1, .26, .1, _principled("panel_brillo", "#050607", .2, .12), "panel").parent = raiz
    caja(-.013, -.19, .099, .013, .12, .102, _principled("ranura_selector", "#000000", 0, .9), "ranura").parent = raiz
    letras = {}
    for i, l in enumerate("PRND"):
        bpy.ops.object.text_add(location=(.055, .09 - i * .065, .101))
        t = bpy.context.object
        t.data.body = l
        t.data.size = .038
        t.data.align_x, t.data.align_y = "CENTER", "CENTER"
        t.data.extrude = .0008
        activa = l == marcha
        t.data.materials.append(luz_color("#ff3b30" if activa else "#e8e8e8", 14 if activa else .8))
        t.parent = raiz
        letras[l] = t
    y = {"P": .09, "R": .025, "N": -.04, "D": -.105}[marcha]
    palo = cilindro(0, y, .15, .011, .1, cromo)
    palo.parent = raiz
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.05, location=(0, y - .01, .235), segments=64, ring_count=32)
    pomo = bpy.context.object
    pomo.scale = (.62, 1.05, 1.25)
    pomo.rotation_euler.x = -.35
    sub = pomo.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 2
    caja(-.028, y - .02, .272, .028, y + .03, .276, cromo, "boton").parent = raiz
    pomo.data.materials.append(cuero)
    bpy.ops.object.shade_smooth()
    pomo.parent = raiz
    bpy.ops.mesh.primitive_cone_add(radius1=.03, radius2=.014, depth=.03, location=(0, y, .113), vertices=32)
    fuelle = bpy.context.object
    fuelle.data.materials.append(cuero)
    bpy.ops.object.shade_smooth()
    fuelle.parent = raiz
    return dict(raiz=raiz, letras=letras, pomo=pomo)


# ───────────────────────── motor ─────────────────────────
def motor_l4(carrera=.086, diametro=.082, biela=.145, separacion=.092, nombre="l4", rayosx=True):
    """Motor de 4 cilindros en línea, cigüeñal a lo largo de X, cilindros hacia +Z."""
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    r = carrera / 2
    cig = bpy.data.objects.new(f"{nombre}_cigueñal", None)
    bpy.context.scene.collection.objects.link(cig)
    cig.parent = raiz
    # cigüeñal plano de 180°: 1 y 4 arriba, 2 y 3 abajo
    fases = [0, math.pi, math.pi, 0]
    x0 = -1.5 * separacion
    for i in range(4):
        x = x0 + i * separacion
        a = fases[i]
        muneq = cilindro(x, 0, 0, .027, .022, acero_pulido(), eje="X")
        muneq.parent = cig
        for s in (-1, 1):                              # brazos del cigüeñal con contrapeso
            b = caja(x + s * .016 - .005, -.02, -r * .9, x + s * .016 + .005, .02, r * .9, hierro_fundido(), "brazo")
            b.rotation_euler.x = a
            b.parent = cig
            cp = cilindro(x + s * .016, -r * math.sin(a) * -1.0, -r * math.cos(a) * 1.0, .045, .01, hierro_fundido(), eje="X")
            cp.parent = cig
        mp = cilindro(x, r * math.sin(a), r * math.cos(a), .022, .024, acero_pulido(), eje="X")   # muñequilla
        mp.parent = cig
    for i in range(5):
        cilindro(x0 - separacion / 2 + i * separacion, 0, 0, .026, .02, acero_pulido(), eje="X").parent = cig
    pist, bielas, bujias = [], [], []
    m_pist = _rayado(_principled("piston_m", "#cfd2d6", 1, .25))
    m_biela = _rayado(_principled("biela_m", "#8e949b", 1, .3))
    for i in range(4):
        x = x0 + i * separacion
        p = bpy.data.objects.new(f"{nombre}_piston{i}", None)
        bpy.context.scene.collection.objects.link(p)
        p.parent = raiz
        cuerpo = cilindro(x, 0, 0, diametro / 2 * .985, .055, m_pist)
        cuerpo.parent = p
        cuerpo.location = (x, 0, .012)
        for k in range(3):
            aro = _anillo_extruido("segmento", _circulo(diametro / 2 * .95, 64), _circulo(diametro / 2 * .99, 64), .028 + k * .006, .0305 + k * .006,
                                   _principled("segmento_m", "#2b2d30", 1, .3), p)
            aro.location.x = x
        bp = bpy.data.objects.new(f"{nombre}_biela{i}", None)
        bpy.context.scene.collection.objects.link(bp)
        bp.parent = raiz
        cuerpo_b = caja(x - .009, -.012, 0, x + .009, .012, biela, m_biela, "biela")
        cuerpo_b.parent = bp
        cilindro(x, 0, 0, .03, .02, m_biela, eje="X").parent = bp
        cilindro(x, 0, biela, .016, .022, m_biela, eje="X").parent = bp
        bj = bpy.data.objects.new(f"{nombre}_chispa{i}", bpy.data.lights.new(f"chispa{i}", "POINT"))
        bj.data.color, bj.data.shadow_soft_size = (.55, .75, 1), .005
        bpy.context.scene.collection.objects.link(bj)
        bj.parent = raiz
        bj.location = (x, 0, r + biela + .035)
        pist.append(p)
        bielas.append(bp)
        bujias.append(bj)
    bloque = None
    if rayosx:
        alto = carrera + biela + .09
        bloque = caja(x0 - separacion * .6, -.065, -.02, -x0 + separacion * .6, .065, alto, rayos_x(), "bloque")
        bloque.parent = raiz
        for i in range(4):
            x = x0 + i * separacion
            _anillo_extruido("camisa", _circulo(diametro / 2, 64), _circulo(diametro / 2 + .003, 64), r + biela * .55, alto - .01,
                             rayos_x("#9fe0ff", .2), raiz).location.x = x
    return dict(raiz=raiz, cig=cig, pistones=pist, bielas=bielas, bujias=bujias, fases=fases, r=r, l=biela, x0=x0, sep=separacion, bloque=bloque)


def animar_motor(m, vueltas=1, f0=1, f1=61, chispa=True):
    """cinemática biela-manivela exacta, fotograma a fotograma: y = r·cosθ + √(l² − r²·sin²θ).
    `vueltas` del cigüeñal entre f0 y f1 (bucle perfecto si es entero). Orden de encendido 1-3-4-2."""
    r, l = m["r"], m["l"]
    _lineal(m["cig"], "rotation_euler", 0, 0, -2 * math.pi * vueltas, f0, f1)
    orden = {0: 0, 2: 1, 3: 2, 1: 3}                       # cilindro → turno de explosión (cada 180°)
    for f in range(f0, f1 + 1):
        th = 2 * math.pi * vueltas * (f - f0) / (f1 - f0)
        for i in range(4):
            a = th + m["fases"][i]
            yc, zc = r * math.sin(a), r * math.cos(a)        # muñequilla (gira en -X: ángulo positivo = este signo)
            zp = zc + math.sqrt(l * l - yc * yc)
            p, b = m["pistones"][i], m["bielas"][i]
            p.location.z = zp - (r + l) + r + l - l          # cuerpo del pistón modelado en z=0 → se sube a zp
            p.location.z = zp
            p.keyframe_insert("location", index=2, frame=f)
            b.location = (0, yc, zc)
            b.rotation_euler.x = math.atan2(yc, zp - zc)
            b.keyframe_insert("location", frame=f)
            b.keyframe_insert("rotation_euler", index=0, frame=f)
            if chispa:
                ciclo = (th / math.pi) % 4                   # 4 carreras de 180° en 2 vueltas
                turno = orden[i]
                d = (ciclo - turno) % 4
                m["bujias"][i].data.energy = 60 * math.exp(-d * 9) if d < .5 else 0
                m["bujias"][i].data.keyframe_insert("energy", frame=f)


# ───────────────────────── frenos y rueda ─────────────────────────
def freno_disco(r=.15, grosor=.028, temperatura=0.0, nombre="freno", eje="Y"):
    """disco ventilado y perforado con pinza. temperatura 0..1 = del metal frío al rojo vivo (brillo del disco)"""
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    if eje == "Y":
        raiz.rotation_euler = (math.pi / 2, 0, 0)
    disco = bpy.data.objects.new(f"{nombre}_disco", None)
    bpy.context.scene.collection.objects.link(disco)
    disco.parent = raiz
    m = acero()
    if temperatura > 0:
        col = (1.0, .06 + .1 * temperatura, .01)
        m = _principled(f"disco_caliente_{temperatura:.2f}", "#6e6e70", 1, .35,
                        **{"Emission Color": (*col, 1), "Emission Strength": 4 * temperatura ** 2})
    for s in (-1, 1):
        _anillo_extruido(f"{nombre}_pista", _circulo(r * .55, 160), _circulo(r, 160), s * grosor * .2, s * grosor / 2, m, disco)
    for k in range(36):                                  # aletas de ventilación
        a = 2 * math.pi * k / 36
        caja(r * .56, -.002, -grosor * .2, r * .98, .002, grosor * .2, hierro_fundido(), "aleta").parent = disco
        disco.children[-1].rotation_euler.z = a
    hueco = _principled("taladro", "#0b0b0c", 0, .8)
    for k in range(30):                                  # taladros en tres coronas, desfasados
        a = 2 * math.pi * k / 30
        rr = r * (.66, .77, .88)[k % 3]
        for s in (-1, 1):
            h = cilindro(rr * math.cos(a), rr * math.sin(a), s * (grosor / 2 + .0004), r * .028, .0012, hueco, v=16)
            h.parent = disco
    _anillo_extruido(f"{nombre}_campana", _circulo(r * .22, 96), _circulo(r * .56, 96), grosor / 2, grosor / 2 + .04, pintura("#2b2e33", "campana"), disco)
    pinza = caja(-r * .3, r * .62, -grosor * 1.6, r * .3, r * 1.12, grosor * 1.6, pintura("#c8222a", "pinza_roja"), "pinza")
    pinza.parent = raiz
    bv = pinza.modifiers.new("bisel", "BEVEL"); bv.width, bv.segments = r * .06, 4
    pinza.modifiers.new("suave", "WEIGHTED_NORMAL")
    for s in (-1, 1):
        caja(-r * .26, r * .66, s * grosor * .55, r * .26, r * .98, s * (grosor * .55 + .012), friccion(), "pastilla").parent = raiz
    return dict(raiz=raiz, disco=disco, pinza=pinza)


def rueda(r=.32, ancho=.22, radios=5, nombre="rueda"):
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    bpy.ops.mesh.primitive_torus_add(major_radius=r - ancho * .28, minor_radius=ancho * .42, major_segments=96, minor_segments=24,
                                     location=(0, 0, 0), rotation=(math.pi / 2, 0, 0))
    neu = bpy.context.object
    neu.scale.y = 1.05
    neu.data.materials.append(goma())
    bpy.ops.object.shade_smooth()
    neu.parent = raiz
    llanta = _rayado(_principled("llanta", "#c7cbd0", 1, .22))
    _anillo_extruido("llanta_aro", _circulo(r * .62, 96), _circulo(r * .66, 96), -ancho * .42, ancho * .42, llanta, raiz).rotation_euler.x = math.pi / 2
    for k in range(radios):
        a = 2 * math.pi * k / radios
        rad = caja(-.018, -.02, r * .12, .018, .02, r * .63, llanta, "radio")
        rad.rotation_euler = (math.pi / 2, a, 0)
        rad.parent = raiz
    cilindro(0, 0, 0, r * .13, ancho * .5, llanta, eje="Y").parent = raiz
    return dict(raiz=raiz)


# ───────────────────────── anclas para etiquetas ─────────────────────────

# ───────────────────────── coche eléctrico ─────────────────────────
def bateria_pack(filas=4, columnas=6, x0=0.0, y0=0.0, z=0.0, modulo=(.30, .17, .09), nombre="bateria", carga=1.0):
    """pack de baterías de suelo: bandeja de aluminio, módulos con celdas cilíndricas y barras de cobre.
    carga 0..1 ilumina los módulos (de verde a rojo) para enseñar el nivel."""
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    raiz.location = (x0, y0, z)
    mx, my, mz = modulo
    gap = .02
    W, L = columnas * (mx + gap) + gap, filas * (my + gap) + gap
    caja(-W / 2 - .02, -L / 2 - .02, -.02, W / 2 + .02, L / 2 + .02, 0, aluminio_fundido(), "bandeja").parent = raiz
    for k, (a, b) in enumerate(((-W / 2 - .02, -W / 2), (W / 2, W / 2 + .02))):
        caja(a, -L / 2 - .02, 0, b, L / 2 + .02, mz * .7, aluminio_fundido(), "borde").parent = raiz
    col = (.1 + .9 * (1 - carga), .25 + .65 * carga, .2)
    hexcol = "#%02x%02x%02x" % tuple(int(v * 255) for v in col)
    celda = _principled("celda", "#20242a", .2, .35)
    tapa = pintura("#e8edf2", "tapa_modulo", .5)
    for i in range(columnas):
        for j in range(filas):
            cx = -W / 2 + gap + mx / 2 + i * (mx + gap)
            cy = -L / 2 + gap + my / 2 + j * (my + gap)
            caja(cx - mx / 2, cy - my / 2, 0, cx + mx / 2, cy + my / 2, mz * .12, tapa, "base_mod").parent = raiz
            for a in range(6):
                for b in range(3):
                    cilindro(cx - mx / 2 + mx * (a + .5) / 6, cy - my / 2 + my * (b + .5) / 3, mz * .55, min(mx / 6, my / 3) * .42, mz * .8, celda, v=16).parent = raiz
            caja(cx - mx / 2, cy - my / 2 - .002, mz * .95, cx + mx / 2, cy - my / 2 + .006, mz, luz_color(hexcol, 3), "led").parent = raiz
            caja(cx - mx * .45, cy - .006, mz * .96, cx + mx * .45, cy + .006, mz * 1.02, cobre(), "barra").parent = raiz
    return dict(raiz=raiz, ancho=W, largo=L)


def motor_electrico(r=.11, largo=.16, polos=8, ranuras=36, z=0.0, nombre="emotor", rayosx=True):
    """motor síncrono de imanes: estátor de chapas con bobinas de cobre, rotor con imanes (norte rojo, sur azul) y eje.
    Eje a lo largo de X. Devuelve rotor para animarlo."""
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    raiz.location = (0, 0, z)
    raiz.rotation_euler = (0, math.pi / 2, 0)
    _anillo_extruido(f"{nombre}_estator", _circulo(r * .66, 144), _circulo(r, 144), -largo / 2, largo / 2, acero(), raiz)
    for k in range(ranuras):                                   # bobinas: cobre asomando por delante y por detrás
        a = 2 * math.pi * k / ranuras
        for s in (-1, 1):
            o = caja(r * .68, -.006, -.012, r * .9, .006, .012, cobre(), "bobina")
            o.parent = raiz
            o.location = (0, 0, s * (largo / 2 + .012))
            o.rotation_euler.z = a
    rotor = bpy.data.objects.new(f"{nombre}_rotor", None)
    bpy.context.scene.collection.objects.link(rotor)
    rotor.parent = raiz
    _anillo_extruido(f"{nombre}_nucleo", _circulo(r * .12, 96), _circulo(r * .56, 96), -largo / 2, largo / 2, acero_pulido(), rotor)
    norte, sur = pintura("#d63a3a", "iman_n", .3), pintura("#2f63d6", "iman_s", .3)
    for k in range(polos):
        a = 2 * math.pi * k / polos
        o = caja(r * .555, -r * .17, -largo / 2, r * .645, r * .17, largo / 2, norte if k % 2 == 0 else sur, "iman")
        o.parent = rotor
        o.rotation_euler.z = a
    cilindro(0, 0, 0, r * .11, largo * 2.2, acero_pulido(), v=32).parent = rotor
    if rayosx:
        _anillo_extruido(f"{nombre}_carcasa", _circulo(r * 1.02, 144), _circulo(r * 1.12, 144), -largo / 2 - .03, largo / 2 + .03, rayos_x(), raiz)
    return dict(raiz=raiz, rotor=rotor, polos=polos)


def inversor(x=0.0, y=0.0, z=0.0, nombre="inversor"):
    """caja del inversor (corriente continua de la batería → alterna trifásica para el motor) con sus tres cables naranjas"""
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    raiz.location = (x, y, z)
    caja(-.12, -.09, 0, .12, .09, .08, aluminio_fundido(), "caja_inv").parent = raiz
    for k in range(9):
        caja(-.11 + k * .0275, -.09, .08, -.1 + k * .0275, .09, .1, aluminio_fundido(), "aleta_inv").parent = raiz
    return raiz


def cable_alta(p0, p1, r=.012, nombre="cable_ht"):
    """cable de alta tensión naranja (como en los coches reales) de p0 a p1, con una curva suave"""
    import bmesh
    curva = bpy.data.curves.new(nombre, "CURVE")
    curva.dimensions, curva.bevel_depth, curva.bevel_resolution = "3D", r, 4
    sp = curva.splines.new("BEZIER")
    sp.bezier_points.add(1)
    for bp, p in zip(sp.bezier_points, (p0, p1)):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = bpy.data.objects.new(nombre, curva)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(pintura("#ff7a00", "naranja_ht", .45))
    return o


def flujo(puntos, n=24, color="#5fd1ff", r=.012, f0=1, f1=61, nombre="flujo"):
    """partículas de energía que recorren una polilínea en bucle exacto (f0..f1)"""
    import numpy as np
    P = np.array(puntos, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    acum = np.concatenate([[0], np.cumsum(seg)])
    L = acum[-1]
    m = luz_color(color, 10)

    def en(d):
        d = d % L
        i = min(len(seg) - 1, int(np.searchsorted(acum, d, side="right") - 1))
        u = (d - acum[i]) / max(seg[i], 1e-9)
        return tuple(P[i] + (P[i + 1] - P[i]) * u)
    objs = []
    for k in range(n):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=12, ring_count=6, location=en(L * k / n))
        o = bpy.context.object
        o.name = f"{nombre}_{k}"
        o.data.materials.append(m)
        for f in range(f0, f1 + 1, 2):                          # una vuelta completa por bucle: cierra perfecto
            o.location = en(L * k / n + L * (f - f0) / (f1 - f0))
            o.keyframe_insert("location", frame=f)
        objs.append(o)
    return objs


def anclas(puntos: dict, ruta: Path, f0: int, f1: int):
    """Guarda {nombre: [[x, y, visible], …]} en píxeles de 1920x1080 por fotograma (f0..f1) para que el montaje dibuje
    etiquetas con línea que siguen a cada pieza aunque la cámara vuele. puntos: {nombre: objeto o (x, y, z)}"""
    from bpy_extras.object_utils import world_to_camera_view
    S = bpy.context.scene
    out = {k: [] for k in puntos}
    for f in range(f0, f1 + 1):
        S.frame_set(f)
        for k, p in puntos.items():
            w = p.matrix_world.translation if isinstance(p, bpy.types.Object) else Vector(p)
            v = world_to_camera_view(S, S.camera, w)
            out[k].append([round(v.x * 1920, 1), round((1 - v.y) * 1080, 1), int(v.z > 0 and 0 <= v.x <= 1 and 0 <= v.y <= 1)])
    S.frame_set(f0)
    viejo = json.loads(ruta.read_text()) if ruta.exists() else {}
    viejo.update(out)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(viejo))
