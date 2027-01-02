"""Motor de 4 cilindros por dentro, en marcha. Bucle exacto de una vuelta de cigüeñal (60 fotogramas).
Planos: motor_general (3/4), motor_piston (de cerca, un cilindro)."""
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from mecanica import *
P = plano("motor_general"); B = 60
S = escena_base(B, muestras=28)
estudio(fondo="#080b11", hdri="estudio", fuerza=.8, recorte="#7fc8ff")
m = motor_l4()
m["raiz"].location.z = .14
animar_motor(m, vueltas=1, f0=1, f1=B + 1)
c = camara(45 if P == "motor_general" else 50)
if P == "motor_general":
    mirar(c, (.62, -.85, .62), (0, 0, .3))
    dof(c, (0, 0, .3), 5.6)
else:
    mirar(c, (-.02, -.62, .5), (-.138, 0, .34))
    dof(c, (-.138, 0, .36), 2.8)
guardar_anclas({"piston": (-.138, -.04, .4), "biela": (-.138, -.03, .24), "ciguenal": (.05, -.04, .14), "bujia": (-.138, 0, .5)}, 1, B, prefijo=P + ":")
creditos()
