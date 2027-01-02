#!/usr/bin/env python3
"""Robot de datos oficiales (gratis, sin claves). Lo ejecuta el workflow «datos.yml» en GitHub Actions (desde aquí la red
no llega a esas webs) y deja el resultado como artifact; `maquinas/datos.py` lo baja a datos/ (fuera de git).

  carburantes_es.csv   media nacional del día: gasolina 95, 98, diésel y GLP (Ministerio, geoportal de carburantes)
  carburantes_prov.csv medias por provincia del día (para mapas)
  brent.csv            Brent diario en $/barril (FRED, Reserva Federal de St. Louis; datos de la EIA)
  pvpc.csv             luz PVPC, media diaria en €/MWh, últimos 60 días (Red Eléctrica, REData)
  boletin_ue_es.csv    precio semanal en España con y sin impuestos desde 2005 (Weekly Oil Bulletin, Comisión Europea)
  fuentes.json         de dónde sale cada archivo y cuándo se bajó

Uso: python maquinas/robot_datos.py <carpeta_salida>"""
import csv
import datetime as dt
import io
import json
import sys
import urllib.request
from pathlib import Path

D = Path(sys.argv[1] if len(sys.argv) > 1 else "datos")
D.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "maquinas-datos/1.0"}
HOY = dt.date.today()
FUENTES = {}


def bajar(url, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def num(s):
    try:
        return float(str(s).replace(",", "."))
    except ValueError:
        return None


def anotar(archivo, fuente, url):
    FUENTES[archivo] = {"fuente": fuente, "url": url, "descargado": HOY.isoformat()}


def carburantes():
    url = "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/"
    j = json.loads(bajar(url, 240))
    campos = {"gasolina95": "Precio Gasolina 95 E5", "gasolina98": "Precio Gasolina 98 E5", "diesel": "Precio Gasoleo A",
              "glp": "Precio Gases licuados del petróleo"}
    tot = {k: [] for k in campos}
    prov: dict = {}
    for e in j["ListaEESSPrecio"]:
        p = e.get("Provincia", "").strip().title()
        for k, c in campos.items():
            v = num(e.get(c, ""))
            if v:
                tot[k].append(v)
                prov.setdefault(p, {x: [] for x in campos})[k].append(v)
    fecha = j.get("Fecha", HOY.isoformat())
    fila = {"fecha": fecha, **{k: round(sum(v) / len(v), 4) if v else "" for k, v in tot.items()}, "estaciones": len(j["ListaEESSPrecio"])}
    with (D / "carburantes_es.csv").open("w", newline="") as o:
        w = csv.DictWriter(o, fieldnames=list(fila))
        w.writeheader()
        w.writerow(fila)
    with (D / "carburantes_prov.csv").open("w", newline="") as o:
        w = csv.writer(o)
        w.writerow(["fecha", "provincia", *campos])
        for p, v in sorted(prov.items()):
            w.writerow([fecha, p, *[round(sum(x) / len(x), 4) if x else "" for x in v.values()]])
    anotar("carburantes_es.csv", "Ministerio para la Transición Ecológica y el Reto Demográfico: precios de carburantes en estaciones de servicio", url)
    anotar("carburantes_prov.csv", "Ministerio para la Transición Ecológica y el Reto Demográfico (medias por provincia)", url)
    print("carburantes", fila)


def brent():
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU"
    filas = list(csv.reader(io.StringIO(bajar(url).decode())))[1:]
    with (D / "brent.csv").open("w", newline="") as o:
        w = csv.writer(o)
        w.writerow(["fecha", "usd_barril"])
        w.writerows([r for r in filas if num(r[1]) is not None])
    anotar("brent.csv", "Brent Europa en $/barril (FRED, Reserva Federal de St. Louis; datos de la EIA de EE. UU.)", url)
    print("brent", filas[-1])


def pvpc():
    dias: dict = {}
    for k in range(2, 0, -1):                                   # dos tramos de 28 días, horario (el API no da «day» aquí)
        fin = HOY - dt.timedelta(days=28 * (k - 1))
        ini = fin - dt.timedelta(days=27)
        url = ("https://apidatos.ree.es/es/datos/mercados/precios-mercados-tiempo-real?"
               f"start_date={ini}T00:00&end_date={fin}T23:59&time_trunc=hour")
        j = json.loads(bajar(url))
        serie = next(x for x in j["included"] if "PVPC" in x["attributes"]["title"])
        for v in serie["attributes"]["values"]:
            dias.setdefault(v["datetime"][:10], []).append(v["value"])
    with (D / "pvpc.csv").open("w", newline="") as o:
        w = csv.writer(o)
        w.writerow(["fecha", "eur_mwh"])
        w.writerows([(f, round(sum(v) / len(v), 2)) for f, v in sorted(dias.items())])
    anotar("pvpc.csv", "Red Eléctrica de España, REData: precio PVPC medio diario (€/MWh)", url)
    print("pvpc ok")


def boletin_ue():
    url = ("https://energy.ec.europa.eu/document/download/906e60ca-8b6a-44e7-8589-652854d2fd3f_en"
           "?filename=Weekly_Oil_Bulletin_Prices_History_maticni_4web.xlsx")
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(bajar(url, 300)), read_only=True, data_only=True)
    print("hojas:", wb.sheetnames)
    out = []
    for hoja in [h for h in wb.sheetnames if h.lower().startswith("prices")]:
        impuestos = "sin" if ("wo" in hoja.lower() or "without" in hoja.lower()) else "con"
        cab = None
        for r in wb[hoja].iter_rows(values_only=True):
            if r and not isinstance(r[0], (dt.date, dt.datetime)) and any(isinstance(x, str) and x.startswith("ES_price") for x in r):
                cab = list(r)
                continue
            if cab and r and isinstance(r[0], (dt.date, dt.datetime)):
                d_ = dict(zip(cab, r))
                g = next((v for k, v in d_.items() if isinstance(k, str) and k.startswith("ES_") and "95" in k), "")
                di = next((v for k, v in d_.items() if isinstance(k, str) and k.startswith("ES_") and "diesel" in k.lower()), "")
                f = r[0].date() if isinstance(r[0], dt.datetime) else r[0]
                out.append({"fecha": f.isoformat(), "impuestos": impuestos, "gasolina95_eur_1000l": g, "diesel_eur_1000l": di})
    with (D / "boletin_ue_es.csv").open("w", newline="") as o:
        w = csv.DictWriter(o, fieldnames=["fecha", "impuestos", "gasolina95_eur_1000l", "diesel_eur_1000l"])
        w.writeheader()
        w.writerows(out)
    anotar("boletin_ue_es.csv", "Comisión Europea, Weekly Oil Bulletin: España, €/1000 litros", url)
    print("boletin", len(out))


if __name__ == "__main__":
    fallos = []
    for f in (carburantes, brent, pvpc, boletin_ue):
        try:
            f()
        except Exception as e:  # noqa: BLE001
            fallos.append(f"{f.__name__}: {e}")
            print("FALLO", f.__name__, e)
    FUENTES["_fallos"] = fallos
    (D / "fuentes.json").write_text(json.dumps(FUENTES, indent=1, ensure_ascii=False))
