"""Equipamiento de la casa. Fachada de una vivienda (canalón con agua, toldo que sale, ventanas de aluminio
correderas, rejas, garaje con puerta seccional que sube) y, aparte, un salón-cocina cortado con radiador, caldera,
chimenea, estufa de leña y mesa camilla con brasero. Bucle exacto de 120 fotogramas.
Planos: eq_fachada, eq_toldo, eq_ventana, eq_canalon, eq_garaje, eq_salon, eq_chimenea, eq_caldera, eq_estufa, eq_brasero."""
import os
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from piezas import *
import piezas
import equipamiento as E
P = os.environ.get("PLANO", "eq_fachada"); B = 120
S = escena_base(B, muestras=28)
piezas.S = S
atardecer(fuerza_sol=3.0, elev=30, azim=-40)
m = E.M()
fach = mat("eq_fachada", "#e8dcc6", rug=.85, ruido=.2, escala_ruido=8)
# ── fachada (y = 0, calle hacia -Y) ──
caja(-40, -40, -.2, 25, 40, 0, mat("eq_suelo", "#9a968d", rug=.95, ruido=.3), "suelo")
caja(-6, 0, 2.42, 6, 8, 6.2, fach, "casa")                      # la casa deja libre el hueco del garaje
caja(-2.28, 0, 0, 6, 8, 2.42, fach, "casa")
caja(-6, 0, 0, -5.32, 8, 2.42, fach, "casa")
caja(-6.3, -.5, 6.2, 6.3, 8.3, 6.4, mat("eq_teja", "#9c4a2d", rug=.8, ruido=.3), "alero")
E.canalon(-6.3, 6.3, -.3, 6.1, bajante_x=5.7, B=B)
E.garaje(-5.2, -2.4, 0, alto=2.3, B=B, coche=False)
E.ventana_aluminio(-1.2, .6, 0, .9, 2.1, B=B, abre=False, reja=True)
E.ventana_aluminio(1.6, 4.6, 0, 3.4, 5.4, B=B, abre=True)
E.ventana_aluminio(-4.6, -2.8, 0, 3.6, 5.0, B=B, abre=False, oscuro=True)
caja(1.2, -1.3, 3.2, 5.0, 0, 3.35, m["blanco"], "balcon")
for k in range(16):
    cilindro(1.25 + k * .25, -1.25, 3.85, .012, 1.0, m["hierro"], v=8)
caja(1.2, -1.32, 4.33, 5.0, -1.18, 4.37, m["hierro"], "barandilla")
E.toldo(1.2, 5.0, 0, 5.75, salida=1.8, B=B)
caja(.9, -.04, 0, 1.8 - .9, 0, 0, m["blanco"]) if False else None
# ── salón cortado (aparte, en x = 40) ──
X = 40
suelo_int = mat("eq_parquet", "#a57a52", rug=.5, ruido=.3, escala_ruido=30)
pared = mat("eq_pared", "#efe9df", rug=.9, ruido=.08)
caja(X - 5, 0, -.05, X + 5, 6, 0, suelo_int, "suelo_salon")
caja(X - 5, 6, 0, X + 5, 6.2, 2.7, pared, "pared_fondo")
caja(X - 5.2, 0, 0, X - 5, 6.2, 2.7, pared, "pared_izq")
caja(X + 5, 0, 0, X + 5.2, 6.2, 2.7, pared, "pared_der")
E.chimenea(X - 2.2, 6, B=B)
E.radiador(X + 1.2, 6, elementos=10)
E.caldera(X + 3.9, 6, B=B)
E.estufa(X + 4.2, 3.2 - .0, B=B, lado=1) if False else E.estufa(X + 2.0, 2.6, B=B)
E.mesa_camilla(X - 1.6, 2.6, B=B)
l = bpy.data.objects.new("relleno", bpy.data.lights.new("relleno", "AREA"))
l.data.energy, l.data.size = 250, 6
l.location, l.rotation_euler = (X, 1, 4), (0, 0, 0)
S.collection.objects.link(l)
lente = {"eq_fachada": 30, "eq_toldo": 35, "eq_ventana": 45, "eq_canalon": 22, "eq_garaje": 32, "eq_salon": 24,
         "eq_chimenea": 35, "eq_caldera": 40, "eq_estufa": 35, "eq_brasero": 35}[P]
c = camara(lente)
V = {"eq_fachada": ((7, -16, 4.5), (0, 0, 3.0)), "eq_toldo": ((7.5, -6.5, 3.6), (3, -1, 4.6)),
     "eq_ventana": ((3.1, -3.2, 4.4), (3.1, 0, 4.4)), "eq_canalon": ((8.6, -5.2, 1.5), (5.6, -.3, 2.4)),
     "eq_garaje": ((-1.0, -8.5, 2.2), (-3.8, 1, 1.2)), "eq_salon": ((X + .5, -4.8, 2.4), (X, 4, 1.0)),
     "eq_chimenea": ((X - 1.2, 2.3, 1.3), (X - 2.2, 5.6, .6)), "eq_caldera": ((X + 3.2, 4.3, 1.6), (X + 3.9, 5.8, 1.45)),
     "eq_estufa": ((X + 3.3, .4, 1.3), (X + 2.0, 2.2, .6)), "eq_brasero": ((X - .6, .6, .55), (X - 1.6, 2.6, .3))}[P]
mirar(c, *V)
