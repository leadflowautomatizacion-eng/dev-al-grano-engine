"""Prueba completa en pequeño, sin GPU ni red: python pruebas/prueba.py (un minuto)."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

G = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(G))
import vuelo as V  # noqa: E402

# misma cámara → misma imagen; cámara movida 1 m a la derecha → todo se corre f/z píxeles
c = {"f": 1, "mundo": np.eye(4).tolist(), "fx": 100., "fy": 100., "cx": 80., "cy": 45.}
z = np.full((90, 160), 10, np.float32)
zb, U, _ = V.mirar(c, z, c, (160, 90))
assert abs(U[40, 50] - 50) < .01 and abs(zb[40, 50] - 10) < .01
m = np.eye(4)
m[0, 3] = 1
assert abs(V.mirar(c, z, {**c, "mundo": m.tolist()}, (160, 90))[1][40, 50] - 60) < .01

# algo que está en una imagen y en la otra no: se detecta, y con la cámara quieta nada más se da por nuevo
z2 = z.copy()
z2[30:60, 60:80] = 6
nv = V.falta_en(c, z2, np.ones(z.shape, bool), c, z)
assert nv[32:58, 62:78].all() and nv.sum() <= 600 and not V.falta_en(c, z, np.ones(z.shape, bool), c, z2).any()
pie = {**c, "mundo": [[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]]}      # cámara de pie, mirando al frente
al = V.alzar(pie, np.full((90, 160), 10, np.float32), nv, .5)      # a medias: lo de abajo se ve, lo de arriba no
assert al[55, 70] > .9 and al[33, 70] < .1

E = G / "ejemplo"
with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    for f in (*E.iterdir(), G / "pruebas" / "movil.py", G / "pruebas" / "crece.py"):
        (t / f.name).write_bytes(f.read_bytes())
    (t / "movil.py").write_text((t / "movil.py").read_text().replace('.parent.parent / "ejemplo"', ".parent"))
    base = {"fps": 30, "ancho": 480, "alto": 270, "kbps": 3000}
    bl = {"id": "a", "motor": "blender", "archivo": "ciudad.py", "desde": 1, "hasta": 60}
    (t / "foto.png").write_bytes(b"")

    def corre(nombre, escenas, **k):
        (t / f"{nombre}.json").write_text(json.dumps({**base, "id": nombre, "escenas": escenas, **k}))
        r = subprocess.run([sys.executable, str(G / "granja.py"), "hacer", str(t / f"{nombre}.json"), "--blender-aqui"], cwd=t, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    web = json.loads((E / "proyecto.json").read_text())["escenas"][1] | {"segundos": 2}
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=9", str(t / "voz.wav")], check=True)
    r, s = corre("bueno", [bl | {"hasta": 30}, bl | {"id": "b", "desde": 200, "hasta": 203, "modo": "todo"}, web], audio="voz.wav")
    assert r == 0 and "QA: OK" in s and s.count("[granja] Blender") == 1, s
    r, s2 = corre("bueno", [bl | {"hasta": 30}, bl | {"id": "b", "desde": 200, "hasta": 203, "modo": "todo"}, web], audio="voz.wav")
    assert r == 0 and "fotogramas en" not in s2, "no retoma: " + s2
    r, s = corre("movido", [bl | {"archivo": "movil.py"}])
    assert r == 1 and "en movimiento" in s, s
    r, s = corre("mudo", [web | {"motor": "imagen", "archivo": "foto.png"}])
    assert r == 1 and "ilegible" in s, s
    gu = {"id": "g", "motor": "guion", "archivo": "crece.py", "orden": ["python3", "-W", "ignore", "crece.py", "{salida}"], "fps": 6, "desde": 0, "hasta": 12, "cada": 6, "extra": 1}
    r, s = corre("guion", [gu])
    d = t / "produccion" / "guion" / "g"
    assert (d / "000012.npy").exists() and len(json.loads((d / "plan.json").read_text())["claves"]) == 4, s
    assert r == 0 and "61 fotogramas" in s and "QA: OK" in s, s
    r, s = corre("roto", [gu | {"orden": ["python3", "crece.py"]}])
    assert r == 1 and "no ha dado ninguna imagen" in s, s
print("PRUEBAS: OK")
