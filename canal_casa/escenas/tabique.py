"""El tabique por dentro: ladrillo hueco y dos cajas de enchufe espalda con espalda (escala real).
Plano «enchufe»: acercamiento. Plano «ondas»: cámara fija de lado (las ondas se dibujan en el montaje)."""
import math
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from piezas import *
T = tiempos(); N1, N2 = T["enchufe"], T["ondas"]
S = escena_base(N1 + N2, muestras=28)
tabique_corte(0, 0, 1.0, largo=1.2, alto=.8)
caja(-3, -3, .0, 3, 3, .6 - .001, mat("suelo_t", "#2a2420", ruido=.2))
w = bpy.data.worlds.new("fondo"); S.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.03, .028, .032, 1)
for pos, e, col in (((-1.2, -1.0, 1.9), 260, (1, .82, .62)), ((1.2, -1.1, 1.6), 170, (.7, .82, 1)), ((0, -1.6, .9), 60, (1, 1, 1))):
    l = bpy.data.objects.new("luz", bpy.data.lights.new("luz", "AREA"))
    l.data.energy, l.data.size, l.data.color = e, 1.2, col
    l.location = pos; S.collection.objects.link(l)
    from mathutils import Vector
    l.rotation_euler = (Vector((0, 0, 1.0)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
c = camara(40)
vuelo(c, [(1, (.75, -.62, 1.3), (0, .12, 1.0)), (N1, (.2, -.3, 1.06), (0, .04, 1.0))])
# corte: de N1+1 en adelante, cámara fija de lado mirando el corte del tabique
mirar(c, (0, -.36, 1.01), (0, .03, 1.0))
for f in (N1 + 1, N1 + N2):
    c.keyframe_insert("location", frame=f); c.keyframe_insert("rotation_euler", frame=f)
ad = c.animation_data.action
try:
    curvas = ad.fcurves
except AttributeError:
    curvas = [fc for ly in ad.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]
for fc in curvas:
    for k in fc.keyframe_points:
        if k.co[0] >= N1:
            k.interpolation = "CONSTANT"
