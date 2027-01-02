#!/usr/bin/env python3
"""Máquina del canal de coches («por dentro en 3D»). Uso: python canal_coches/maquina.py canal_coches/temas/<id>.json [--solo-montaje]"""
import sys
from pathlib import Path
RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ.parent / "maquinas"))
import nucleo  # noqa: E402

CANAL = {
    "raiz": RAIZ,
    "color": "#ff5a4f",
    "color_miniatura": "#ffd400",
    "ambiente": "taller",
    "musica": {"tono": "mi", "tempo": 96, "animo": "tecnico"},
    "visuales": {
        "palanca": {"archivo": "escenas/palanca.py", "plano": "palanca", "tipo": "vuelo"},
        "conv_general": {"archivo": "escenas/convertidor.py", "plano": "conv_general", "tipo": "bucle", "bucle": 60},
        "conv_aceite": {"archivo": "escenas/convertidor.py", "plano": "conv_aceite", "tipo": "bucle", "bucle": 60},
        "embragues": {"archivo": "escenas/embragues.py", "plano": "embragues", "tipo": "bucle", "bucle": 60},
        "tarjeta": {"archivo": "escenas/tarjeta.html", "tipo": "web"},
    },
}

if __name__ == "__main__":
    sys.exit(0 if nucleo.ejecutar(CANAL) else 1)
