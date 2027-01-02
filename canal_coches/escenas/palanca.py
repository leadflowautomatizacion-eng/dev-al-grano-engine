"""Gancho: selector P R N D de noche, la N encendida. Cámara en vuelo (Nacho Farm modo vuelo)."""
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from mecanica import *
T = tiempos(); N = T.get("palanca", 150); I = T.get("palanca_inicio", 1)
S = escena_base(I + N, muestras=32)
estudio(fondo="#07090d", hdri="estudio", fuerza=.6, recorte="#ff5a4f")
p = palanca_prnd("N")
c = camara(55)
dof(c, p["letras"]["N"], fstop=2.0)
vuelo(c, [(I, (.42, -.52, .34), (0, -.03, .11)), (I + N - 1, (.2, -.3, .22), (0, -.04, .1))])
guardar_anclas({"letra_n": p["letras"]["N"], "pomo": p["pomo"]}, I, I + N - 1)
creditos()
