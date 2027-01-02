"""Ayudas de las escenas de coches: tiempos del plano, plano pedido y anclas de etiquetas."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def tiempos():
    f = os.environ.get("CASA_TIEMPOS")
    return json.loads(Path(f).read_text()) if f and Path(f).exists() else {}


def plano(defecto):
    return os.environ.get("PLANO", defecto)


def guardar_anclas(puntos, f0, f1, prefijo=""):
    d = os.environ.get("MAQ_PRODUCCION")
    if not d:
        return
    import mecanica
    mecanica.anclas({prefijo + k: v for k, v in puntos.items()}, Path(d) / "anclas.json", f0, f1)


def creditos():
    d = os.environ.get("MAQ_PRODUCCION")
    if d:
        import recursos
        recursos.creditos(Path(d) / "creditos.json")
