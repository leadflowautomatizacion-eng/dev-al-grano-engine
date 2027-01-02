"""Prueba 3D (Blender por código): cap. 1, la gravedad falla en la galería bajo Park Avenue.
Personajes articulados (FK) construidos por código, estilo toon (Workbench: color plano + sombra + contorno).
uso: python tres_d/tunel_3d.py <carpeta_png> [frame_ini frame_fin]"""
import math, os, random, sys
import bpy
from mathutils import Vector, Euler

FPS, FIN = 30, 20.2
PASO, LANZA, CHOQUE = 13.7, 15.6, 16.05
S = math.sin
def cl(x, a=0., b=1.): return max(a, min(b, x))
def ease(x): x = cl(x); return x * x * (3 - 2 * x)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
MATS = {}
def mat(hexc):
    if hexc not in MATS:
        m = bpy.data.materials.new(hexc); h = hexc.lstrip("#")
        m.diffuse_color = tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (1,)
        MATS[hexc] = m
    return MATS[hexc]

def obj(kind, loc=(0, 0, 0), scale=(1, 1, 1), color="#888888", parent=None, rot=(0, 0, 0), bevel=0, **kw):
    getattr(bpy.ops.mesh, "primitive_" + kind + "_add")(location=loc, rotation=rot, **kw)
    o = bpy.context.object; o.scale = scale
    o.data.materials.append(mat(color))
    if kind == "cube" and bevel:
        m = o.modifiers.new("b", "BEVEL"); m.width = bevel; m.segments = 4; m.limit_method = "NONE"
        bpy.ops.object.shade_smooth()
    if kind in ("uv_sphere", "cylinder", "cone", "torus"):
        bpy.ops.object.shade_smooth()
    if parent: o.parent = parent
    return o

def vacio(loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new("e", None); sc.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o

# ───────── personaje articulado ─────────
class Tipo:
    def __init__(self, x, chaqueta, pantalon, piel="#f1c9a5", pelo="#2a1c16", casco=True, tubo=False):
        self.raiz = vacio((x, 0, 0.98))                      # cadera
        r = self.raiz
        self.torso = vacio((0, 0, 0), r)
        obj("cube", (0, 0, .30), (.115, .185, .28), chaqueta, self.torso, bevel=.7)
        obj("cube", (.045, 0, .5), (.08, .15, .07), chaqueta, self.torso, bevel=.6)
        obj("cube", (0, 0, .02), (.11, .17, .1), pantalon, self.torso, bevel=.6)
        obj("cylinder", (0, 0, .62), (.05, .05, .06), piel, self.torso, vertices=12)
        self.cabeza = vacio((0, 0, .6), self.torso)
        c = self.cabeza
        obj("uv_sphere", (0, 0, .16), (.17, .16, .18), piel, c, segments=32, ring_count=20)
        for i in ([] if casco else range(9)):                # pelo en mechones
            a = i / 9 * 2 * math.pi
            obj("cone", (.06 * math.cos(a) - .02, .07 * math.sin(a), .26), (.07, .07, .11), pelo, c,
                rot=(.5 * math.sin(a), -.6 + .5 * math.cos(a), 0), vertices=8)
        obj("uv_sphere", (-.01, 0, .22), (.15, .145, .09), pelo, c, segments=16, ring_count=8)
        for sy in (-1, 1):                                   # ojos grandes
            obj("uv_sphere", (.138, sy * .062, .165), (.04, .042, .055), "#ffffff", c, segments=16, ring_count=10)
            obj("uv_sphere", (.168, sy * .062, .16), (.014, .032, .042), "#4a2a18", c, segments=14, ring_count=8)
            obj("uv_sphere", (.178, sy * .062, .158), (.006, .016, .022), "#0d0806", c, segments=10, ring_count=6)
            obj("uv_sphere", (.182, sy * .062 + .01, .178), (.004, .008, .008), "#ffffff", c, segments=8, ring_count=4)
            obj("cube", (.15, sy * .064, .235), (.008, .04, .008), pelo, c, rot=(sy * -.15, 0, 0))
        self.boca = obj("uv_sphere", (.14, 0, .075), (.012, .03, .008), "#5a1a1a", c, segments=10, ring_count=6)
        if casco:
            for i in range(5):                               # flequillo bajo el casco
                obj("cone", (.13, -.08 + i * .04, .2), (.035, .03, .06), pelo, c, rot=(0, 2.2, 0), vertices=6)
            obj("uv_sphere", (0, 0, .2), (.175, .17, .12), "#f2c230", c, segments=20, ring_count=10)
            obj("cylinder", (0, 0, .19), (.2, .19, .012), "#d9a81c", c, vertices=20)
            obj("cube", (.17, 0, .255), (.02, .02, .02), "#ffffff", c)
        if tubo:
            for sy in (-1, 1):
                obj("cylinder", (.13, sy * .09, .1), (.006, .006, .09), "#bfe6f5", c, rot=(1.5708, 0, sy * .9), vertices=8)
        self.brazo, self.codo, self.muslo, self.rodilla = {}, {}, {}, {}
        for lado, sy in (("i", 1), ("d", -1)):
            b = vacio((0, sy * .2, .5), self.torso); self.brazo[lado] = b
            obj("cylinder", (0, 0, -.14), (.055, .055, .15), chaqueta, b, vertices=10)
            e = vacio((0, 0, -.28), b); self.codo[lado] = e
            obj("cylinder", (0, 0, -.12), (.048, .048, .13), chaqueta, e, vertices=10)
            obj("uv_sphere", (0, 0, -.27), (.05, .045, .055), piel, e, segments=10, ring_count=8)
            m = vacio((0, sy * .09, 0), r); self.muslo[lado] = m
            obj("cylinder", (0, 0, -.22), (.075, .075, .23), pantalon, m, vertices=10)
            k = vacio((0, 0, -.45), m); self.rodilla[lado] = k
            obj("cylinder", (0, 0, -.2), (.065, .065, .21), pantalon, k, vertices=10)
            obj("cube", (.05, 0, -.44), (.13, .07, .06), "#3a2a1c", k, bevel=.5)

    def pose(self, x, z, lean, hombro, codo, cadera, rodilla, cabeza=(0, 0, 0), boca=0.0, giro=0.0):
        self.raiz.location = (x, 0, z); self.raiz.rotation_euler = (0, lean, giro)
        self.cabeza.rotation_euler = cabeza
        for L in "id":
            self.brazo[L].rotation_euler = hombro[L]; self.codo[L].rotation_euler = (0, -codo[L], 0)
            self.muslo[L].rotation_euler = (0, -cadera[L], 0); self.rodilla[L].rotation_euler = (0, rodilla[L], 0)
        self.boca.scale = (.012, .03, .008 + .03 * boca)

# ───────── galería ─────────
def galeria():
    L0, L1 = -12, 40
    obj("cube", ((L0 + L1) / 2, 0, -.05), ((L1 - L0) / 2, 2.4, .05), "#2a241e")       # suelo
    obj("cube", ((L0 + L1) / 2, 0, 2.75), ((L1 - L0) / 2, 2.4, .05), "#15120f")       # techo
    for sy in (-1, 1):
        obj("cube", ((L0 + L1) / 2, sy * 2.35, 1.35), ((L1 - L0) / 2, .05, 1.45), "#2f2922")
        for z, g, cc in ((1.9, .09, "#6b4128"), (1.7, .06, "#7a4a2c"), (2.35, .05, "#2f2f33")):
            obj("cylinder", ((L0 + L1) / 2, sy * 2.22, z), (g, g, (L1 - L0) / 2), cc, rot=(0, 1.5708, 0), vertices=12)
    x = L0
    while x < L1:                                                                       # cuadros de acero
        for sy in (-1, 1):
            obj("cube", (x, sy * 2.22, 1.35), (.09, .09, 1.4), "#4a3426")
        obj("cube", (x, 0, 2.62), (.09, 2.3, .09), "#4a3426")
        x += 2.6
    for sy in (-.55, .55):                                                              # raíles y traviesas
        obj("cube", ((L0 + L1) / 2, sy, .06), ((L1 - L0) / 2, .04, .05), "#8a8f96")
    x = L0
    while x < L1:
        obj("cube", (x, 0, .02), (.12, .85, .03), "#2a211a"); x += .7
    lamparas = []
    x = L0 + 1.3
    while x < L1:
        lamparas.append(obj("cube", (x, 2.15, 2.2), (.08, .06, .1), "#ffe09a")); x += 5.2
    charcos = [obj("cylinder", (cx, cy, .008), (r, r * .6, .005), "#121a1f", vertices=24)
               for cx, cy, r in ((3, -1.4, .7), (9.5, 1.3, .9), (15.8, -.9, .6), (21, 1.2, .8))]
    # máquina amarilla de la obra y su jaula
    obj("cube", (21.6, -1.3, .8), (1.4, .8, .8), "#c79a2a")
    obj("cube", (21.6, -1.3, 1.62), (1.45, .85, .04), "#8a6a1c")
    for i in range(7):
        obj("cylinder", (20.3 + i * .43, -.45, .8), (.025, .025, .8), "#3a2e12", vertices=8)
    obj("cylinder", (21.6, -.48, .8), (.38, .38, .05), "#2a241c", rot=(1.5708, 0, 0), vertices=24)
    return lamparas

# ───────── montaje ─────────
lamparas = galeria()
leo = Tipo(0, "#3c4a5c", "#2a3a5c", tubo=True)
mor = Tipo(19.6, "#d0702a", "#3a342c", piel="#c99b78", pelo="#1c1410")
barra = obj("cylinder", (0, 0, 0), (.022, .022, .6), "#6b6f76", vertices=10)
rnd = random.Random(3)
piedras = [(obj("ico_sphere", (0, 0, 0), (s_, s_ * .8, s_ * .7), "#4a4036", subdivisions=1),
            rnd.uniform(12, 21), rnd.uniform(-1.8, 1.8), s_, rnd.uniform(.3, 1.2), rnd.uniform(0, 6))
           for s_ in [rnd.uniform(.03, .09) for _ in range(40)]]
burbujas = [(obj("uv_sphere", (0, 0, -5), (r, r, r), "#bfe3ff", segments=12, ring_count=8),
             20.3 + rnd.uniform(-.5, .5), -.2 + rnd.uniform(-.4, .4), r, rnd.uniform(.5, 1.3))
            for r in [rnd.uniform(.03, .08) for _ in range(12)]]

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 28
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_shadows = True; sh.shadow_intensity = .55
sh.show_object_outline = True; sh.object_outline_color = (.05, .04, .04)
sh.show_cavity = True; sh.cavity_type = "WORLD"; sh.cavity_ridge_factor = .6; sh.cavity_valley_factor = 1.2
sc.display.light_direction = (-.35, .3, .88)
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.film_transparent = False
sc.world = bpy.data.worlds.new("w"); sc.world.color = (0, 0, 0)
sc.display.render_aa = "16"
sc.view_settings.view_transform = "Standard"

def mirar(pos, obj_):
    cam.location = pos
    d = Vector(obj_) - Vector(pos)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

def leo_en(t):
    """devuelve (x, z) de la cadera de Leo y aplica su pose"""
    vel = 1.15
    if t < 9.5:
        ph = t * vel / .62 * math.pi; x = -6 + vel * t
        sw = lambda o: .5 * S(ph + o)
        leo.pose(x, .98 + .03 * abs(S(ph)), .06,
                 {"i": (0, -sw(0), 0), "d": (0, -sw(math.pi), 0)}, {"i": .3 + .2 * max(0, S(ph)), "d": .3 + .2 * max(0, -S(ph))},
                 {"i": -sw(math.pi) * .9, "d": -sw(0) * .9}, {"i": .9 * max(0, S(ph + math.pi / 2)), "d": .9 * max(0, S(ph + 3 * math.pi / 2))},
                 cabeza=(0, 0, .15 * S(t * .7)))
        return x, .98
    x9 = -6 + vel * 9.5
    if t < PASO:
        k = ease((t - 9.5) / .5); mira = ease((t - 10.2) / .4) - ease((t - 11.5) / .4)
        resp = .015 * S(t * 3)
        leo.pose(x9, .98 + resp * .3, .03, {"i": (0, .08, .05), "d": (0, .05, -.05)}, {"i": .25, "d": .25},
                 {"i": 0, "d": .05}, {"i": .05, "d": .08}, cabeza=(0, -.35 * k, .9 * mira - .2 * k), boca=.15 * k)
        return x9, .98
    d = t - PASO
    if t < LANZA:
        ph = d * 1.4; x = x9 + .5 * d
        leo.pose(x, .98, .05, {"i": (0, -.2 * S(ph), .1), "d": (0, .2 * S(ph), -.1)}, {"i": .3, "d": .3},
                 {"i": .3 * S(ph), "d": -.3 * S(ph)}, {"i": .4 * max(0, S(ph)), "d": .4 * max(0, -S(ph))}, cabeza=(0, -.2, 0), boca=.1)
        return x, .98
    u = t - LANZA; xl = x9 + .5 * (LANZA - PASO)
    if t < CHOQUE:
        alt = 1.0 * ease(u / (CHOQUE - LANZA)) ** .6
    else:
        e = t - CHOQUE; alt = 1.0 - .22 * (1 - math.exp(-e * .8)) + .05 * math.exp(-e * 3) * S(e * 14) + .03 * S(e * 1.3)
    a1, a2 = S(u * 4.3), S(u * 3.7 + 1.5)
    leo.pose(xl + .35 * u, .98 + alt, .15 * S(u * 1.5) - .1,
             {"i": (1.2 + .5 * a1, -2.2 - .6 * a2, 0), "d": (-1.2 - .5 * a2, -2.0 - .6 * a1, 0)},
             {"i": .4 + .4 * max(0, a2), "d": .4 + .4 * max(0, a1)},
             {"i": .5 * S(u * 3.3) + .3, "d": .5 * S(u * 3.3 + math.pi) + .3},
             {"i": .8 + .5 * S(u * 3.3 + 1), "d": .8 + .5 * S(u * 3.3 + 4)},
             cabeza=(.15 * S(u * 2), -.45 if t < CHOQUE + .5 else .1 * S(u * 1.5), .2 * S(u * 1.1)),
             boca=1 if t < CHOQUE + 1.2 else .5, giro=.25 * S(u * .6))
    return xl + .35 * u, .98 + alt

def morales(t):
    x = 19.6
    if t < LANZA:
        k = S(t * 2.2)
        mor.pose(x, .98, .25, {"i": (0, -.9 - .2 * k, 0), "d": (0, -1.0 - .2 * k, 0)}, {"i": .9, "d": .9},
                 {"i": .2, "d": -.1}, {"i": .3, "d": .2}, cabeza=(0, .15, math.pi))
        mor.raiz.rotation_euler = (0, .25, math.pi)
        barra.location = (x - .45, -.02, .62 + .08 * k); barra.rotation_euler = (0, 1.2, 0)
        return
    u = t - LANZA; lift = .35 * (1 - math.exp(-u * 1.3)) + .04 * S(u * 2)
    mor.pose(x, .98 + lift, -.1, {"i": (0, -2.4, .2), "d": (0, -.6 - .3 * S(u * 3), 0)}, {"i": .3, "d": .8},
             {"i": .4, "d": -.2}, {"i": .6, "d": .3}, cabeza=(0, -.3, math.pi), boca=.8)
    mor.raiz.rotation_euler = (0, -.1, math.pi)
    bz = max(.03, .62 - .12 * u - .2 * u * u); barra.location = (x - .45 - .1 * u, -.02, bz)
    barra.rotation_euler = (0, 1.2 + .9 * u if bz > .03 else 1.5708, .3 * u)

def camara(t, lx, lz):
    if t < 4:                                 # detrás y bajo, siguiéndole por la galería
        mirar((lx - 3.2 + .4 * t, -.7, 1.0), (lx + 2, .1, 1.2))
    elif t < 6.2:                             # lateral a ras de suelo: los pies
        mirar((lx + .5, -1.9, .25), (lx, 0, .35))
    elif t < 9.5:                             # plano general lateral que le adelanta
        u = (t - 6.2) / 3.3; mirar((lx + 1.6 - 1.2 * u, -2.1, 1.5), (lx + .3, .4, 1.15))
    elif t < 13.5:                            # primer plano frontal, empuje lento
        u = ease((t - 9.5) / 4); mirar((lx + 1.35 - .45 * u, -.25, 1.72), (lx, 0, 1.65 - .05 * u))
    elif t < LANZA:                           # plano medio con Morales al fondo
        mirar((lx - 1.8, -1.7, 1.1), (lx + 3, 0, 1.2))
    elif t < 17.6:                            # contrapicado: sale disparado contra el techo
        u = ease((t - LANZA) / 2); mirar((lx + 1.6, -1.6, .35 + .3 * u), (lx, 0, lz + .5))
    else:                                     # giro alrededor mientras flota
        a = -1.2 + (t - 17.6) * .45
        mirar((lx + 3.0 * math.cos(a), 2.0 * math.sin(a) - .4, 1.5), (lx + .2, 0, lz + .35))

def tiembla(t):
    if t > CHOQUE: return .08 * math.exp(-(t - CHOQUE) * 3.5)
    if 12 < t < LANZA: return .006 * (t - 12)
    return 0

def frame(f):
    t = f / FPS
    lx, lz = leo_en(t); morales(t)
    for o, x0, y0, s_, v, ph in piedras:
        base = .04 + s_ * .6
        z = base if t < LANZA else base + v * .5 * (1 - math.exp(-(t - LANZA) * .7)) + .04 * S(t * 1.2 + ph)
        o.location = (x0, y0, z); o.rotation_euler = (t * v * .4 * (t > LANZA), ph, t * .3 * (t > LANZA))
    t_imp = LANZA + 1.35
    for o, x0, y0, r, v in burbujas:
        e = t - t_imp - v * .2
        o.location = (x0 + .05 * S(e * 2 + r * 30), y0, .02 + e * .32 * v) if e > 0 else (0, 0, -5)
    camara(t, lx, lz)
    k = tiembla(t)
    if k:
        cam.location += Vector((k * S(t * 61), k * S(t * 53 + 1), k * S(t * 47 + 2)))
        cam.rotation_euler.rotate(Euler((k * S(t * 31), 0, k * .5 * S(t * 37)), "XYZ"))
    # la luz de las lámparas parpadea antes del fallo
    fl = 1.0
    if 11.4 < t < 12.8 and int(t * 24) % 3 == 0: fl = .35
    for i, L in enumerate(lamparas):
        g = fl * (.85 + .15 * S(t * 9 + i))
        L.active_material.diffuse_color = (1.0 * g, .88 * g, .6 * g, 1)

if __name__ == "__main__":
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else sys.argv[1]
    args = sys.argv[sys.argv.index("--") + 2:] if "--" in sys.argv else sys.argv[2:]
    f0, f1 = (int(args[0]), int(args[1])) if len(args) >= 2 else (0, int(FIN * FPS))
    os.makedirs(out, exist_ok=True)
    for f in range(f0, f1):
        frame(f)
        sc.render.filepath = os.path.join(out, f"{f:05d}.png")
        bpy.ops.render.render(write_still=True)
