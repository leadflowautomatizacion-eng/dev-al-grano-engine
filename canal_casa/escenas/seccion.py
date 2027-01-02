"""El mismo tipo de bloque, cortado: dos salones vecinos y el tabique que comparten."""
import sys
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from piezas import *
T = tiempos(); N = T["seccion"]
escena_base(N, muestras=20)
atardecer(elev=11, azim=-30, fuerza_sol=2.6)
calle()
b = bloque_70(0, 0, plantas=7, semilla=3, cortar=(2, 3, 3.5, 12.5))
bloque_70(-17, 0, plantas=6, semilla=8, ancho=16.5)
bloque_70(16.5, 0, plantas=8, semilla=5, ancho=15)
for p in (2, 3):
    z = 3.6 + p * b["alto"]
    d = salones(8, .3, 6.5, z, b["alto"] - .25, ancho=4.4)
    for lado in (-1, 1):
        enchufe(8, d["enchufe_y"], d["enchufe_z"], lado)
arbol(-3, -2.6, semilla=1); arbol(15, -2.6, semilla=3)
z3 = 3.6 + 3 * b["alto"]
c = camara(30)
vuelo(c, [(1, (8, -24, 8.5), (8, 3, 12.5)), (int(N * .55), (8, -7, 12.6), (8, 3, z3 + .9)), (int(N * .85), (6.4, d["enchufe_y"] - .6, d["enchufe_z"] + .9), (8, d["enchufe_y"], d["enchufe_z"])),   # rodea el mueble de la tele
       (N, (7.25, d["enchufe_y"] - .75, d["enchufe_z"] + .22), (8, d["enchufe_y"], d["enchufe_z"]))])   # termina en el enchufe del tabique
