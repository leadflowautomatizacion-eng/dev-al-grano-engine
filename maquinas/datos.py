"""Datos oficiales para gráficas: los pide a GitHub Actions (workflow «datos.yml»), los baja a datos/ y los prepara
para la tarjeta `grafica.html`. Uso:
  import datos; datos.actualizar()                          # lanza el robot y baja el artifact (unos 2 minutos)
  datos.serie("brent.csv", "usd_barril", desde="2020-01-01", cada=30)   # → {"x": [...], "y": [...]}
  datos.tarjeta_linea("Brent", "brent.csv", "usd_barril", "$/barril", desde="2019-01-01")  # → "datos" de una escena
"""
import csv
import json
import subprocess
import time
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
D = REPO / "datos"
GH = "leadflowautomatizacion-eng/dev-al-grano-engine"


def _sh(*a):
    return subprocess.run(a, check=True, capture_output=True, text=True).stdout


def actualizar(esperar_min=15):
    api = f"repos/{GH}/actions/workflows/datos.yml"
    antes = json.loads(_sh("gh", "api", f"{api}/runs?per_page=1"))["workflow_runs"]
    ultimo = antes[0]["id"] if antes else 0
    _sh("gh", "api", "-X", "POST", f"{api}/dispatches", "-f", "ref=main")
    for _ in range(esperar_min * 6):
        time.sleep(10)
        r = json.loads(_sh("gh", "api", f"{api}/runs?per_page=1"))["workflow_runs"]
        if r and r[0]["id"] != ultimo and r[0]["status"] == "completed":
            art = json.loads(_sh("gh", "api", f"repos/{GH}/actions/runs/{r[0]['id']}/artifacts"))["artifacts"][0]["id"]
            D.mkdir(exist_ok=True)
            z = D / "d.zip"
            z.write_bytes(subprocess.run(["gh", "api", f"repos/{GH}/actions/artifacts/{art}/zip"], check=True, capture_output=True).stdout)
            zipfile.ZipFile(z).extractall(D)
            z.unlink()
            return json.loads((D / "fuentes.json").read_text())
    raise SystemExit("el robot de datos no terminó")


def fuente(archivo):
    f = json.loads((D / "fuentes.json").read_text())
    return f.get(archivo, {}).get("fuente", archivo)


def serie(archivo, columna, desde=None, hasta=None, cada=1, filtro=None):
    xs, ys = [], []
    for r in sorted(csv.DictReader((D / archivo).open()), key=lambda r: r["fecha"]):
        if filtro and any(r.get(k) != v for k, v in filtro.items()):
            continue
        if (desde and r["fecha"] < desde) or (hasta and r["fecha"] > hasta):
            continue
        try:
            y = float(str(r[columna]).replace(",", "."))
        except ValueError:
            continue
        xs.append(r["fecha"])
        ys.append(y)
    return {"x": xs[::cada] + ([xs[-1]] if xs and (len(xs) - 1) % cada else []), "y": ys[::cada] + ([ys[-1]] if ys and (len(ys) - 1) % cada else [])}


def tarjeta_linea(titulo, archivo, columna, unidad, desde=None, hasta=None, cada=7, escala=1.0, decimales=2, filtro=None, acento="#38bdf8", fuente_txt=None):
    s = serie(archivo, columna, desde, hasta, cada, filtro)
    s["y"] = [round(v * escala, decimales) for v in s["y"]]
    return {"titulo": titulo, "tipo": "linea", "x": s["x"], "y": s["y"], "unidad": unidad, "decimales": decimales,
            "fuente": fuente_txt or fuente(archivo), "acento": acento}


def tarjeta_barras(titulo, etiquetas, valores, unidad, fuente_txt, decimales=1, acento="#38bdf8"):
    """barras que crecen una a una (comparativas: gasolina vs diésel vs luz por 100 km, provincias, años…)"""
    return {"titulo": titulo, "tipo": "barras", "x": etiquetas, "y": valores, "unidad": unidad, "decimales": decimales,
            "fuente": fuente_txt, "acento": acento, "cero": True}
