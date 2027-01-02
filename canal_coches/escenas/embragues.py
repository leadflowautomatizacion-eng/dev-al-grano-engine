"""Paquete de embragues de la caja: se sueltan (N) y se aprietan (D). Bucle de 60 fotogramas."""
import math
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from mecanica import *
B = 60
S = escena_base(B, muestras=28)
estudio(fondo="#080b11", hdri="estudio", fuerza=.8, recorte="#ffb347")
e = paquete_embragues(n=5, r_in=.06, r_out=.11, z=0)
e["raiz"].rotation_euler = (0, math.pi / 2, 0)
e["raiz"].location = (0, 0, .2)
animar_embragues(e, [(1, 1), (12, 1), (26, 0), (40, 0), (54, 1), (61, 1)])
cilindro(0, 0, .2, .022, .5, acero_pulido(), eje="X")
c = camara(60)
mirar(c, (.3, -.36, .34), (.01, 0, .2))
dof(c, (.01, -.05, .2), 3.2)
guardar_anclas({"discos": (.013, -.09, .2), "piston": (-.02, -.1, .2)}, 1, B, prefijo="embragues:")
creditos()
