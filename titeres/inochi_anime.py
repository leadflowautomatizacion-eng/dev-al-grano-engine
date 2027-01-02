"""Títere Inochi2D (.inp) a partir de una hoja de capas estilo anime (Live2D-like).
uso: python titeres/inochi_anime.py hoja.jpg leo_anime_rig.json salida.inp
Parámetros: Head:: Yaw-Pitch, Head:: Roll, Body:: Roll, Breath, Eye:: Blink, Brow, Mouth:: Shape (bocas),
            Mouth:: Open (apertura continua), Arm:: Left/Right:: Move, Hair:: Physics (péndulo)."""
import sys, json, math
from PIL import Image
sys.path.insert(0, __import__("os").path.dirname(__file__))
from inochi_auto import Generador, uid, tf

class Anime(Generador):
    def construir(self):
        R = self.rig; px, py = R["pivote_cabeza"]
        rel = lambda c: (c[0] - px, c[1] - py)
        cen = lambda r: ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
        yaw = self.param("Head:: Yaw-Pitch", True, (0, .5, 1), (0, .5, 1))
        roll = self.param("Head:: Roll", False, (0, .5, 1))
        broll = self.param("Body:: Roll", False, (0, .5, 1))
        breath = self.param("Breath", False, (0, 1), mn=(0, 0), mx=(1, 1))
        blink = self.param("Eye:: Blink", False, (0, .5, 1), mn=(0, 0), mx=(1, 1))
        brow = self.param("Brow", False, (0, .5, 1))
        nb = list(R["bocas"]); n = len(nb)
        mouth = self.param("Mouth:: Shape", False, [i / (n - 1) for i in range(n)], mn=(0, 0), mx=(n - 1, 1))
        mopen = self.param("Mouth:: Open", False, (0, 1), mn=(0, 0), mx=(1, 1))
        armL = self.param("Arm:: Left:: Move", False, (0, .5, 1)); armR = self.param("Arm:: Right:: Move", False, (0, .5, 1))
        hair = self.param("Hair:: Physics", True, (0, .5, 1), (0, .5, 1))
        A = 16.0                                          # píxeles de giro de los rasgos
        cab, rasgos = [], []
        for nom, p in R["cabeza"].items():
            nx, ny = p.get("malla", [4, 4])
            if "fundido_abajo" in p:                       # el cuello se funde con el del torso, sin corte
                y0, y1 = p["fundido_abajo"]; x0, _, x1, _ = p["reg"]
                for yy in range(y0, y1 + 20):
                    k = max(0.0, 1 - (yy - y0) / (y1 - y0))
                    self.rgba[yy, x0:x1, 3] = (self.rgba[yy, x0:x1, 3] * k).astype("uint8")
            nd = self.parte(nom, p["reg"], *rel(p["c"]), p["z"], nx=nx, ny=ny)
            cab.append(nd)
            if nom == "cara":
                self.deform(yaw, nd, lambda vx, vy, w, h, x, y: (x * A * .5 * max(0, 1 - (2 * vx / w) ** 2) * max(0, 1 - (2 * vy / h) ** 2 * .5),
                                                               y * A * .3 * max(0, 1 - (2 * vx / w) ** 2)))
                continue
            dep = 1.15 if nom.startswith("flequillo") or nom.startswith("pelo_lado") else -0.5
            rasgos.append((nd, dep))
            f = p.get("fisica", 0)
            if f:                                          # balanceo: la punta se mueve más que la raíz
                self.deform(hair, nd, (lambda f: lambda vx, vy, w, h, x, y: (x * 18 * f * max(0, vy / h + .5) ** 1.6, y * 5 * f * max(0, vy / h + .5)))(f))
        fs = R["rasgos_esc"]; O = R["ojos"]
        for l in ("i", "d"):
            c = rel(O["pos_" + l])
            ab = self.parte("Ojo " + l, O["abierto_" + l], *c, 8, s=fs, nx=2, ny=2)
            ce = self.parte("Ojo cerrado " + l, O["cerrado_" + l], c[0], c[1] + 6, 8, s=fs, nx=1, ny=1)
            cj = self.parte("Ceja " + l, O["ceja_" + l], c[0], c[1] + O["ceja_dy"], 7, s=fs, nx=2, ny=1)
            cab += [ab, ce, cj]; rasgos += [(ab, 1.0), (ce, 1.0), (cj, 1.05)]
            self.bind(blink, ab, "transform.s.y", lambda x, y: 1.0 if x < .01 else (.45 if x < .9 else 0.0))
            self.bind(blink, ab, "transform.t.y", lambda x, y: 0.0 if x < .01 else (4.0 if x < .9 else 6.0))
            self.bind(blink, ce, "transform.s.y", lambda x, y: 0.0 if x < .9 else 1.0)
            self.bind(brow, cj, "transform.t.y", lambda x, y: -x * 7)
        nz = self.parte("Nariz", R["nariz"]["reg"], *rel(R["nariz"]["c"]), 7, s=fs, nx=1, ny=1)
        cab.append(nz); rasgos.append((nz, 1.25))
        bocas = self.grupo("Boca", *rel(R["boca_c"]), 6)
        for i, b in enumerate(nb):
            sx, sy = R.get("bocas_esc", {}).get(b, [1, 1])
            m = self.parte("Boca " + b, R["bocas"][b], 0, 0, 0, s=fs, nx=2, ny=2)
            m["transform"]["scale"] = [float(sx), float(sy)]
            bocas["children"].append(m)
            self.bind(mouth, m, "transform.s.y", (lambda i: lambda x, y: 1.0 if round(x) == i else 0.0)(i), modo="Nearest")
        self.bind(mopen, bocas, "transform.s.y", lambda x, y: .75 + .45 * x)
        self.bind(mopen, bocas, "transform.t.y", lambda x, y: 2.5 * x)
        cab.append(bocas); rasgos.append((bocas, 1.1))
        for k, dep in (("cicatriz", 1.0), ("tubo", 1.12)):
            if k in R:
                r = R[k]; nd = self.parte(k, r["reg"], *rel(r["c"]), 5 if k == "tubo" else 6.5, s=r["s"] * 1.0, nx=4, ny=2)
                cab.append(nd); rasgos.append((nd, dep))
        for nd, dep in rasgos:
            self.bind(yaw, nd, "transform.t.x", (lambda d: lambda x, y: x * A * d)(dep))
            self.bind(yaw, nd, "transform.t.y", (lambda d: lambda x, y: y * A * .6 * d)(dep))
        fis = {"uuid": uid(), "name": "Pelo:: Física", "type": "SimplePhysics", "enabled": True, "zsort": 0.0,
               "transform": tf(0, -150), "lockToRoot": False, "children": [], "param": hair["uuid"],
               "model_type": "Pendulum", "map_mode": "XY", "gravity": 1.0, "length": 70.0, "frequency": 1.4,
               "angle_damping": 0.5, "length_damping": 0.5, "output_scale": [1.4, 0.6], "local_only": False}
        cab.append(fis)
        cabeza = self.grupo("Cabeza", 0, 0, 0, cab)
        self.bind(yaw, cabeza, "transform.t.x", lambda x, y: x * 4)
        self.bind(yaw, cabeza, "transform.t.y", lambda x, y: y * 4)
        self.bind(roll, cabeza, "transform.r.z", lambda x, y: x * .1)
        self.bind(breath, cabeza, "transform.t.y", lambda x, y: -x * 4)
        # cuerpo
        T = R["torso"]; tc = cen(T["reg"])
        if "borrar_piel_hasta" in T:                       # quita el cuello del torso: se ve el de la cara bajo el cuello de la chaqueta
            x0, y0, x1, _ = T["reg"]; y1 = T["borrar_piel_hasta"]
            blk = self.rgba[y0:y1, x0:x1].astype(int)
            piel = (blk[..., 0] > 170) & (blk[..., 1] > 120) & (blk[..., 2] > 90) & (blk[..., 0] > blk[..., 2] + 25)
            from scipy import ndimage
            piel = ndimage.binary_dilation(piel, iterations=3)
            self.rgba[y0:y1, x0:x1, 3][piel] = 0; ncx, ncy = T["cuello"]; ex, ey = T["cuello_en"]
        t2h = lambda q: (q[0] - ncx + ex - px, q[1] - ncy + ey - py)     # coords hoja torso -> relativas al pivote
        torso = self.parte("Torso", T["reg"], *t2h(tc), T["z"], nx=6, ny=6)
        self.deform(breath, torso, lambda vx, vy, w, h, x, y: (vx * .015 * x * max(0, .5 - vy / h), -(.5 - vy / h) * 5 * x))
        self.deform(yaw, torso, lambda vx, vy, w, h, x, y: (x * 4 * max(0, .5 - vy / h), 0.0))
        brazos = []
        for l, p, sg in (("i", armL, 1), ("d", armR, -1)):
            B = R["brazo_" + l]
            ab = self.parte("Brazo " + l, B["reg"], *t2h(B["en"]), B["z"], piv=B["hombro"], nx=1, ny=6)
            self.bind(p, ab, "transform.r.z", (lambda sg: lambda x, y: sg * x * .6)(sg))
            self.bind(breath, ab, "transform.t.y", lambda x, y: -x * 2)
            brazos.append(ab)
        raiz = self.grupo("Root", 0, 0, 0, [*brazos, torso, cabeza])
        self.bind(broll, torso, "transform.r.z", lambda x, y: x * .03)
        self.bind(broll, cabeza, "transform.t.x", lambda x, y: x * 8)
        return raiz

if __name__ == "__main__":
    Anime(sys.argv[1], json.load(open(sys.argv[2]))).guardar(sys.argv[3])
