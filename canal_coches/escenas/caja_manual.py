"""Caja manual: dos ejes con pares de engranajes de evolvente que engranan, y el embrague. Bucle de 60 fotogramas.
Planos: manual_engranajes, manual_embrague."""
import math
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from mecanica import *
import mecanica as M
P = plano("manual_engranajes"); B = 60
S = escena_base(B, muestras=28)
estudio(fondo="#080b11", hdri="estudio", fuerza=.8)
mod = .005
pares = [(14, 34), (20, 28), (24, 24), (28, 20)]          # 1.ª a 4.ª: misma distancia entre ejes (z1 + z2 = 48)
dist = mod * 48 / 2
raiz = bpy.data.objects.new("caja", None); bpy.context.scene.collection.objects.link(raiz)
raiz.rotation_euler = (0, math.pi / 2, 0); raiz.location = (0, 0, .25)
prim = bpy.data.objects.new("primario", None); bpy.context.scene.collection.objects.link(prim); prim.parent = raiz
sec = bpy.data.objects.new("secundario", None); bpy.context.scene.collection.objects.link(sec); sec.parent = raiz
sec.location = (dist, 0, 0)
for i, (a, b) in enumerate(pares):
    z = -.09 + i * .06
    g1 = engranaje(a, mod, .022, m=acero_pulido(), nombre=f"prim{i}", padre=prim); g1.location.z = z
    g2 = engranaje(b, mod, .022, m=acero(), nombre=f"sec{i}", padre=sec); g2.location.z = z
    g2.rotation_euler.z = math.pi + (math.pi / b if (a + b) % 2 == 0 else 0)    # enfrentar diente con hueco
cilindro(0, 0, 0, .012, .34, acero_pulido()).parent = prim
cilindro(0, 0, 0, .012, .34, acero_pulido()).parent = sec
# giro: el primario da 1 vuelta de 2π·k/mcm para que todos cierren. Con 60 fotogramas: el primario gira 2π·(1/2)
w1 = 2 * math.pi * .5
for i, (a, b) in enumerate(pares):
    g1 = bpy.data.objects[f"prim{i}"]; g2 = bpy.data.objects[f"sec{i}"]
    M._lineal(g1, "rotation_euler", 2, 0, w1, 1, B + 1)
    M._lineal(g2, "rotation_euler", 2, g2.rotation_euler.z, g2.rotation_euler.z - w1 * a / b, 1, B + 1)
# embrague delante del primario: volante, disco y maza
emb = bpy.data.objects.new("embrague", None); bpy.context.scene.collection.objects.link(emb); emb.parent = raiz
emb.location = (0, 0, -.2)
M._anillo_extruido("volante", M._circulo(.02, 96), M._circulo(.15, 96), -.03, -.012, hierro_fundido(), emb)
M._anillo_extruido("disco_emb", M._circulo(.03, 96), M._circulo(.12, 96), -.008, .0, friccion(), emb)
M._anillo_extruido("maza", M._circulo(.05, 96), M._circulo(.13, 96), .004, .022, pintura("#2f5fb0", "maza"), emb)
M._lineal(emb, "rotation_euler", 2, 0, w1, 1, B + 1)
c = camara(48 if P == "manual_engranajes" else 42)
if P == "manual_engranajes":
    mirar(c, (.35, -.55, .55), (.0, dist / 2 * 0, .25)); dof(c, (0, 0, .25), 4.5)
else:
    mirar(c, (-.42, -.5, .5), (-.14, 0, .25)); dof(c, (-.2, -.05, .25), 4.0)
guardar_anclas({"primario": (-.09, -.03, .25), "secundario": (.0, -.03, .25 - dist), "embrague": (-.2, -.12, .3)}, 1, B, prefijo=P + ":")
creditos()
