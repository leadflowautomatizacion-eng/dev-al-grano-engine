"""Vivienda de obra nueva: bloque actual con terrazas de cristal, placas solares, aire acondicionado, cerramiento de
terraza que se abre, piscina, jardín y riego automático. Bucle exacto de 120 fotogramas.
Planos: nueva_general, nueva_tejado (placas solares), nueva_terraza (cerramiento y split), nueva_jardin (piscina y riego)."""
import os
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from piezas import *
import piezas
import vivienda as V
P = os.environ.get("PLANO", "nueva_general"); B = 120
S = escena_base(B, muestras=28)
piezas.S = S
atardecer(fuerza_sol=3.4, elev=38, azim=-35)
import maquinaria as MQ
HUECO = (-9, -17, 3, -11)                                       # piscina: el terreno se abre ahí
MQ.suelo_con_hueco(-80, -60, 80, 60, HUECO, mat("parcela", "#8d8a80", rug=1, ruido=.3), z=-.1)
b = V.bloque_nuevo(-12, 0, 24, 12, plantas=4)
V.placas_solares(-11, 1.0, 11, 11, b["H"], filas=2)
for t in b["terrazas"]:                                          # split en cada terraza, contra el lateral derecho
    s = V.maquina_exterior(t["x1"] - .75, t["y1"] - .35, t["z"], giro=0, nombre=f"split_{t['planta']}_{t['v']}")
    V.girar(s["ventilador"], B, vueltas=6 + t["v"])
    if t["v"] == 0:
        V.hamaca(t["x0"] + 1.4, t["y0"] + .9, 90)
t_cerr = next(t for t in b["terrazas"] if t["planta"] == 1 and t["v"] == 1)
V.cerramiento_terraza(t_cerr, B)
V.cesped(-30, -26, 30, -2.2, hueco=(-10.5, -18.5, 4.5, -9.5))
V.seto(-30, -26.5, 30, -25.8)
for x in (-28, -20, 20, 28):
    V.cipres(x, -24.5)
pisc = V.piscina(*HUECO)
for k in range(3):
    V.hamaca(-7 + k * 3, -20.5, 0)
V.pergola(7, -19, 12, -14)
V.aspersor(-14, -8, B, barrido=80, alcance=4.5, fase=0, centro=-60)
V.aspersor(15, -8, B, barrido=80, alcance=4.5, fase=.5, centro=-120)
V.aspersor(16, -22, B, barrido=90, alcance=4.0, fase=.25, centro=130)
V.aspersor(6, -9, B, barrido=70, alcance=3.5, fase=.6, centro=200)
c = camara({"nueva_general": 28, "nueva_tejado": 30, "nueva_terraza": 35, "nueva_jardin": 32}[P])
if P == "nueva_general":
    mirar(c, (30, -52, 20), (0, -6, 5))
elif P == "nueva_tejado":
    mirar(c, (14, -10, 21), (0, 5, 12.5))
elif P == "nueva_terraza":
    xm = (t_cerr["x0"] + t_cerr["x1"]) / 2
    mirar(c, (xm + 2.5, -8.5, 5.2), (xm - .5, -1.2, 4.3))
else:
    mirar(c, (1, -26, 3.4), (-3, -12, .2))
