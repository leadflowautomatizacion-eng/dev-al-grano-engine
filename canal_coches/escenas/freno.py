"""Freno de disco girando. Planos: freno_frio (normal) y freno_caliente (disco al rojo tras frenar mucho en bajada)."""
import math
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from mecanica import *
P = plano("freno_frio"); B = 60
S = escena_base(B, muestras=28)
estudio(fondo="#07090d", hdri="estudio", fuerza=.6 if P == "freno_caliente" else .9, recorte="#ff8a3d" if P == "freno_caliente" else "#7fc8ff")
f = freno_disco(r=.16, temperatura=.85 if P == "freno_caliente" else 0)
f["raiz"].location.z = .3
# el disco cierra el bucle con 36 aletas: gira un múltiplo de 2π/36
import mecanica as M
M._lineal(f["disco"], "rotation_euler", 2, 0, -2 * math.pi * 6 / 36, 1, B + 1)
c = camara(55)
mirar(c, (.52, -.68, .52), (0, 0, .3))
dof(c, (0, -.02, .3), 3.5)
guardar_anclas({"disco": (.1, -.02, .22), "pinza": (0, -.02, .45), "pastilla": (0, -.03, .43)}, 1, B, prefijo=P + ":")
creditos()
