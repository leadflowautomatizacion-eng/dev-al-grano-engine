"""Pruebas sin red: python pruebas/prueba.py"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import empaquetar as e  # noqa: E402
from motor import ideas, minis, modelo, ver, yt  # noqa: E402
from motor.texto import cifras, simbolos  # noqa: E402

for s, n in {"534.206 visualizaciones": 534206, "1,2 M de visualizaciones": 1200000, "53 mil visualizaciones": 53000,
             "1.2M views": 1200000, "12,345 views": 12345, "9K views": 9000}.items():
    assert yt.visitas(s) == n, (s, yt.visitas(s))
for s, n in {"hace 7 meses": 210, "hace 1 año": 365, "hace 2 semanas": 14, "hace 6 días": 6, "3 weeks ago": 21, "1 year ago": 365,
             "2 months ago": 60}.items():
    assert yt.antiguedad(s) == n, (s, yt.antiguedad(s))
assert cifras("1.656 y 2,5 y 120.000") == {"1656", "2.5", "120000"} and simbolos("380 dólares") == "380 $"

ok = {"1656"}
assert "cifra" in e.motivo_titulo("Las Meninas vale 999 millones", ok, {})
assert "emoji" in e.motivo_titulo("El cuadro que te mira 🪞🔥", ok, {}) and e.motivo_titulo("El cuadro que te mira 🪞", ok, {}) is None
assert e.ruta_canal("https://www.youtube.com/@Uno.Dos/videos") == "@Uno.Dos" and e.ruta_canal("@x") == "@x"
assert e.ruta_canal("https://youtube.com/channel/UC" + "a" * 22) == "channel/UC" + "a" * 22
assert yt.adivina_idioma("the history of the war and how it is told to you") == "en" and yt.adivina_idioma("el arte de la guerra y los reyes") == "es"
assert e.motivo_titulo("Las Meninas: qué pasó en 1656", ok, {}) is None
assert minis.motivo({"plantilla": "foto", "texto": "uno dos tres cuatro cinco", "fotograma": 1}, ok, Path("."), 3)
assert minis.motivo({"plantilla": "foto", "texto": "Mira", "fotograma": 9}, ok, Path("."), 3)
assert e.capitulos([{"t": "0:00", "titulo": "a"}, {"t": "0:20", "titulo": "b"}, {"t": "1:05", "titulo": "c"}], 90)[0][2] == "1:05 c"
assert e.capitulos([{"t": "0:00", "titulo": "a"}, {"t": "0:05", "titulo": "b"}, {"t": "1:05", "titulo": "c"}], 90)[1]

# el modelo encuentra una señal real y NO se inventa una que no existe
r = np.random.default_rng(0)


def muestra(s):
    X, f = [], []
    for c in range(40):
        for _ in range(25):
            x = (r.random(12) < .3).astype(float)
            X.append(x)
            f.append({"canal_id": str(c), "dias": 30, "x": 2 ** (s * x[0] + r.normal())})
    return modelo.Modelo(np.array(X), f)


assert muestra(1.2).peso > .3 and muestra(0).peso < .2

# encuadre: la cara acaba fuera de la zona del texto, esté donde esté
Z = {"izquierda": (0, .06, .56, .94), "derecha": (.46, .06, 1, .88)}
for cara in ([.45, .2, .12, .25], [.1, .3, .1, .2], [.8, .3, .1, .2]):
    im = Image.new("RGB", (1920, 1080), "#000")
    ImageDraw.Draw(im).rectangle([cara[0] * 1920, cara[1] * 1080, (cara[0] + cara[2]) * 1920, (cara[1] + cara[3]) * 1080], fill="#FFF")
    rec, lado = minis.encuadrar(im, [cara], 16 / 9, Z)
    a = np.asarray(rec.convert("L")) > 128
    ys, xs = np.nonzero(a)
    z = Z[lado]
    dentro = a[int(z[1] * a.shape[0]):int(z[3] * a.shape[0]), int(z[0] * a.shape[1]):int(z[2] * a.shape[1])].sum()
    assert len(xs) and dentro < .06 * a.sum(), (cara, lado, dentro / a.sum())

# todas las plantillas, en los dos formatos, sin texto cortado ni ilegible
d = Path(tempfile.mkdtemp())
Image.effect_noise((1920, 1080), 60).convert("RGB").save(d / "f.jpg")
sp = [{"plantilla": "foto", "texto": "Mira el espejo", "fotograma": 1}, {"plantilla": "marco", "texto": "Mira detrás", "sub": "3 años después", "fotograma": 1},
      {"plantilla": "cifra", "texto": "380 $", "sub": "en una noche"}, {"plantilla": "versus", "contra": "0 $", "texto": "380 $", "sub": "al mes"},
      {"plantilla": "alerta", "texto": "No lo hagas"}, {"plantilla": "terminal", "texto": "Sin límite", "sub": "docker"}]
col = {"fondo": "#1A120B", "tinta": "#FFF7E8", "ac": "#E0B354", "actinta": "#1A120B", "panel": "#2A1D12", "halo": "#5B3A1A", "cif": "#F2C14E"}
for f in ("largo", "short"):
    for p in minis.render(sp, f, [{"archivo": "f.jpg", "caras": []}], d, d, col):
        assert not p["fallos"], (f, p["plantilla"], p["tono"], p["fallos"])
t = d / "s.srt"
t.write_text("1\n00:00:01,000 --> 00:00:03,500\nHola <i>mundo</i>\n\n2\n00:01:02,000 --> 00:01:04,000\nAdiós\n", encoding="utf-8")
assert [(x["ini"], x["texto"]) for x in ver.leer_subs(t)] == [(1.0, "Hola mundo"), (62.0, "Adiós")]
json.dumps(col)

# ideas: agrupa por tema, quita otros países e idiomas
B = np.array([[1, .9, 0, 0], [.9, 1, 0, 0], [0, 0, 1, .8], [0, 0, .8, 1]])
assert sorted(map(sorted, ideas.agrupar(B, .5))) == [[0, 1], [2, 3]] and len(ideas.agrupar(B, .95)) == 4
pat = yt.de_fuera("ES", ["seguro social"])
vs = [{"titulo": t} for t in ("Pensión en España", "Aviso del IMSS", "El Seguro Social sube")]
assert [v["titulo"] for v in yt.quitar(vs, pat)] == ["Pensión en España"] and yt.quitar(vs, yt.de_fuera(None, [])) == vs
assert yt.RARO.search("posso me aposentar? não") and not yt.RARO.search("¿cuánto cobrarás de pensión?")
assert ideas.etiqueta(["Jubilación anticipada ya", "La jubilación anticipada"], __import__("collections").Counter(), 10).startswith(("jubilación", "anticipada"))

assert [yt.antiguedad(x) for x in ("hace 2 m", "hace 3 min", "hace 4 sem.", "hace 1 a", "2 months ago", "5 minutes ago")] == [60, .06, 28, 365, 60, .1]

# nichos: dinero, rapidez, filtros y veredictos
import nichos as nn  # noqa: E402
assert nn.rpm("finanzas", 1)[1] > nn.rpm("finanzas", 0)[1] * 3
c = {"meses": 2, "subs": 2000, "horas": 16000, "canal_id": "a", "canal": "A", "vistas_mes": 400_000, "videos": 9, "videos_mes": 9, "minutos": 12, "foco": 1, "nuevo": True,
     "mejores": [{"vistas": 90_000}, {"vistas": 50_000}], "ganadores": [], "vids": [[12, 9000]] * 4}
assert nn.meses_meta(c) == 1.0 and nn.meses_meta({**c, "subs": None}) is None and nn.meses_meta(c, .1) == 10.0
assert nn.triunfa_nuevo(c, "en") and not nn.triunfa_nuevo({**c, "subs": 100}, "en") and not nn.triunfa_nuevo({**c, "meses": 40}, "en")
m = lambda cs, v, dia: {"videos": v, "vis_dia": dia, "canales": cs}  # noqa: E731
ok = nn.juzgar({"cat": "legal", "en_m": m([c] * 5, 30, 20_000), "es_m": m([{**c, "nuevo": False}], 9, 2_000)}, .35, 50, .1)
lleno = nn.juzgar({"cat": "legal", "en_m": m([c] * 5, 30, 20_000), "es_m": m([{**c, "nuevo": False}] * 9, 30, 9_000)}, .35, 50, .1)
assert ok["veredicto"] == "ENTRAR" and "ocupado" in lleno["veredicto"] and ok["nota"] > lleno["nota"], (ok, lleno)
assert "rentable" in nn.juzgar({"cat": "infantil", "en_m": m([c] * 5, 30, 20_000), "es_m": m([c], 9, 2_000)}, .35, 150, .1)["veredicto"]
assert nn.otro_idioma(["यह कैसे काम करता है"] * 3 + ["How it works"], "en") and not nn.otro_idioma(["How the bridge was built and why", "The story of the ship"], "en")
for s_ in json.loads((nn.AQUI / "semillas.json").read_text(encoding="utf-8")):
    assert s_["cat"] in nn.DINERO and s_["en"] and s_["es"], s_
for k_ in nn.DINERO:
    assert k_[0] == "_" or set(nn.FORMATOS[k_]) == {"ia", "tipo", "como", "evita"} and nn.FORMATOS[k_]["ia"] in ("alta", "media", "baja"), k_
assert nn.formato({"nicho": "x", "cat": "ciencia", "formato": None})["ia"] == "alta"
assert len(nn.MOLDES) == len(set(nn.MOLDES)) > 90 and all(m.strip() == m and m for m in nn.MOLDES)
print("PRUEBAS: OK")
