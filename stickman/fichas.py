"""Fichas de los 6 candidatos: un fotograma de cine por personaje + hoja de contactos."""
import math
import sys

import skia

from disenos import CANDIDATOS, leo, vera
from fondos import AzoteaAtardecer, Nieve
from motor import (FPS, H, TF_BOLD, W, Camara, P, Pose, Post, blink_at, col, fotograma, noise, shoulder_of, stand)
from plano import Figura

FONDO = AzoteaAtardecer()
NIEVE = Nieve()
POST = Post()
SUELO = 1010


def escena(clave):
    L, V = Figura(leo(clave)), Figura(vera(clave))

    def frame(c, t):
        cam = Camara(x=1020, y=720, zoom=1.32)
        c.clear(col("#000000"))
        c.save()
        cam.aplicar(c, t)
        FONDO.draw(c, t, cam_x=0)
        FONDO.taller(c, t, x=260)
        FONDO.suelo(c, t, y=SUELO)
        # Leo: de pie, mirando a Vera, mano en el arnés
        pl = Pose(x=1150, facing=-1, turn=.55)
        stand(L.rig, pl, SUELO, t, seed=1)
        pl.lean = -.05
        sh = shoulder_of(L.rig, pl)
        pl.rh = (sh[0] - 18, sh[1] + 70)
        pl.look = (-.4, .35)
        pl.brow, pl.brow_up = .6, .3
        pl.smile = -.2
        pl.blink = blink_at(t, 1)
        # Vera: mira hacia arriba, a su padre
        pv = Pose(x=880, facing=1, turn=.55)
        stand(V.rig, pv, SUELO, t, seed=2)
        pv.look = (.5, -.6)
        pv.brow, pv.brow_up = .3, .2
        pv.smile = .35
        pv.hair = math.sin(t * 2)
        pv.blink = blink_at(t, 2)
        luz = (1.0, -.5) if clave != "3_farol" else (.6, -.6)
        V.draw(c, pv, luz=(-.9, -.5), sombra_suelo=SUELO)
        L.draw(c, pl, luz=(-.9, -.5), sombra_suelo=SUELO)
        NIEVE.draw(c, t)
        c.restore()
        POST.aplicar(c, t, grain=.05)
        nombre, desc, _ = CANDIDATOS[clave]
        f1, f2 = skia.Font(TF_BOLD, 52), skia.Font(TF_BOLD, 26)
        c.drawString(f"{clave[0]} · {nombre}", 70, 110, f1, P("#ffffff"))
        c.drawString(desc, 72, 152, f2, P("#ffffff", 210))

    return frame


if __name__ == "__main__":
    out = sys.argv[1]
    claves = sys.argv[2:] or list(CANDIDATOS)
    for k in claves:
        fotograma(f"{out}/ficha_{k}.png", 0.15, escena(k))
        print("ok", k, flush=True)
