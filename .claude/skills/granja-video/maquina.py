#!/usr/bin/env python3
"""¿Qué puede hacer esta máquina? Mídelo antes de prometer nada: python maquina.py"""
import importlib.util
import os
import shutil
import subprocess
from pathlib import Path


def memoria() -> float:
    gb = [int(x.split()[1]) / 2**20 for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemTotal")][0]
    for f in (Path("/sys/fs/cgroup/memory.max"), *Path("/sys/fs/cgroup/memory").glob("**/memory.limit_in_bytes")):
        try:
            v = f.read_text().strip()
            if v.isdigit() and 2**28 < int(v) < 2**50:
                gb = min(gb, int(v) / 2**30)
        except OSError:
            pass
    return gb


def main():
    n, gb, disco = len(os.sched_getaffinity(0)), memoria(), shutil.disk_usage(Path.cwd()).free / 2**30
    gpu = bool(shutil.which("nvidia-smi")) and subprocess.run(["nvidia-smi"], capture_output=True).returncode == 0
    faltan = [m for m, i in (("bpy", "bpy"), ("numba", "numba"), ("opencv-python-headless", "cv2"), ("OpenEXR", "OpenEXR"), ("scipy", "scipy"), ("playwright", "playwright"), ("pyoidn", "pyoidn")) if not importlib.util.find_spec(i)]
    hevc = shutil.which("ffmpeg") and "libx265" in subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    print(f"Núcleos {n} · memoria {gb:.0f} GB · disco libre {disco:.0f} GB · GPU {'sí' if gpu else 'no'}")
    print("Falta instalar: " + ", ".join(faltan) if faltan else "Piezas: todas")
    print("FFmpeg con H.265: " + ("sí" if hevc else "NO: sin esto no hay montaje"))
    print("\nVeredicto")
    print("  Mapas, gráficos, fotos y clips: " + ("sí" if hevc and gb >= 3 else "no"))
    print("  Blender sencillo:               " + ("sí" if hevc and gb >= 7 and "bpy" not in faltan else "instala bpy y repite" if gb >= 7 else "no, falta memoria"))
    print("  Ciudades enormes:               " + ("sí" if gb >= 13 and disco >= 25 and "bpy" not in faltan else "no: hace falta 14 GB de memoria, 25 GB de disco y bpy. Hazlo en Claude Code"))
    print("\nEsto no mide cuánto aguanta encendida. Para tiradas de horas, prueba primero 10 minutos y comprueba que sigue.")


if __name__ == "__main__":
    main()
