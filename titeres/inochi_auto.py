"""Genera un títere Inochi2D (.inp) automáticamente a partir de una hoja de piezas y un rig JSON.
Crea mallas deformables, parámetros y física:
  Head:: Yaw-Pitch (giro con profundidad: rasgos y pelo se desplazan, la cara se curva)
  Head:: Roll, Body:: Roll, Breath, Eye:: Blink, Eye:: Move, Brow, Mouth:: Shape (bocas), Arm:: L/R,
  Hair:: Physics (péndulo que balancea el flequillo)
uso: python titeres/inochi_auto.py hoja.jpg rig.json salida.inp"""
import sys, io, json, struct, math, random
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, __import__("os").path.dirname(__file__))
from recortar import alfa_magenta

_uid = random.Random(7)
def uid(): return _uid.randrange(1 << 20, (1 << 31) - 1)

def malla(w, h, nx, ny):
    """rejilla centrada en (0,0) con uvs 0..1"""
    verts, uvs, idx = [], [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            verts += [(u - .5) * w, (v - .5) * h]; uvs += [u, v]
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i; b = a + 1; c = a + nx + 1; d = c + 1
            idx += [a, b, c, b, d, c]
    return verts, uvs, idx

def tf(x=0, y=0, rot=0, sx=1, sy=1):
    return {"trans": [float(x), float(y), 0.0], "rot": [0.0, 0.0, float(rot)], "scale": [float(sx), float(sy)]}

class Generador:
    def __init__(self, hoja, rig):
        self.rgba = alfa_magenta(np.asarray(Image.open(hoja).convert("RGB")))
        self.rig = rig; self.tex = []; self.params = {}; self.nodos = {}
        self.textura(None, Image.new("RGBA", (2, 2), (0, 0, 0, 0)))   # textura 0 vacía (emisiva/relieve por defecto)

    def textura(self, reg, extra=None):
        if extra is None:
            x0, y0, x1, y1 = reg; im = Image.fromarray(self.rgba[y0:y1, x0:x1])
        else: im = extra
        a = np.asarray(im.convert("RGBA")).astype(np.float32)
        a[..., :3] *= a[..., 3:4] / 255.0                  # Inochi2D espera alfa premultiplicado
        im = Image.fromarray(a.round().astype(np.uint8))
        b = io.BytesIO(); im.save(b, "PNG"); self.tex.append(b.getvalue())
        return len(self.tex) - 1, im.size

    def parte(self, nombre, reg, x, y, z, s=1.0, piv=None, nx=4, ny=4, img=None, base_sy=1.0, hijos=None):
        t, (w, h) = self.textura(reg, img)
        w, h = w * s, h * s
        verts, uvs, idx = malla(w, h, nx, ny)
        # pivote: por defecto el centro; si se da, desplaza la malla para que el origen quede en él
        ox = oy = 0.0
        if piv is not None:
            ox = (reg[0] + reg[2]) / 2 - piv[0]; oy = (reg[1] + reg[3]) / 2 - piv[1]
            ox *= s; oy *= s
            verts = [v + (ox if k % 2 == 0 else oy) for k, v in enumerate(verts)]
        n = {"uuid": uid(), "name": nombre, "type": "Part", "enabled": True, "zsort": float(z),
             "transform": tf(x, y, sy=base_sy), "lockToRoot": False,
             "mesh": {"verts": verts, "uvs": uvs, "indices": idx, "origin": [0.0, 0.0]},
             "textures": [t, 4294967295, 4294967295], "blend_mode": "Normal", "tint": [1.0, 1.0, 1.0],
             "screenTint": [0.0, 0.0, 0.0], "mask_threshold": 0.5, "opacity": 1.0, "psdLayerPath": "",
             "children": hijos or []}
        n["_nv"] = len(verts) // 2; n["_v"] = verts; n["_wh"] = (w, h)
        self.nodos[nombre] = n
        return n

    def grupo(self, nombre, x, y, z=0.0, hijos=None):
        n = {"uuid": uid(), "name": nombre, "type": "Node", "enabled": True, "zsort": float(z),
             "transform": tf(x, y), "lockToRoot": False, "children": hijos or []}
        self.nodos[nombre] = n; return n

    def param(self, nombre, vec2, ax, ay=(0.0,), mn=(-1, -1), mx=(1, 1)):
        p = {"uuid": uid(), "name": nombre, "is_vec2": vec2, "min": list(map(float, mn)), "max": list(map(float, mx)),
             "defaults": [0.0, 0.0], "axis_points": [list(map(float, ax)), list(map(float, ay))], "bindings": []}
        self.params[nombre] = p; return p

    def bind(self, p, nodo, campo, fn, modo="Linear"):
        """fn(x, y) -> valor en cada punto de eje (x,y en valores reales del parámetro)"""
        ax, ay = p["axis_points"]
        vals, sets = [], []
        for xn in ax:
            fila, sf = [], []
            for yn in ay:
                xv = p["min"][0] + xn * (p["max"][0] - p["min"][0]); yv = p["min"][1] + yn * (p["max"][1] - p["min"][1])
                fila.append(fn(xv, yv)); sf.append(True)
            vals.append(fila); sets.append(sf)
        p["bindings"].append({"node": nodo["uuid"], "param_name": campo, "values": vals, "isSet": sets,
                              "interpolate_mode": modo})

    def deform(self, p, nodo, fn):
        """fn(vx, vy, w, h, x, y) -> (dx, dy) por vértice"""
        v = nodo["_v"]; w, h = nodo["_wh"]
        self.bind(p, nodo, "deform", lambda x, y: [list(fn(v[2 * i], v[2 * i + 1], w, h, x, y)) for i in range(len(v) // 2)])

    def construir(self):
        R = self.rig; S = R.get("escala", 1.0)
        T = R["torso"]; nx, ny = T["cuello"]
        P = lambda k: R[k]["reg"]
        def pos(px, py):            # coordenadas de la hoja (rig de la cabeza) -> relativas al cuello de la cabeza
            hx, hy = R["cabeza"]["piv"]; return (px - hx) * S, (py - hy) * S
        # parámetros
        yaw = self.param("Head:: Yaw-Pitch", True, (0, .5, 1), (0, .5, 1))
        roll = self.param("Head:: Roll", False, (0, .5, 1))
        broll = self.param("Body:: Roll", False, (0, .5, 1))
        breath = self.param("Breath", False, (0, 1), mn=(0, 0), mx=(1, 1))
        blink = self.param("Eye:: Blink", False, (0, .55, 1), mn=(0, 0), mx=(1, 1))
        emove = self.param("Eye:: Move", True, (0, .5, 1), (0, .5, 1))
        brow = self.param("Brow", False, (0, .5, 1))
        bocas = R["bocas"]; nb = len(bocas)
        mouth = self.param("Mouth:: Shape", False, [i / (nb - 1) for i in range(nb)], mn=(0, 0), mx=(nb - 1, 1))
        armL = self.param("Arm:: Left:: Move", False, (0, .5, 1)); armR = self.param("Arm:: Right:: Move", False, (0, .5, 1))
        hair = self.param("Hair:: Physics", True, (0, .5, 1), (0, .5, 1))

        F = R["cara"]; fs = F["esc"] * S
        A = R.get("giro_px", 26) * S                       # desplazamiento máximo de los rasgos al girar
        cab = []
        cara = self.parte("Cara", P("cabeza"), *pos((P("cabeza")[0] + P("cabeza")[2]) / 2, (P("cabeza")[1] + P("cabeza")[3]) / 2), 10, s=S, nx=8, ny=8)
        cab.append(cara)
        # la cara se curva: el centro se desplaza más que los bordes (volumen esférico)
        self.deform(yaw, cara, lambda vx, vy, w, h, x, y: (x * A * .55 * max(0, 1 - (2 * vx / w) ** 2) * max(0, 1 - (2 * vy / h) ** 2 * .6),
                                                             y * A * .35 * max(0, 1 - (2 * vx / w) ** 2)))
        rasgos = []
        for lado in ("izq", "der"):
            ox, oy = pos(*F["ojo_" + lado])
            ab = self.parte("Ojo " + lado, P("ojo_" + lado), ox, oy, 8, s=fs, nx=2, ny=2)
            pu = self.parte("Pupila " + lado, P("pupila_" + lado), ox, oy + 3 * S, 7, s=fs, nx=1, ny=1)
            ce = self.parte("Ojo cerrado " + lado, P("cerrado_" + lado), ox, oy + 5 * S, 8, s=fs, nx=1, ny=1)
            bx, by = pos(*F["ceja_" + lado])
            cj = self.parte("Ceja " + lado, P("ceja_" + lado), bx, by, 7, s=fs, nx=2, ny=1)
            cab += [ab, pu, ce, cj]; rasgos += [(ab, 1.0), (pu, 1.1), (ce, 1.0), (cj, 1.05)]
            # escala multiplicativa (Inochi2D multiplica): 1 = normal, 0 = oculto. Los controles nunca envían 0 exacto.
            self.bind(blink, ab, "transform.s.y", lambda x, y: 1.0 if x < .01 else (.4 if x < .9 else 0.0))
            self.bind(blink, pu, "transform.s.y", lambda x, y: 1.0 if x < .01 else (.45 if x < .9 else 0.0))
            self.bind(blink, ce, "transform.s.y", lambda x, y: 0.0 if x < .9 else 1.0)
            self.bind(emove, pu, "transform.t.x", lambda x, y: x * 11 * fs * 2)
            self.bind(emove, pu, "transform.t.y", lambda x, y: y * 7 * fs * 2)
            self.bind(brow, cj, "transform.t.y", lambda x, y: -x * 14 * S)
        # nariz dibujada (la hoja no la trae)
        im = Image.new("RGBA", (60, 70), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.line([(30, 8), (22, 40), (20, 52), (36, 56)], fill=(25, 20, 20, 255), width=5, joint="curve")
        nz = self.parte("Nariz", None, *pos(*F["nariz"]), 7, s=S * .9, nx=1, ny=1, img=im)
        cab.append(nz); rasgos.append((nz, 1.25))
        bx, by = pos(*F["boca"])
        for i, b in enumerate(bocas):
            m = self.parte("Boca " + b, P("boca_" + b), bx, by, 7, s=fs * R.get("bocas_esc", {}).get(b, 1), nx=1, ny=1,
                           base_sy=1.0)
            cab.append(m); rasgos.append((m, 1.1))
            self.bind(mouth, m, "transform.s.y", (lambda i: lambda x, y: 1.0 if round(x) == i else 0.0)(i), modo="Nearest")
        for k, z, dep in (("cicatriz", 6.5, 1.0), ("tubo", 6, 1.15)):
            if k in R:
                r = R[k]; n = self.parte(k, r["reg"], *pos(*r["pos"]), z, s=r["s"] * S, nx=4, ny=2)
                n["transform"]["scale"] = [r.get("sx", 1.0), r.get("sy", 1.0)]
                cab.append(n); rasgos.append((n, dep))
        for n, dep in rasgos:                               # parallax de los rasgos al girar
            self.bind(yaw, n, "transform.t.x", (lambda d: lambda x, y: x * A * d)(dep))
            self.bind(yaw, n, "transform.t.y", (lambda d: lambda x, y: y * A * .6 * d)(dep))
        pe = R["pelo"]
        pelo = self.parte("Pelo", pe["reg"], *pos(*pe["pos"]), 3, s=pe.get("s", 1) * S, nx=6, ny=5)
        cab.append(pelo)
        self.bind(yaw, pelo, "transform.t.x", lambda x, y: x * A * .7)
        self.bind(yaw, pelo, "transform.t.y", lambda x, y: y * A * .45)
        # el flequillo se balancea con la física: los vértices de abajo se mueven más
        self.deform(hair, pelo, lambda vx, vy, w, h, x, y: (x * 22 * S * max(0, (vy / h + .5)) ** 1.5, y * 6 * S * max(0, (vy / h + .5))))
        fis = {"uuid": uid(), "name": "Pelo:: Física", "type": "SimplePhysics", "enabled": True, "zsort": 0.0,
               "transform": tf(0, -200 * S), "lockToRoot": False, "children": [], "param": hair["uuid"],
               "model_type": "Pendulum", "map_mode": "XY", "gravity": 1.0, "length": 90.0, "frequency": 1.2,
               "angle_damping": 0.6, "length_damping": 0.5, "output_scale": [1.2, 0.6], "local_only": False}
        cab.append(fis)
        cabeza = self.grupo("Cabeza", 0, 0, 0, cab)
        self.bind(yaw, cabeza, "transform.t.x", lambda x, y: x * 6 * S)
        self.bind(yaw, cabeza, "transform.t.y", lambda x, y: y * 5 * S)
        self.bind(roll, cabeza, "transform.r.z", lambda x, y: x * .09)
        self.bind(breath, cabeza, "transform.t.y", lambda x, y: -x * 10 * S)
        # cuerpo
        tx0, ty0, tx1, ty1 = T["reg"]
        torso = self.parte("Torso", T["reg"], ((tx0 + tx1) / 2 - nx) * S, ((ty0 + ty1) / 2 - ny) * S, 20, s=S, nx=6, ny=6)
        self.deform(breath, torso, lambda vx, vy, w, h, x, y: (vx * .012 * x, (vy - h / 2) * .018 * x))
        self.deform(yaw, torso, lambda vx, vy, w, h, x, y: (x * 7 * S * max(0, .5 - vy / h), 0.0))
        cabeza["transform"]["trans"] = [0.0, 0.0, 0.0]
        brazos = []
        for lado, p in (("izq", armL), ("der", armR)):
            fa = R["antebrazo_" + lado]; ex, ey = fa["codo"]; wx, wy = fa["muneca"]
            cx, cy = T["codo_" + lado]
            dentro = fa.get("dentro", 0)
            ab = self.parte("Antebrazo " + lado, fa["reg"], (cx - nx) * S, (cy - ny) * S, 25, s=S, piv=(ex, ey - dentro), nx=1, ny=4)
            L = (math.hypot(wx - ex, wy - ey) + dentro - fa.get("solape", 24)) * S
            m = R["manos"][fa["mano"]]
            mano = self.parte("Mano " + lado, m["reg"], 0, L, -1, s=m.get("s", 1) * S, piv=m["muneca"], nx=1, ny=1)
            mano["transform"]["rot"][2] = math.radians(90 - m["dir"]) if m["dir"] != -90 else math.pi
            ab["children"].append(mano)
            sg = 1 if lado == "izq" else -1
            self.bind(p, ab, "transform.r.z", (lambda sg: lambda x, y: sg * x * 1.1)(sg))
            self.bind(broll, ab, "transform.r.z", lambda x, y: x * .05)
            brazos.append(ab)
        raiz = self.grupo("Root", 0, 0, 0, [*brazos, torso, cabeza])
        self.bind(broll, torso, "transform.r.z", lambda x, y: x * .03)
        self.bind(broll, cabeza, "transform.t.x", lambda x, y: x * 14 * S)
        return raiz

    def guardar(self, salida):
        raiz = self.construir()
        def limpiar(n):
            for k in [k for k in n if k.startswith("_")]: del n[k]
            for ch in n.get("children", []): limpiar(ch)
        limpiar(raiz)
        js = {"meta": {"name": self.rig.get("nombre", "titere"), "version": "v0.8.0", "rigger": "inochi_auto", "artist": None,
                       "rights": None, "copyright": None, "licenseURL": None, "contact": None, "reference": None,
                       "thumbnailId": 4294967295, "preservePixels": False},
              "physics": {"pixelsPerMeter": 1000.0, "gravity": 9.8}, "nodes": raiz,
              "param": list(self.params.values()), "automation": None}
        data = json.dumps(js).encode()
        with open(salida, "wb") as f:
            f.write(b"TRNSRTS\x00"); f.write(struct.pack(">I", len(data))); f.write(data)
            f.write(b"TEX_SECT"); f.write(struct.pack(">I", len(self.tex)))
            for t in self.tex: f.write(struct.pack(">I", len(t))); f.write(b"\x00"); f.write(t)

if __name__ == "__main__":
    Generador(sys.argv[1], json.load(open(sys.argv[2]))).guardar(sys.argv[3])
