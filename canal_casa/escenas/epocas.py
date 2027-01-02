"""Una calle con un edificio de cada época (años 50, 70, 90 y actual) y su año encima.
Plano «epocas»: travelling lateral por la acera de enfrente, de lo viejo a lo nuevo."""
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from piezas import *
import piezas
import biblioteca as B
T = tiempos(); N = T["epocas"]; I0 = T.get("epocas_inicio", 1)
S = escena_base(I0 + N - 1, muestras=28)
piezas.S = S
atardecer(fuerza_sol=3.0, elev=20, azim=-35)
calle(-40, 90)
B.bloque_50(-30, 0, plantas=4)
bloque_70(-8, 0, plantas=7, ancho=16)
B.bloque_90(16, 0, plantas=6, ancho=18)
B.bloque_actual(42, 0, plantas=6, ancho=20)
for x, z, txt in ((-23, 16.6, "AÑOS 50"), (0, 24.0, "AÑOS 70"), (25, 21.2, "AÑOS 90"), (52, 22.4, "HOY")):
    B.etiqueta(txt, x, -1.0, z, tam=1.5)
for x in range(-34, 70, 9):
    arbol(x + 3, -2.2)
c = camara(30)
vuelo(c, [(I0, (-20, -50, 8), (-20, 0, 11.5)), (I0 + N - 1, (50, -50, 8), (50, 0, 11.5))])
