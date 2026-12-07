#!/usr/bin/env python3
"""Arreglos SEGUROS de un MP4 terminado: no tocan el diseño, la voz ni la duración.

  · Vídeo a 60 fps (duplicando fotogramas, sin inventar imagen) y H.264 yuv420p bt709.
  · Audio a 48 kHz estéreo, volumen normalizado a -14 LUFS (estándar de YouTube), sin saturar.
  · faststart para que YouTube lo procese antes.

Uso:
  python3 arreglos_seguros.py entrada.mp4 [salida.mp4] [--fps 60] [--lufs -14]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entrada")
    ap.add_argument("salida", nargs="?")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--lufs", type=float, default=-14.0)
    a = ap.parse_args()
    src = Path(a.entrada)
    dst = Path(a.salida) if a.salida else src.with_name(src.stem + "_arreglado.mp4")
    tiene_audio = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                                  "stream=index", "-of", "csv=p=0", str(src)],
                                 capture_output=True, text=True).stdout.strip() != ""
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src),
           "-vf", f"fps={a.fps},scale=in_range=auto:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-preset", "slow", "-crf", "16",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    if tiene_audio:
        cmd += ["-af", f"loudnorm=I={a.lufs}:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k",
                "-ar", "48000", "-ac", "2"]
    cmd += ["-movflags", "+faststart", str(dst)]
    r = subprocess.run(cmd)
    if r.returncode == 0:
        print(f"OK → {dst}")
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
