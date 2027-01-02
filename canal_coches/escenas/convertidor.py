"""Convertidor de par en D con el freno pisado: la bomba gira con el motor, la turbina está quieta, el aceite circula.
Planos (bucle de 60 fotogramas que cierra exacto): conv_general (3/4 de lado) y conv_aceite (de cerca)."""
import math
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from mecanica import *
P = plano("conv_general"); B = 60
S = escena_base(B, muestras=28)
estudio(fondo="#080b11", hdri="estudio", fuerza=.8)
cv = convertidor_par(.16, z=0)
cv["raiz"].rotation_euler = (0, math.pi / 2, 0)
cv["raiz"].location = (0, 0, .24)
animar_convertidor(cv, w_bomba=2 * math.pi * 28 / 28 * 1.0 / 2, w_turbina=0, caudal=1, f0=1, f1=B + 1)
motor = cilindro(-.32, 0, .24, .05, .25, acero_pulido(), eje="X")      # eje que viene del motor
c = camara(50 if P == "conv_general" else 55)
if P == "conv_general":
    mirar(c, (.46, -.62, .5), (0, 0, .22))
    dof(c, (0, 0, .24), 4.0)
else:
    mirar(c, (.27, -.44, .42), (.02, -.05, .25))
    dof(c, (.02, -.08, .26), 6.0)
bomba = cv["bomba"].children[0]; turb = cv["turbina"].children[0]
guardar_anclas({"bomba": (-.05, -.12, .3), "turbina": (.06, -.12, .3), "aceite": cv["aceite"][3], "estator": (0, -.05, .24)}, 1, B, prefijo=P + ":")
creditos()
