"""Coche eléctrico por dentro: batería en el suelo → inversor → motor eléctrico en el eje. Bucle exacto de 60 fotogramas.
Planos: ev_general (todo el tren motriz con la energía circulando), ev_motor (el motor de cerca, rotor girando),
ev_frenada (frenada regenerativa: la energía vuelve del motor a la batería)."""
import math
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from mecanica import *
import mecanica as M
P = plano("ev_general"); B = 60
S = escena_base(B, muestras=28)
estudio(fondo="#070a10", hdri="estudio", fuerza=.75, recorte="#5fd1ff")
bat = bateria_pack(filas=4, columnas=6, x0=-.35, y0=0, z=.04, carga=.8)
inv = inversor(.85, 0, .02)
mot = motor_electrico(r=.11, largo=.16, z=.2)
mot["raiz"].location = (1.22, 0, .14)
cable_alta((.45, .12, .1), (.75, .06, .08))
cable_alta((.97, .02, .08), (1.1, .0, .14))
# el rotor: 8 polos → girar 2π/4 por bucle cierra exacto (el dibujo se repite cada 2 polos)
M._lineal(mot["rotor"], "rotation_euler", 2, 0, (-1 if P == "ev_frenada" else 1) * 2 * math.pi / 4 * 3, 1, B + 1)
ruta = [(-.6, .0, .15), (.45, .12, .13), (.75, .06, .12), (.85, 0, .14), (1.1, 0, .16), (1.22, 0, .14)]
if P == "ev_frenada":
    ruta = ruta[::-1]
flujo(ruta, n=26, color="#4cd07d" if P == "ev_frenada" else "#5fd1ff", f0=1, f1=B + 1)
c = camara(46 if P != "ev_motor" else 55)
if P == "ev_motor":
    mirar(c, (1.62, -.3, .34), (1.22, 0, .14)); dof(c, (1.3, -.02, .14), 3.2)
else:
    mirar(c, (.6, -2.6, 1.6), (.32, 0, .06)); dof(c, (.32, 0, .1), 8.0)
guardar_anclas({"bateria": (-.6, -.2, .14), "inversor": (.85, -.09, .1), "motor": (1.22, -.12, .22), "imanes": (1.3, -.03, .17)}, 1, B, prefijo=P + ":")
creditos()
