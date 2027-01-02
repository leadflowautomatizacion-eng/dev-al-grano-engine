"""Plano de calle al atardecer: bloque de ladrillo de los 70 y vuelo hasta una ventana del tercero."""
import runpy, sys
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from piezas import *
T = tiempos(); N = T["fachada"]
escena_base(N, muestras=20)
atardecer(elev=11, azim=-30)
calle()
b = bloque_70(0, 0, plantas=7, semilla=3)
bloque_70(-17, 0, plantas=6, semilla=8, ancho=16.5)
bloque_70(16.5, 0, plantas=8, semilla=5, ancho=15)
bloque_70(-10, -58, plantas=7, semilla=9, ancho=40)         # la acera de enfrente (queda detrás de la cámara)
for i, x in enumerate((-12, -3, 6, 15, 24)):
    arbol(x, -2.6, semilla=i)
for i, (x, col) in enumerate(((-8, "#9b2d2a"), (-2.5, "#d8d8d2"), (10, "#2f4f7a"), (19, "#5a5a5a"))):
    coche(x, -5.2, col, i)
c = camara(30)
vuelo(c, [(1, (-7, -27, 1.6), (8, 0, 9)), (N, (6, -6.2, 13.1), (6, 0, 13.7))])
