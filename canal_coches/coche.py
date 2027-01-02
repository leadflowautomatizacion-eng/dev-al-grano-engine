"""El coche entero y su conductor, por código: carrocería de turismo con pintura de barniz, lunas, ruedas, faros,
interior (asientos, volante, salpicadero, palanca), una persona sentada conduciendo y la calle con semáforo.
`revelar`: la carrocería pasa de pintura a rayos X para ver la mecánica colocada en su sitio (truco de los buenos
vídeos de mecánica). Todo en coordenadas reales: el coche mira a +X, suelo en z = 0."""
import math

import bpy
import numpy as np

from mecanica import (_principled, _rgb, acero_pulido, caja, cilindro, convertidor_par, goma, luz_color,
                      paquete_embragues, planetario, rueda)

L, ANCHO = 4.55, 1.80


# ───────────────────────── materiales que se vuelven rayos X ─────────────────────────
REVELAR = []                                  # nodos «valor» de todos los materiales revelables: 0 = normal, 1 = rayos X


def _revelable(nombre, color, metal=0.0, rug=.4, barniz=0.0, transmision=0.0, xcolor="#7fd3ff", xop=.10):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*_rgb(color), 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rug
    for k, v in (("Coat Weight", barniz), ("Transmission Weight", transmision)):
        if k in b.inputs:
            b.inputs[k].default_value = v
    out = nt.nodes["Material Output"]
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*_rgb(xcolor), 1)
    em.inputs["Strength"].default_value = 1.4
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = .3
    ra = nt.nodes.new("ShaderNodeMapRange")
    ra.inputs["To Min"].default_value, ra.inputs["To Max"].default_value = xop * .2, xop * 3.5
    nt.links.new(lw.outputs["Facing"], ra.inputs["Value"])
    fx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(ra.outputs["Result"], fx.inputs["Fac"])
    nt.links.new(tr.outputs[0], fx.inputs[1])
    nt.links.new(em.outputs[0], fx.inputs[2])
    val = nt.nodes.new("ShaderNodeValue")
    val.outputs[0].default_value = 0.0
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(val.outputs[0], mx.inputs["Fac"])
    nt.links.new(b.outputs[0], mx.inputs[1])
    nt.links.new(fx.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    REVELAR.append(val)
    return m


def revelar(f0, f1, hasta=1.0):
    """de pintura a rayos X entre los fotogramas f0 y f1 (y se queda así)"""
    for v in REVELAR:
        s = v.outputs[0]
        s.default_value = 0.0
        s.keyframe_insert("default_value", frame=f0)
        s.default_value = hasta
        s.keyframe_insert("default_value", frame=f1)


# ───────────────────────── carrocería ─────────────────────────
def _perfil(x):
    """alturas del turismo en la estación x (de -L/2 detrás a +L/2 delante): (z_bajo, z_cintura, z_techo, medio_ancho, cabina)"""
    u = x / (L / 2)
    zb = .30 + .06 * max(0, abs(u) - .8) / .2
    if x > 1.15:                                       # capó que baja hacia el morro
        k = (x - 1.15) / (L / 2 - 1.15)
        zc = .98 - .24 * k ** 1.8
    elif x < -1.45:                                    # maletero y culo
        k = (-1.45 - x) / (L / 2 - 1.45)
        zc = 1.02 - .22 * k ** 2
    else:
        zc = .98 + .04 * (-x + 1.15) / 2.6
    if -1.45 <= x <= 1.15:                             # cabina: parabrisas, techo, luneta
        if x > .25:
            zt = zc + (1.44 - zc) * ((1.15 - x) / .9) ** .8
        elif x < -.75:
            zt = zc + (1.42 - zc) * ((x + 1.45) / .7) ** .7
        else:
            zt = 1.44 - .02 * (x + .25) ** 2
        cab = True
    else:
        zt, cab = zc + .015, False
    w = ANCHO / 2 * (1 - .16 * (max(0, abs(u) - .78) / .22) ** 2)
    return zb, zc, zt, w, cab


def carroceria(color="#b3121d", nombre="coche"):
    """turismo de 5 plazas. Devuelve dict con raiz y los pivotes de las ruedas"""
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    pint = _revelable("pintura_coche", color, metal=.55, rug=.28, barniz=1.0)
    luna = _revelable("luna_coche", "#6f8088", rug=.06, transmision=1.0, xop=.05)
    negro = _revelable("plastico_coche", "#15171a", rug=.55)
    xs = np.linspace(-L / 2, L / 2, 46)
    anillo = 14                                          # puntos por media sección
    verts, caras, mats = [], [], []
    for x in xs:
        zb, zc, zt, w, cab = _perfil(x)
        wt = w * (.74 if cab else .97)
        semi = [(0, zb - .02), (w * .82, zb), (w * .98, zb + .08), (w, zb + .22), (w, (zb + zc) / 2), (w * .995, zc - .08),
                (w * .975, zc), (w * .93, zc + .02)]
        for k in range(1, 5):                           # lateral de la cabina con caída hacia dentro
            t = k / 5
            semi.append((w * .93 + (wt - w * .93) * t, zc + .02 + (zt - zc - .02) * t))
        semi.append((wt * .6, zt + .005))
        semi.append((0, zt + .01))
        lado = [(-y, z) for y, z in reversed(semi[1:-1])]
        sec = semi[:-1] + [(0, zt + .01)] + lado
        sec = semi + lado
        for y, z in sec:
            verts.append((x, y, z))
    n = len(sec)
    vid = lambda i, j: i * n + j % n
    for i in range(len(xs) - 1):
        _, _, _, _, cab = _perfil((xs[i] + xs[i + 1]) / 2)
        xm = (xs[i] + xs[i + 1]) / 2
        pilar = any(abs(xm - p) < .07 for p in (-.75 - .0, -.28)) or xm > 1.05 or xm < -1.38
        for j in range(n):
            caras.append((vid(i, j), vid(i + 1, j), vid(i + 1, j + 1), vid(i, j + 1)))
            jj = j if j < len(semi) else n - 1 - j
            es_luna = cab and (8 <= jj <= 11) and not pilar
            es_luna = es_luna or (cab and jj >= 12 and (.35 < xm < 1.1 or -1.38 < xm < -.85))   # parabrisas y luneta
            mats.append(1 if es_luna else 0)
    for i, sgn in ((0, -1), (len(xs) - 1, 1)):            # tapas
        caras.append(tuple(vid(i, j) for j in (range(n) if sgn > 0 else reversed(range(n)))))
        mats.append(0)
    me = bpy.data.meshes.new(nombre + "_malla")
    me.from_pydata(verts, [], caras)
    me.materials.append(pint)
    me.materials.append(luna)
    for p, mi in zip(me.polygons, mats):
        p.material_index = mi
        p.use_smooth = True
    me.validate()
    o = bpy.data.objects.new(nombre + "_carroceria", me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = raiz
    sub = o.modifiers.new("suave", "SUBSURF")
    sub.levels = sub.render_levels = 2
    # pasos de rueda: se recortan con cilindros
    ruedas = {}
    for k, (xr, yr) in enumerate(((1.38, 1), (1.38, -1), (-1.32, 1), (-1.32, -1))):
        bpy.ops.mesh.primitive_cylinder_add(radius=.40, depth=.5, vertices=48, location=(xr, yr * .9, .33), rotation=(math.pi / 2, 0, 0))
        cor = bpy.context.object
        cor.display_type = "WIRE"
        cor.hide_render = True
        bo = o.modifiers.new(f"paso{k}", "BOOLEAN")
        bo.object, bo.solver = cor, "EXACT"
        cor.parent = raiz
        piv = bpy.data.objects.new(f"{nombre}_rueda{k}", None)
        bpy.context.scene.collection.objects.link(piv)
        piv.parent = raiz
        piv.location = (xr, yr * .78, .33)
        r = rueda(r=.33, ancho=.22, radios=5, nombre=f"{nombre}_r{k}")
        r["raiz"].parent = piv
        ruedas[k] = piv
    # faros, pilotos, parrilla, retrovisores, manillas
    for s in (-1, 1):
        caja(L / 2 - .2, s * .58 - .16, .64, L / 2 - .1, s * .58 + .16, .71, luz_color("#f4f8ff", 3), "faro").parent = raiz
        caja(-L / 2 + .02, s * .6 - .2, .80, -L / 2 + .1, s * .6 + .2, .88, luz_color("#ff1a1a", 4), "piloto").parent = raiz
        caja(.9, s * .94 - .05 * s, 1.0, 1.05, s * .94 + .1 * s, 1.1, negro, "retrovisor").parent = raiz
    caja(L / 2 - .06, -.42, .42, L / 2 + .005, .42, .6, negro, "parrilla").parent = raiz
    caja(-L / 2 + .0, -.8, .33, -L / 2 + .12, .8, .45, negro, "paragolpes_tras").parent = raiz
    return dict(raiz=raiz, ruedas=ruedas, carroceria=o)


def interior(raiz):
    """asientos, volante, salpicadero y la palanca en el túnel: lo que se ve por la ventanilla y en rayos X"""
    tela = _principled("tapiceria", "#2a2d33", 0, .85)
    salp = _principled("salpicadero", "#1d1f23", 0, .6)
    for y in (.38, -.38):
        caja(-.35, y - .25, .42, .25, y + .25, .55, tela, "banqueta").parent = raiz
        r = caja(-.42, y - .25, .5, -.3, y + .25, 1.15, tela, "respaldo")
        r.rotation_euler.y = math.radians(-12)
        r.parent = raiz
        caja(-.44, y - .12, 1.12, -.36, y + .12, 1.28, tela, "reposacabezas").parent = raiz
    caja(-1.2, -.7, .42, -.75, .7, .55, tela, "banqueta_tras").parent = raiz
    caja(.75, -.82, .62, 1.12, .82, .95, salp, "salpicadero").parent = raiz
    bpy.ops.mesh.primitive_torus_add(major_radius=.18, minor_radius=.018, location=(.55, .38, .92), rotation=(0, math.radians(65), 0))
    v = bpy.context.object
    v.data.materials.append(salp)
    v.parent = raiz
    caja(.0, -.09, .42, .75, .09, .62, salp, "tunel").parent = raiz
    cilindro(.32, 0, .72, .012, .16, acero_pulido()).parent = raiz
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.04, location=(.32, 0, .81))
    p = bpy.context.object
    p.data.materials.append(_principled("pomo_cuero", "#5b3a26", 0, .5))
    p.parent = raiz
    return dict(volante=v, pomo=p)


# ───────────────────────── la persona ─────────────────────────
def persona(raiz, x=-.05, y=.38, piel="#c99a78", camiseta="#2f5d8a", pantalon="#2b2f3a", pelo="#2a1d15"):
    """conductor sentado: brazo izquierdo al volante, mano derecha en la palanca. Figura sencilla y limpia,
    de estilo ilustración 3D (no intenta ser una persona real)."""
    mp, mc, mpa, mpe = (_principled("piel", piel, 0, .55), _principled("camiseta", camiseta, 0, .8),
                        _principled("pantalon", pantalon, 0, .85), _principled("pelo", pelo, 0, .7))
    partes = {}

    def bola(nom, pos, esc, m):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=pos, segments=32, ring_count=16)
        o = bpy.context.object
        o.scale = esc
        o.data.materials.append(m)
        bpy.ops.object.shade_smooth()
        o.parent = raiz
        partes[nom] = o
        return o

    def miembro(nom, a, b, r, m):
        a, b = np.array(a, float), np.array(b, float)
        d = b - a
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=float(np.linalg.norm(d)), vertices=20, location=tuple((a + b) / 2))
        o = bpy.context.object
        from mathutils import Vector
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = Vector(tuple(d)).to_track_quat("Z", "Y")
        o.data.materials.append(m)
        bpy.ops.object.shade_smooth()
        o.parent = raiz
        for p in (a, b):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=tuple(p), segments=16, ring_count=8)
            e = bpy.context.object
            e.data.materials.append(m)
            bpy.ops.object.shade_smooth()
            e.parent = raiz
        partes[nom] = o
        return o

    cad = (x - .02, y, .62)
    hom = (x - .12, y, 1.02)
    bola("torso", (x - .1, y, .86), (.13, .19, .26), mc)
    bola("cadera", cad, (.14, .18, .1), mpa)
    bola("cabeza", (x - .08, y, 1.23), (.095, .085, .115), mp)
    bola("pelo", (x - .1, y, 1.27), (.1, .09, .09), mpe)
    miembro("cuello", (x - .1, y, 1.08), (x - .09, y, 1.14), .04, mp)
    for s in (1, -1):                                   # piernas hacia los pedales
        yy = y + s * .1
        miembro(f"muslo{s}", (x + .0, yy, .6), (x + .42, yy, .62), .065, mpa)
        miembro(f"espinilla{s}", (x + .42, yy, .62), (x + .62, yy, .28), .05, mpa)
        bola(f"zapato{s}", (x + .68, yy, .25), (.1, .045, .04), _principled("zapato", "#151515", 0, .6))
    hi, hd = (x - .12, y + .19, 1.0), (x - .12, y - .19, 1.0)
    miembro("brazo_i", hi, (x + .12, y + .22, .82), .045, mc)          # izquierdo al volante
    miembro("antebrazo_i", (x + .12, y + .22, .82), (.5, y + .14, .98), .038, mp)
    bola("mano_i", (.52, y + .13, .99), (.045, .03, .05), mp)
    miembro("brazo_d", hd, (x + .1, y - .24, .78), .045, mc)           # derecho a la palanca
    miembro("antebrazo_d", (x + .1, y - .24, .78), (.3, .03, .82), .038, mp)
    bola("mano_d", (.32, .01, .83), (.05, .04, .035), mp)
    return partes


# ───────────────────────── la caja de cambios dentro del coche ─────────────────────────
def mecanica_dentro(raiz, x=1.05, z=.45, escala=1.25, y=0.0, mundo=False, giro=0.0):
    """convertidor + paquete de embragues + planetario, en el sitio de la caja (eje a lo largo de X).
    mundo=True: x, y, z son del mundo y `giro` (grados) dice hacia dónde mira el morro."""
    caj = bpy.data.objects.new("caja_dentro", None)
    bpy.context.scene.collection.objects.link(caj)
    if mundo:
        caj.location = (x, y, z)
        caj.rotation_euler = (0, math.pi / 2, 0)
        caj.rotation_euler.z = math.radians(giro)
        caj.rotation_mode = "ZYX"
    else:
        caj.parent = raiz
        caj.location = (x, y, z)
        caj.rotation_euler = (0, math.pi / 2, 0)
    caj.scale = (escala,) * 3
    conv = convertidor_par(r=.15, prof=.11, alabes=24, cortar=False, particulas=0)
    conv["raiz"].parent = caj
    conv["raiz"].location = (0, 0, .05)
    emb = paquete_embragues(n=4, z=-.12)
    emb["raiz"].parent = caj
    pl = planetario(zs=24, zp=18, n=3, modulo=.003, z=-.3)
    pl["raiz"].parent = caj
    return dict(raiz=caj, conv=conv, emb=emb, pl=pl)


# ───────────────────────── la calle ─────────────────────────
def semaforo(x, y, color="rojo"):
    poste = _principled("poste_semaforo", "#2b2f33", .6, .4)
    cilindro(x, y, 1.6, .06, 3.2, poste).name = "poste"
    caja(x - .16, y - .14, 2.7, x + .16, y + .14, 3.55, _principled("caja_semaforo", "#1a1c1e", 0, .5), "caja_semaforo")
    for k, (c, on) in enumerate((("#ff2a1a", color == "rojo"), ("#ffb000", color == "ambar"), ("#20e060", color == "verde"))):
        m = luz_color(c, 9) if on else _principled(f"apagado{k}", "#222222", 0, .3)
        for dx in (-.17, .17):                                  # se ve desde los dos lados
            cilindro(x + dx, y, 3.4 - k * .27, .09, .02, m, eje="X")
        if on:
            l = bpy.data.objects.new("luz_semaforo", bpy.data.lights.new("luz_semaforo", "POINT"))
            l.data.energy, l.data.color, l.data.shadow_soft_size = 60, _rgb(c), .1
            l.location = (x - .4, y, 3.4 - k * .27)
            bpy.context.scene.collection.objects.link(l)


# ───────────────────────── coche real (modelo libre) ─────────────────────────
CARCONCEPT = "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/CarConcept/glTF-Binary/CarConcept.glb"
CREDITO = "Car Concept, Khronos Group (CC BY 4.0)"
OCULTAR = ("InteriorSteeringEmblem", "License Plate")          # logotipos del modelo original: fuera


def _envolver_revelable(m, xcolor="#7fd3ff", xop=.10):
    """mete un material ya hecho (del glTF) en el mismo paso pintura → rayos X que usa `revelar`"""
    if not m or not m.use_nodes or m.get("_revelable"):
        return
    nt = m.node_tree
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) or \
        next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if not out or not out.inputs["Surface"].links:
        return
    src = out.inputs["Surface"].links[0].from_socket
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*_rgb(xcolor), 1)
    em.inputs["Strength"].default_value = 1.4
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = .3
    ra = nt.nodes.new("ShaderNodeMapRange")
    ra.inputs["To Min"].default_value, ra.inputs["To Max"].default_value = xop * .2, xop * 3.5
    nt.links.new(lw.outputs["Facing"], ra.inputs["Value"])
    fx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(ra.outputs["Result"], fx.inputs["Fac"])
    nt.links.new(tr.outputs[0], fx.inputs[1])
    nt.links.new(em.outputs[0], fx.inputs[2])
    val = nt.nodes.new("ShaderNodeValue")
    val.outputs[0].default_value = 0.0
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(val.outputs[0], mx.inputs["Fac"])
    nt.links.new(src, mx.inputs[1])
    nt.links.new(fx.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    m["_revelable"] = 1
    REVELAR.append(val)


def coche_real(pos=(0, 0, 0), giro=0.0, nombre="coche"):
    """Turismo realista (modelo glTF libre, se descarga una vez a la caché de recursos). Mira a +X con giro 0.
    Devuelve dict(raiz, volante=(x,y,z) mundo) o None sin red (entonces usa carroceria())."""
    import recursos
    from mathutils import Vector
    dst = recursos.CACHE / "khronos" / "CarConcept.glb"
    if not (dst.exists() and dst.stat().st_size):
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            with recursos._abrir(CARCONCEPT, 180) as r:
                dst.with_suffix(".part").write_bytes(r.read())
            dst.with_suffix(".part").rename(dst)
        except Exception as e:  # noqa: BLE001
            print("[coche] sin modelo:", e)
            return None
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(dst))
    nuevos = [o for o in bpy.data.objects if o not in antes]
    recursos.USADOS[CREDITO] = "modelo"
    raiz = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(raiz)
    for o in nuevos:
        if o.name.startswith(OCULTAR):
            o.hide_render = o.hide_viewport = True
        if o.parent is None:
            o.parent = raiz
    goma_lisa = goma()
    for o in nuevos:                                       # flanco del neumático sin rotulación
        if o.type == "MESH":
            for i, sl in enumerate(o.material_slots):
                if sl.material and sl.material.name.startswith("Tireside"):
                    o.material_slots[i].material = goma_lisa
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in nuevos if o.type == "MESH" and not o.hide_render for c in o.bound_box]
    cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2
    cy = (min(p.y for p in pts) + max(p.y for p in pts)) / 2
    zmin = min(p.z for p in pts)
    for o in nuevos:
        if o.parent is raiz:
            o.location -= Vector((cx, cy, zmin))
    raiz.rotation_euler.z = math.pi / 2 + math.radians(giro)      # el morro del modelo mira a -Y → +X
    raiz.location = pos
    vistos = set()
    for o in nuevos:
        if o.type == "MESH":
            for sl in o.material_slots:
                if sl.material and sl.material.name not in vistos:
                    vistos.add(sl.material.name)
                    _envolver_revelable(sl.material, xop=.035)
    bpy.context.view_layer.update()
    vol = next((o for o in nuevos if o.name.startswith("InteriorSteeringWheel01")), None)
    if vol:                                                  # centro del aro del volante (asiento central)
        P = [vol.matrix_world @ Vector(c) for c in vol.bound_box]
        v = tuple(sum(p[i] for p in P) / 8 for i in range(3))
    else:
        v = (pos[0] + .4, pos[1], .8)
    return dict(raiz=raiz, volante=v, giro=giro)


def conductor_en(coche, volante, escala=.85):
    """sienta a la persona con las manos en el volante y la derecha en la palanca (a su derecha)"""
    from mathutils import Matrix, Vector
    g = math.radians(coche.get("giro", 0))
    e = bpy.data.objects.new("conductor", None)
    bpy.context.scene.collection.objects.link(e)
    e.rotation_euler.z = g
    e.scale = (escala,) * 3
    mano = Vector((.52, .38, .99))                           # centro de las manos en las coordenadas de persona()
    e.location = Vector(volante) - Matrix.Rotation(g, 3, "Z") @ (mano * escala)
    persona(e)
    cilindro(.32, 0, .55, .014, .5, acero_pulido()).parent = e
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.04, location=(.32, 0, .81))
    p = bpy.context.object
    p.data.materials.append(_principled("pomo_cuero", "#5b3a26", 0, .5))
    p.parent = e
    return e
