"""Pruebas rápidas, sin descargar modelos: python pruebas/prueba.py"""
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI.parent))
from texto import diccionario, frases, hablar  # noqa: E402
from voz import errores, hms, leer, recorta, subtitulos  # noqa: E402

D = diccionario()
CASOS = {"Cuesta 50€ y 1,99 € más.": "Cuesta cincuenta euros y un euro con noventa y nueve más.",
         "Quemó $400M, un 37,5 % más.": "Quemó cuatrocientos millones de dólares, un treinta y siete coma cinco por ciento más.",
         "Eran 21 días, 21 personas y 200 mujeres.": "Eran veintiún días, veintiuna personas y doscientas mujeres.",
         "En el siglo XV, a 300 km/h.": "En el siglo quince, a trescientos kilómetros por hora.",
         "La 3ª vez": "La tercera vez", "Valía 0,05 €.": "Valía cinco céntimos.", "EE. UU. gastó 7.000": "Estados Unidos gastó siete mil"}
mal = [(k, hablar(k, "es", D), v) for k, v in CASOS.items() if hablar(k, "es", D) != v]
assert not mal, mal
assert hablar("It cost $400M in 2023.", "en") == "It cost four hundred million dollars in twenty twenty-three."
assert hablar("$400 million, $1.5 billion", "en") == "four hundred million dollars, one point five billion dollars"
assert hablar("Perdió 300 millones € y 1.200 personas.") == "Perdió trescientos millones de euros y mil doscientas personas."
assert all(len(f) <= 220 for f in frases("palabra, " * 200)), "trozo demasiado largo"
assert errores("Quedaban siete mil, y más de ochenta mil.", "Quedaban 7000 y más de 80 .000.", "es")[0] == 0
assert errores("Nadie envió ayuda a tiempo", "Nadie envió ayuda a ayuda a tiempo", "es")[0] >= 6, "no caza repeticiones"
assert errores("Nadie envió ayuda a tiempo", "Nadie envió a tiempo", "es")[0] >= 4, "no caza palabras comidas"
g = leer(AQUI / "prueba.txt", "x", "es", D)
assert any(f["pausa"] == 1 for f in g) and {f["tono"] for f in g} == {"normal", "enfadado", "triste_suave"}
t = np.sin(np.arange(24000) * .05) * .3
assert abs(len(recorta(np.concatenate([np.zeros(24000), t, np.zeros(24000)]), 24000)) / 24000 - 1.1) < .1
s = subtitulos({"ver": "Hoy la muralla mide 5,7 km, y visitarla cuesta 10 € a cada persona"}, {"palabras": [("hoy", 0, 1), ("persona", 4, 5)], "dur": 5}, 0)
assert all(a < b for a, b, _ in s) and all(x[1] <= y[0] + 1e-6 for x, y in zip(s, s[1:])) and " ".join(x[2] for x in s).startswith("Hoy la")
assert hms(3661.5) == "01:01:01,500"
print("PRUEBAS: OK")
