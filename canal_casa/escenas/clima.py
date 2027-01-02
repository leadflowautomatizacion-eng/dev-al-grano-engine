"""Frío, calor y humedad en una habitación cortada: muro de fachada en sección con flechas de calor, termómetro y manchas.
Planos (usa los que pida el guion): clima_frio (el calor se escapa), clima_calor (entra el sol), clima_humedad (puentes
térmicos y moho en las esquinas), clima_aislado (el mismo muro con 8 cm de aislante: las flechas rebotan)."""
import math
from pathlib import Path
exec(Path(__file__).with_name("_comun.py").read_text())
from piezas import *
import piezas
import biblioteca as B
T = tiempos()
PLANOS = [p for p in ("clima_frio", "clima_calor", "clima_humedad", "clima_aislado") if p in T]
total = max([T[p + "_inicio"] + T[p] - 1 for p in PLANOS] or [120])
S = escena_base(total, muestras=28)
piezas.S = S
atardecer(fuerza_sol=2.6, elev=18, azim=-60)
caja(-14, -8, -.3, 10, 12, -.06, mat("exterior", "#7b7466", ruido=.3, escala_ruido=8), "suelo_exterior")
h = B.habitacion(0, 0, 0, ancho=4.2, fondo=3.6, alto=2.6, suelo="parquet", abierta="-X")
B.cama(2.6, 2.3); B.mesa(1.6, .9); B.silla(1.6, .5); B.radiador(.15, 1.9)


def grupo(nombre, dentro):
    """crea lo que haga `dentro()` y lo deja visible solo en los planos indicados"""
    antes = set(bpy.data.objects)
    dentro()
    nuevos = [o for o in bpy.data.objects if o not in antes]
    return nuevos


def solo_en(objs, planos):
    for o in objs:
        for p in PLANOS:
            a, b = T[p + "_inicio"], T[p + "_inicio"] + T[p] - 1
            ver = p in planos
            for f in (a, b):
                o.hide_render = not ver
                o.keyframe_insert("hide_render", frame=f)
                o.hide_viewport = not ver
                o.keyframe_insert("hide_viewport", frame=f)


sin = grupo("muro", lambda: B.muro_capuchina(-.35, 0, 3.6, 0, 2.6, aislante_cm=0))
con = grupo("muro_aislado", lambda: B.muro_capuchina(-.43, 0, 3.6, 0, 2.6, aislante_cm=8, camara_cm=8))
solo_en(sin, [p for p in PLANOS if p != "clima_aislado"])
solo_en(con, ["clima_aislado"])

alturas = (.55, 1.25, 1.95)
frio = grupo("frio", lambda: ([B.flecha((1.1, 1.2 + .5 * i, z), (-1.6, 1.2 + .5 * i, z), "calor", r=.045) for i, z in enumerate(alturas)],
                             B.termometro(1.2, .35, 1.0, nivel=.28, tipo="frio"),
                             B.etiqueta("15 °C", 1.2, .3, 1.85, tam=.22)))
calor = grupo("calor", lambda: ([B.flecha((-2.6, 1.0 + .6 * i, z + .4), (.9, 1.0 + .6 * i, z), "calor", r=.045) for i, z in enumerate(alturas)],
                               B.termometro(1.2, .35, 1.0, nivel=.9, tipo="calor"),
                               B.etiqueta("31 °C", 1.2, .3, 1.85, tam=.22)))
hum = grupo("humedad", lambda: (B.mancha_humedad(-.099, 3.3, .3, r=.35, lado=1, semilla=2),
                               B.mancha_humedad(-.099, 3.3, 2.35, r=.3, lado=1, semilla=5),
                               B.mancha_humedad(-.099, .5, 2.4, r=.25, lado=1, semilla=8),
                               [B.flecha((-1.4, 3.3, z), (-.15, 3.3, z), "frio", r=.03) for z in (.3, 2.35)]))
ais = grupo("aislado", lambda: ([B.flecha((1.1, 1.2 + .5 * i, z), (.05, 1.2 + .5 * i, z), "ok", r=.045) for i, z in enumerate(alturas)],
                               [B.flecha((-.05, 1.35 + .5 * i, z + .12), (.75, 1.35 + .5 * i, z + .12), "ok", r=.03) for i, z in enumerate(alturas)],
                               B.termometro(1.2, .35, 1.0, nivel=.6, tipo="ok"),
                               B.etiqueta("21 °C", 1.2, .3, 1.85, tam=.22)))
for objs, p in ((frio, "clima_frio"), (calor, "clima_calor"), (hum, "clima_humedad"), (ais, "clima_aislado")):
    solo_en(objs, [p])

c = camara(32)
rutas = {"clima_frio": [((1.6, -5.2, 2.6), (.2, 1.6, 1.2)), ((.2, -2.6, 1.6), (-.3, 1.6, 1.2))],
         "clima_calor": [((-3.5, -4.5, 2.2), (0, 1.6, 1.2)), ((-.6, -2.8, 1.5), (0, 1.6, 1.1))],
         "clima_humedad": [((2.4, -1.6, 1.9), (-.1, 3.2, 1.3)), ((1.5, .7, 1.5), (-.1, 3.3, 1.3))],
         "clima_aislado": [((.9, -2.2, 1.4), (-.35, 1.6, 1.2)), ((1.3, -4.6, 2.3), (.2, 1.6, 1.2))]}
claves = []
for p in PLANOS:
    a, b = T[p + "_inicio"], T[p + "_inicio"] + T[p] - 1
    claves += [(a, *rutas[p][0]), (b, *rutas[p][1])]
vuelo(c, claves)
ad = c.animation_data.action                                  # cortes secos entre planos (nada de barrido de cámara)
try:
    curvas = ad.fcurves
except AttributeError:
    curvas = [fc for ly in ad.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]
for fc in curvas:
    for k, kp in enumerate(fc.keyframe_points):
        if k % 2 == 1:
            kp.interpolation = "CONSTANT"
