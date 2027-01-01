"""Ciudad de prueba: 400 casas con tejado, una torre y un río. Cámara en vuelo de 8 s."""
import math
import random

import bpy

random.seed(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = "CYCLES"
s.cycles.samples, s.cycles.use_denoising = 6, True
s.frame_start, s.frame_end, s.render.fps = 1, 240, 30


def mat(n, c, r=.8):
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*c, 1), r
    t = m.node_tree.nodes.new("ShaderNodeTexNoise")
    t.inputs["Scale"].default_value = 9
    mx = m.node_tree.nodes.new("ShaderNodeMixRGB")
    mx.blend_type, mx.inputs[0].default_value, mx.inputs[1].default_value = "MULTIPLY", .6, (*c, 1)
    co = m.node_tree.nodes.new("ShaderNodeTexCoord")
    m.node_tree.links.new(co.outputs["Object"], t.inputs["Vector"])
    m.node_tree.links.new(t.outputs["Color"], mx.inputs[2])
    m.node_tree.links.new(mx.outputs[0], b.inputs["Base Color"])
    return m


def malla(n, v, c, m):
    me = bpy.data.meshes.new(n)
    me.from_pydata(v, [], c)
    me.materials.append(m)
    o = bpy.data.objects.new(n, me)
    s.collection.objects.link(o)


muros = [mat(f"muro{i}", c) for i, c in enumerate([(.7, .58, .42), (.62, .5, .38), (.8, .7, .55)])]
teja, tierra, agua = mat("teja", (.5, .17, .08)), mat("tierra", (.3, .26, .15)), mat("agua", (.05, .16, .2), .15)
malla("suelo", [(-200, -200, 0), (200, -200, 0), (200, 200, 0), (-200, 200, 0)], [(0, 1, 2, 3)], tierra)
malla("rio", [(-200, -8, .05), (200, -8, .05), (200, 6, .05), (-200, 6, .05)], [(0, 1, 2, 3)], agua)
for i in range(20):
    for j in range(20):
        x, y = (i - 10) * 7 + random.uniform(-1, 1), (j - 10) * 7 + random.uniform(-1, 1)
        if -12 < y < 10:
            continue
        a, b, h = random.uniform(2, 2.9), random.uniform(1.8, 2.6), random.uniform(3, 7)
        v = [(x - a, y - b, 0), (x + a, y - b, 0), (x + a, y + b, 0), (x - a, y + b, 0), (x - a, y - b, h), (x + a, y - b, h), (x + a, y + b, h), (x - a, y + b, h)]
        malla("casa", v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], random.choice(muros))
        t = [(x - a - .2, y - b - .2, h), (x + a + .2, y - b - .2, h), (x + a + .2, y + b + .2, h), (x - a - .2, y + b + .2, h), (x - a, y, h + 1.6), (x + a, y, h + 1.6)]
        malla("tejado", t, [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)], teja)
bpy.ops.mesh.primitive_cylinder_add(radius=3, depth=26, location=(5, 24, 13))
bpy.context.object.data.materials.append(muros[2])
sol = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
sol.data.energy, sol.data.angle, sol.rotation_euler = 4, .02, (math.radians(52), 0, math.radians(35))
s.collection.objects.link(sol)
w = s.world or bpy.data.worlds.new("cielo")
s.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.45, .62, .85, 1)
c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
c.data.lens, c.data.clip_end = 30, 2000
s.collection.objects.link(c)
s.camera = c
for f, p, r in ((1, (-38, -62, 26), (68, 0, -25)), (240, (-8, -40, 17), (72, 0, -5))):
    c.location, c.rotation_euler = p, [math.radians(x) for x in r]
    c.keyframe_insert("location", frame=f)
    c.keyframe_insert("rotation_euler", frame=f)
