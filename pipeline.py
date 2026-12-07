#!/usr/bin/env python3
"""Dev Al Grano — pipeline completo con autocorrección y reintentos (sin intervención).

  voz + niveles  →  render 60 fps  →  QA  →  si falla y se puede arreglar: corrige y repite

Correcciones automáticas entre intentos:
  · Short fuera de 30–50 s      → ajusta la velocidad de la voz (de -10 % a +25 %).
  · Overflow / solapes en DOM   → subtítulos más cortos (menos palabras por línea).
  · Términos sin adaptar en voz → los añade a la fonética automática.
Al terminar con QA: OK y --guardar:
  · Los términos nuevos se guardan en diccionario_fonetico.json → "terminos_auto".
  · El guion se reescribe limpio (texto, claves, velocidad) en episodios/<id>.json.

Uso:
  python pipeline.py episodios/<id>.json [--guardar] [--intentos 3] [--tts-mock]
Exit 0 solo con QA: OK.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable


def run(cmd: list[str]) -> int:
    print("$ " + " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=ROOT)


def pct(v: str) -> int:
    m = re.match(r"([+-]?\d+)%", v or "+0%")
    return int(m.group(1)) if m else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episodio")
    ap.add_argument("--build", default="build")
    ap.add_argument("--intentos", type=int, default=3)
    ap.add_argument("--guardar", action="store_true", help="guarda términos aprendidos y guion corregido")
    ap.add_argument("--tts-mock", action="store_true")
    ap.add_argument("--workers", default="4")
    ap.add_argument("--solo-guardar", action="store_true", help="solo persiste lo aprendido de un build existente")
    args = ap.parse_args()

    ruta = Path(args.episodio)
    ep = json.loads(ruta.read_text(encoding="utf-8"))
    build = Path(args.build) / ep["id"]
    if args.solo_guardar:
        estado = json.loads((build / "pipeline.json").read_text(encoding="utf-8"))
        if not estado.get("ok"):
            return 1
        guardar(ruta, build, estado["autofix"], estado["velocidad"])
        return 0
    formato = ep.get("formato", "largo")
    velocidad = ep.get("velocidad", "+0%")
    max_pal = 5 if formato == "short" else 8
    historial = []

    for intento in range(1, args.intentos + 1):
        print(f"\n===== Intento {intento}/{args.intentos} · velocidad {velocidad} · {max_pal} palabras/subtítulo =====")
        gen = [PY, "generar_niveles_audio.py", str(ruta), "--build", args.build,
               "--velocidad", velocidad, "--max-palabras", str(max_pal)]
        if args.tts_mock:
            gen.append("--tts-mock")
        if run(gen) != 0:
            print("[pipeline] ERROR generando la voz (¿red o voz de edge-tts inválida?)")
            return 1

        # Short fuera de rango: corregir velocidad ANTES de gastar tiempo en el render
        tl = json.loads((build / "timeline.json").read_text(encoding="utf-8"))
        if formato == "short" and not 30 <= tl["duration"] <= 50 and intento < args.intentos:
            objetivo = 46.0 if tl["duration"] > 50 else 34.0
            nueva = max(-10, min(25, round((1 + pct(velocidad) / 100) * tl["duration"] / objetivo * 100 - 100)))
            if nueva != pct(velocidad):
                historial.append(f"duración {tl['duration']:.1f}s → velocidad {velocidad} → {nueva:+d}%")
                velocidad = f"{nueva:+d}%"
                print(f"[pipeline] {historial[-1]}")
                continue

        if run([PY, "render_video.py", str(ruta), "--build", args.build, "--workers", args.workers]) != 0:
            print("[pipeline] ERROR en el render")
            return 1
        qa = run([PY, "qa_check.py", str(ruta), "--build", args.build])
        rep = json.loads((build / "qa_report.json").read_text(encoding="utf-8"))
        if qa == 0:
            print(f"\n[pipeline] QA: OK en el intento {intento}")
            break

        fallos = " | ".join(rep["fallos"])
        arreglado = False
        if re.search(r"layout|overflow|solap|fuera de su zona|fuera del panel", fallos) and max_pal > 3:
            max_pal -= 1
            historial.append(f"layout → {max_pal} palabras por subtítulo")
            arreglado = True
        if "Short fuera de 30–50 s" in fallos:
            dur = tl["duration"]
            nueva = max(-10, min(25, round((1 + pct(velocidad) / 100) * dur / (46.0 if dur > 50 else 34.0) * 100 - 100)))
            if nueva != pct(velocidad):
                velocidad = f"{nueva:+d}%"
                historial.append(f"duración → velocidad {velocidad}")
                arreglado = True
        if not arreglado or intento == args.intentos:
            print(f"\n[pipeline] QA: FAIL sin corrección automática posible: {fallos}")
            if "Short fuera de 30–50 s" in fallos:
                print("[pipeline] El guion es demasiado largo/corto incluso ajustando la velocidad: "
                      "recorta o amplía escenas.")
            (build / "pipeline.json").write_text(json.dumps({"ok": False, "historial": historial, "fallos": rep["fallos"]},
                                                            ensure_ascii=False, indent=1), encoding="utf-8")
            return 1
        print(f"[pipeline] corrección: {historial[-1]}")
    else:
        return 1

    autofix = json.loads((build / "autofix.json").read_text(encoding="utf-8"))
    (build / "pipeline.json").write_text(json.dumps({"ok": True, "intentos": intento, "historial": historial,
                                                     "velocidad": velocidad, "autofix": autofix},
                                                    ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    if args.guardar:
        guardar(ruta, build, autofix, velocidad)
    return 0


def guardar(ruta: Path, build: Path, autofix: dict, velocidad: str) -> None:
    """Persiste lo aprendido: términos nuevos al diccionario y guion limpio."""
    dic_path = ROOT / "diccionario_fonetico.json"
    dic = json.loads(dic_path.read_text(encoding="utf-8"))
    auto = dic.setdefault("terminos_auto", {})
    nuevos = {k: v for k, v in autofix["fonetica_auto"].items() if k not in dic["terminos"] and k not in auto}
    if nuevos:
        auto.update(nuevos)
        dic["terminos_auto"] = dict(sorted(auto.items(), key=lambda x: x[0].lower()))
        dic_path.write_text(json.dumps(dic, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[pipeline] diccionario: +{len(nuevos)} términos automáticos {list(nuevos)}")

    corregido = json.loads((build / "episodio_corregido.json").read_text(encoding="utf-8"))
    original = json.loads(ruta.read_text(encoding="utf-8"))
    # en el guion solo se guarda la fonética manual; la automática vive en el diccionario
    corregido["fonetica"] = original.get("fonetica") or {}
    corregido["velocidad"] = velocidad
    if corregido != original:
        ruta.write_text(json.dumps(corregido, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[pipeline] guion corregido guardado en {ruta}")


if __name__ == "__main__":
    sys.exit(main())
