"""Plano medio/primer plano al estilo de la referencia: fondo desenfocado con bokeh y luz cálida lateral."""
import math, random, sys
import skia
from motor import *
from plano import Figura, Diseno
from disenos import leo, vera
from fondos import AzoteaAtardecer, _blur

class Bokeh:
    def __init__(self, seed=3):
        base = AzoteaAtardecer()
        s = skia.Surface(2400, 1350); c = s.getCanvas()
        base.draw(c, 0.0); base.taller(c, 0.0, x=260)
        self.img = _blur(s.makeImageSnapshot(), 14)
        rng = random.Random(seed)
        self.dots = [(rng.uniform(0, W), rng.uniform(80, H * .8), rng.uniform(14, 46),
                      rng.choice(["#ffcf7a", "#ffb35c", "#fff0c4", "#ff9e6b", "#9fc4ff"]), rng.randint(40, 120)) for _ in range(70)]
    def draw(self, c, t, x0=-260, y0=-260, zoom=1.5):
        c.save(); c.scale(zoom, zoom); c.drawImage(self.img, x0, y0); c.restore()
        for x, y, r, cc, a in self.dots:
            c.drawCircle(x + math.sin(t * .3 + r) * 4, y, r, P(cc, a, blur=2.5, blend=skia.BlendMode.kScreen))

def frame_factory(dis_leo, dis_vera):
    L = Figura(dis_leo); BK = Bokeh(); post = Post()
    def f(c, t):
        BK.draw(c, t)
        # luz cálida desde la izquierda (ventana del taller)
        c.drawRect(skia.Rect(0, 0, W, H), P(shader=linear((0, 0), (W, 0), [col("#ffb35c", 90), col("#ffb35c", 0)])))
        p = Pose(x=1120, facing=-1, turn=.5)
        L.rig.s = L.d.escala = 2.35
        stand(L.rig, p, 2050, t, seed=1)
        sh = shoulder_of(L.rig, p)
        p.rh = (sh[0] - 150, sh[1] + 120); p.lh = (sh[0] + 60, sh[1] + 300)
        p.look = (-.6, .1); p.brow, p.brow_up = .7, .4; p.smile = -.25; p.mouth = 0
        p.head = -.08
        L.draw(c, p, luz=(-1, -.35), borde_px=3.2)
        post.aplicar(c, t, grain=.04)
    return f

if __name__ == "__main__":
    fotograma(sys.argv[1], 0.2, frame_factory(leo("1_carbon"), vera("1_carbon")))
