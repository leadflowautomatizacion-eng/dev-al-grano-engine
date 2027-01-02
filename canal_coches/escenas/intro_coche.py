"""Arranque del vídeo: calle al atardecer, semáforo en rojo, el coche parado con su conductor y la mano en la palanca.
La cámara se acerca y la carrocería se vuelve rayos X hasta dejar ver la caja de cambios en su sitio.
Plano «intro_coche» (tipo actions: cámara y material se mueven, se renderiza entero en Actions)."""
import math
import sys
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "canal_casa"))
from mecanica import *
import piezas
import recursos
import coche as C
T = tiempos(); N = T.get("intro_coche", 240); I = T.get("intro_coche_inicio", 1)
S = escena_base(I + N - 1, muestras=32)
piezas.S = S
piezas.atardecer(fuerza_sol=2.4, elev=9, azim=-140)
piezas.calle(-60, 60, y_acera=4.5)
from biblioteca import bloque_90
try:
    import biblioteca as B
    B.bloque_90(-20, 11, plantas=6); B.bloque_50(2, 11, plantas=4); B.bloque_90(20, 11, plantas=7)
except Exception as e:  # noqa: BLE001
    print("fondo sin edificios:", e)
C.semaforo(.5, 5.0, "rojo")
car = C.coche_real((0, -1.6, 0), giro=180)     # mira a -X: el conductor (izquierda) queda del lado de la cámara
if car:
    print("volante", car["volante"])
    C.conductor_en(car, car["volante"])
    mec = C.mecanica_dentro(None, -1.3, .42, 1.25, y=-1.6, mundo=True, giro=180)    # caja detrás del motor delantero
else:
    car = C.carroceria("#b3121d")
    car["raiz"].location = (0, -1.6, 0)
    car["raiz"].rotation_euler.z = math.pi
    C.interior(car["raiz"])
    C.persona(car["raiz"])
    mec = C.mecanica_dentro(car["raiz"])
a, b = I, I + N - 1
f_x0, f_x1 = I + int(N * .58), I + int(N * .8)
C.revelar(f_x0, f_x1, .92)
c = camara(32)
vuelo(c, [(a, (-8.5, -7.4, 1.8), (-.4, -1.5, .85)),
          (I + int(N * .45), (-3.5, -3.3, 1.75), (-.3, -1.6, .95)),
          (f_x0, (-3.2, -3.9, 1.5), (-1.0, -1.6, .65)),
          (b, (-3.0, -3.7, 1.45), (-.95, -1.6, .62))])
vx, vy, vz = car["volante"] if "volante" in car else (-.7, -1.6, .8)
guardar_anclas({"conductor": (vx + .6, vy, vz + .45), "palanca": (vx + .2, vy - .3, .78), "caja": (-1.3, -1.6, .42), "semaforo": (.5, 5.0, 3.4)}, I, I + N - 1, prefijo="intro_coche:")
creditos()
