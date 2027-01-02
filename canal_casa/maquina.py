#!/usr/bin/env python3
"""Máquina del canal «Tu casa en España, explicada» sobre el núcleo común (maquinas/nucleo.py).
Uso: python canal_casa/maquina.py canal_casa/temas/<id>.json [--solo-montaje]"""
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ.parent / "maquinas"))
import nucleo  # noqa: E402


def ondas(c, u, dur, l):
    """ondas de sonido que cruzan por la caja del enchufe (azul) y se frenan en el ladrillo (naranja)"""
    P = nucleo._pintura
    cx, cy = 300, 560
    for k in range(8):
        r = u * 380 - k * 115
        if r <= 0:
            continue
        a = max(0.0, 1 - r / 1500)
        for ang in range(-62, 63, 3):
            x0 = cx + r * math.cos(math.radians(ang))
            y0 = cy + r * math.sin(math.radians(ang))
            paso = abs(y0 - cy) < 95
            if x0 > 820 and not paso:
                continue
            c.drawCircle(x0, y0, 5 if paso else 3.5, P("#5fd1ff" if paso else "#ffb45a", 220 * a * (1 if paso else .55), blur=2))


CANAL = {
    "raiz": RAIZ,
    "color": "#38bdf8",
    "color_miniatura": "#ffd400",
    "ambiente": "interior",
    "musica": {"tono": "re", "tempo": 84, "animo": "intriga"},
    "visuales": {
        "grafica": {"archivo": "../maquinas/web/grafica.html", "tipo": "web"},
        "fachada": {"archivo": "escenas/edificio.py", "plano": "fachada", "tipo": "actions"},
        "seccion": {"archivo": "escenas/seccion.py", "plano": "seccion", "tipo": "actions"},
        "enchufe": {"archivo": "escenas/tabique.py", "plano": "enchufe", "tipo": "actions"},
        "ondas": {"archivo": "escenas/tabique.py", "plano": "ondas", "tipo": "actions"},
        "cifra": {"archivo": "escenas/cifra.html", "tipo": "web"},
        "epocas": {"archivo": "escenas/epocas.py", "plano": "epocas", "tipo": "actions"},
        "obra_general": {"archivo": "escenas/obra.py", "plano": "obra_general", "tipo": "bucle", "bucle": 120},
        "obra_grua": {"archivo": "escenas/obra.py", "plano": "obra_grua", "tipo": "bucle", "bucle": 120},
        "obra_excavadora": {"archivo": "escenas/obra.py", "plano": "obra_excavadora", "tipo": "bucle", "bucle": 120},
        "nueva_general": {"archivo": "escenas/obra_nueva.py", "plano": "nueva_general", "tipo": "bucle", "bucle": 120},
        "nueva_tejado": {"archivo": "escenas/obra_nueva.py", "plano": "nueva_tejado", "tipo": "bucle", "bucle": 120},
        "nueva_terraza": {"archivo": "escenas/obra_nueva.py", "plano": "nueva_terraza", "tipo": "bucle", "bucle": 120},
        "nueva_jardin": {"archivo": "escenas/obra_nueva.py", "plano": "nueva_jardin", "tipo": "bucle", "bucle": 120},
        "eq_fachada": {"archivo": "escenas/equipamiento.py", "plano": "eq_fachada", "tipo": "bucle", "bucle": 120},
        "eq_toldo": {"archivo": "escenas/equipamiento.py", "plano": "eq_toldo", "tipo": "bucle", "bucle": 120},
        "eq_ventana": {"archivo": "escenas/equipamiento.py", "plano": "eq_ventana", "tipo": "bucle", "bucle": 120},
        "eq_canalon": {"archivo": "escenas/equipamiento.py", "plano": "eq_canalon", "tipo": "bucle", "bucle": 120},
        "eq_garaje": {"archivo": "escenas/equipamiento.py", "plano": "eq_garaje", "tipo": "bucle", "bucle": 120},
        "eq_salon": {"archivo": "escenas/equipamiento.py", "plano": "eq_salon", "tipo": "bucle", "bucle": 120},
        "eq_chimenea": {"archivo": "escenas/equipamiento.py", "plano": "eq_chimenea", "tipo": "bucle", "bucle": 120},
        "eq_caldera": {"archivo": "escenas/equipamiento.py", "plano": "eq_caldera", "tipo": "bucle", "bucle": 120},
        "eq_estufa": {"archivo": "escenas/equipamiento.py", "plano": "eq_estufa", "tipo": "bucle", "bucle": 120},
        "eq_brasero": {"archivo": "escenas/equipamiento.py", "plano": "eq_brasero", "tipo": "bucle", "bucle": 120},
        "tabla": {"archivo": "../maquinas/web/tabla.html", "tipo": "web"},
        "clima_frio": {"archivo": "escenas/clima.py", "plano": "clima_frio", "tipo": "actions"},
        "clima_calor": {"archivo": "escenas/clima.py", "plano": "clima_calor", "tipo": "actions"},
        "clima_humedad": {"archivo": "escenas/clima.py", "plano": "clima_humedad", "tipo": "actions"},
        "clima_aislado": {"archivo": "escenas/clima.py", "plano": "clima_aislado", "tipo": "actions"},
    },
    "efectos": {"ondas": ondas},
}

if __name__ == "__main__":
    sys.exit(0 if nucleo.ejecutar(CANAL) else 1)
