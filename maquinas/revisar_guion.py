#!/usr/bin/env python3
"""Revisa un guion de tema ANTES de gastar render: duración, gancho, bucles abiertos, visuales que existen, fuentes, textos.
Uso: python maquinas/revisar_guion.py canal_coches/temas/<id>.json      (sale con 1 si hay fallos)

Reglas (CLAUDE.md §3 y reglas de NACHO):
  · largo de 7 a 12 min (estimado por palabras a la velocidad de la voz)
  · gancho: la primera escena dura ≤ 15 s y termina en pregunta o promesa
  · bucle abierto cada 90-120 s: escena con  "bucle_abierto": true  (frase que promete algo que llega después)
  · cada visual existe en el CANAL de su máquina; cambio de visual al menos cada ~12 s de voz
  · cifras en el texto → el tema trae "fuentes"; tarjetas y gráficas con "fuente"
  · sin emojis, URLs, comillas tipográficas raras, ni $ y € mezclados
  · veredicto: la última o penúltima escena tiene  "veredicto": true
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

PAL_S = 2.55                                  # palabras por segundo de Álvaro a +0 % (medido con los tiempos reales de edge-tts)


def _canal(tema_path: Path):
    maq = tema_path.resolve().parent.parent / "maquina.py"
    if not maq.exists():
        maq = tema_path.resolve().parent.parent / "maquina_v2.py"
    sys.path.insert(0, str(maq.parent.parent / "maquinas"))
    spec = importlib.util.spec_from_file_location("maq", maq)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.CANAL


def revisar(ruta):
    ruta = Path(ruta)
    t = json.loads(ruta.read_text())
    canal = _canal(ruta)
    vis = canal["visuales"]
    rate = int(re.sub(r"[^\d-]", "", t.get("rate", "+0%")) or 0)
    vel = PAL_S * (1 + rate / 100)
    fallos, avisos = [], []
    t0, ultimo_bucle, dur = 0.0, 0.0, []
    for i, e in enumerate(t["escenas"]):
        txt = e.get("texto", "")
        d = len(txt.split()) / vel + .35
        dur.append(d)
        if e.get("visual") not in vis:
            fallos.append(f"{e.get('id')}: visual «{e.get('visual')}» no existe (hay: {', '.join(sorted(vis))})")
        if d > 14 and vis.get(e.get("visual"), {}).get("tipo") != "bucle":
            avisos.append(f"{e.get('id')}: {d:.0f} s de voz sobre el mismo plano; parte la escena o cambia de visual cada ~6-12 s")
        if re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", txt):
            fallos.append(f"{e.get('id')}: lleva emojis")
        if re.search(r"https?://|www\.", txt):
            fallos.append(f"{e.get('id')}: lleva una URL en la voz")
        if re.search(r"\d", txt) and not t.get("fuentes"):
            fallos.append(f"{e.get('id')}: hay cifras y el tema no trae «fuentes»")
        datos = e.get("datos") or {}
        if vis.get(e.get("visual"), {}).get("tipo") == "web" and (datos.get("y") or datos.get("lineas") or datos.get("filas")) and not datos.get("fuente"):
            fallos.append(f"{e.get('id')}: tarjeta o gráfica sin «fuente»")
        if e.get("bucle_abierto"):
            ultimo_bucle = t0
        elif t0 - ultimo_bucle > 125 and i < len(t["escenas"]) - 2:
            avisos.append(f"{e.get('id')} (min {t0 / 60:.1f}): más de 2 min sin bucle abierto; promete algo que llegue después")
            ultimo_bucle = t0
        t0 += d
    total = sum(dur)
    todo = json.dumps(t, ensure_ascii=False)
    if "$" in todo and "€" in todo:
        fallos.append("mezcla $ y €")
    if dur and dur[0] > 15:
        fallos.append(f"gancho de {dur[0]:.0f} s: la primera escena debe durar 15 s o menos")
    if t["escenas"] and not re.search(r"[?¿]|mira|verás|te enseño|descubre", t["escenas"][0].get("texto", ""), re.I):
        avisos.append("el gancho no plantea pregunta ni promesa")
    if not any(e.get("veredicto") for e in t["escenas"][-2:]):
        avisos.append("falta el veredicto al final (marca la escena con \"veredicto\": true)")
    largo = t.get("formato", "largo") == "largo" and not t["id"].endswith("_prueba")
    if largo and not (7 * 60 <= total <= 12 * 60):
        fallos.append(f"duración estimada {total / 60:.1f} min: un largo debe ir de 7 a 12 min")
    print(f"{t['id']}: {len(t['escenas'])} escenas, ~{total / 60:.1f} min de voz")
    for a in avisos:
        print("  · aviso:", a)
    for f in fallos:
        print("  ✗", f)
    print("GUION: OK" if not fallos else "GUION: FALLO")
    return not fallos


if __name__ == "__main__":
    sys.exit(0 if revisar(sys.argv[1]) else 1)
