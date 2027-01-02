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
        "grafica": {"archivo": "../maquinas/web/grafica.html", "tipo": "web"},
        "palanca": {"archivo": "escenas/palanca.py", "plano": "palanca", "tipo": "actions"},
        "intro_coche": {"archivo": "escenas/intro_coche.py", "plano": "intro_coche", "tipo": "actions"},
        "conv_general": {"archivo": "escenas/convertidor.py", "plano": "conv_general", "tipo": "bucle", "bucle": 60},
        "conv_aceite": {"archivo": "escenas/convertidor.py", "plano": "conv_aceite", "tipo": "bucle", "bucle": 60},
        "embragues": {"archivo": "escenas/embragues.py", "plano": "embragues", "tipo": "bucle", "bucle": 60},
        "tarjeta": {"archivo": "escenas/tarjeta.html", "tipo": "web"},
        "motor_general": {"archivo": "escenas/motor.py", "plano": "motor_general", "tipo": "bucle", "bucle": 60},
        "motor_piston": {"archivo": "escenas/motor.py", "plano": "motor_piston", "tipo": "bucle", "bucle": 60},
        "freno_frio": {"archivo": "escenas/freno.py", "plano": "freno_frio", "tipo": "bucle", "bucle": 60},
        "freno_caliente": {"archivo": "escenas/freno.py", "plano": "freno_caliente", "tipo": "bucle", "bucle": 60},
        "manual_engranajes": {"archivo": "escenas/caja_manual.py", "plano": "manual_engranajes", "tipo": "bucle", "bucle": 60},
        "ev_general": {"archivo": "escenas/electrico.py", "plano": "ev_general", "tipo": "bucle", "bucle": 60},
        "ev_motor": {"archivo": "escenas/electrico.py", "plano": "ev_motor", "tipo": "bucle", "bucle": 60},
        "ev_frenada": {"archivo": "escenas/electrico.py", "plano": "ev_frenada", "tipo": "bucle", "bucle": 60},
        "manual_embrague": {"archivo": "escenas/caja_manual.py", "plano": "manual_embrague", "tipo": "bucle", "bucle": 60},
    },
}

if __name__ == "__main__":
    sys.exit(0 if nucleo.ejecutar(CANAL) else 1)
