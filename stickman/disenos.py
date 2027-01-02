"""Los 6 personajes candidatos (Leo y Vera en cada uno)."""
from plano import Diseno

LEO = dict(ropa="#2F8089", ropa2="#1D5960", prenda="chaqueta", pelo="despeinado", extras=("tubo", "cicatriz", "arnes"))
VERA = dict(ropa="#9AA6B2", ropa2="#6C7783", prenda="anorak", pelo="coleta", extras=("mochila",), escala=.72)

CANDIDATOS = {
    "1_carbon": ("Carbón", "Cabeza negra y ojos grandes color crema: lo más cercano a tu vídeo de referencia.",
                 dict(cabeza="carbon", piel="#15131a", ojo="#FFE9C2")),
    "2_pompa": ("Pompa", "Cabeza de burbuja de cristal con los ojos flotando dentro: el aire hecho personaje.",
                dict(cabeza="pompa")),
    "3_farol": ("Farol", "La cabeza da luz como un farolillo: ilumina la escena en un mundo oscuro.",
                dict(cabeza="farol")),
    "4_saco": ("Saco", "Cabeza y cuerpo en una sola pieza, piernas cortas: el más tierno y reconocible.",
               dict(cabeza="saco", piel="#1d1b24", ojo="#FFE9C2", manga=24, pierna=16)),
    "5_espiga": ("Espiga", "Alto y estilizado, cabeza pequeña y cejas muy expresivas: más dramático y adulto.",
                 dict(cabeza="espiga", piel="#2a2431", ojo="#FFE9C2", manga=22, pierna=14)),
    "6_taco": ("Taco", "Cabeza cuadrada redondeada color hueso con contorno de color: silueta única.",
               dict(cabeza="taco", piel="#F3E4CF", ojo="#2a1d18", pupila="#F3E4CF")),
}


def leo(clave):
    nombre, _, base = CANDIDATOS[clave]
    return Diseno(nombre="leo", **{**LEO, **base})


def vera(clave):
    nombre, _, base = CANDIDATOS[clave]
    b = dict(base)
    b.pop("manga", None)
    b.pop("pierna", None)
    return Diseno(nombre="vera", **{**VERA, **b}, manga=20 if base.get("cabeza") != "espiga" else 17,
                  pierna=13 if base.get("cabeza") != "espiga" else 11)
