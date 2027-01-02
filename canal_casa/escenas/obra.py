"""Obra en marcha: edificio a medio construir, grúa torre girando con un palé de ladrillos, excavadora cavando,
camión hormigonera con el bombo girando, andamio, valla, palés y conos. Bucle exacto de 120 fotogramas (2 s).
Planos: obra_general (toda la obra), obra_grua (desde abajo, la grúa contra el cielo), obra_excavadora (de cerca)."""
import os
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from piezas import *
import piezas
import maquinaria as MQ
P = os.environ.get("PLANO", "obra_general"); B = 120
S = escena_base(B, muestras=28)
piezas.S = S
atardecer(fuerza_sol=3.2, elev=32, azim=-50)
MQ.suelo_con_hueco(-60, -50, 60, 60, (-6, -16, 4, -9), mat("solar", "#8a7a62", rug=1, ruido=.45, escala_ruido=4))
MQ.edificio_en_obra(-9, 0, ancho=18, fondo=12, hechas=3.6)
MQ.andamio(-9, -.6, 0, 18, 6.2)
g = MQ.grua_torre(14, 8, alto=30, pluma=38, contra=12)
MQ.animar_grua(g, B, giro_grados=28, carro=(.35, .7), gancho=(-16, -9))
g["giro"].rotation_euler.z += 0
g["raiz"].rotation_euler.z = 2.6
MQ.zanja(-6, -16, 4, -9, prof=2.2)
e = MQ.excavadora(-1, -19.5, giro=90)
MQ.animar_excavadora(e, B)
h = MQ.hormigonera(14, -12, giro=180)
MQ.animar_hormigonera(h, B, vueltas=1)
MQ.valla_obra(-24, 27, -26)
for x, y in ((8, -4), (9.5, -4), (8, -5.5)):
    MQ.pale_ladrillos(x, y)
for k in range(8):
    MQ.cono(-10 + k * 2.2, -24)
c = camara({"obra_general": 30, "obra_grua": 22, "obra_excavadora": 40}[P])
if P == "obra_general":
    mirar(c, (26, -46, 17), (1, -7, 8))
elif P == "obra_grua":
    mirar(c, (6, -14, 1.7), (14, 8, 24))
else:
    mirar(c, (9, -29, 5.5), (-1, -15, .2))
