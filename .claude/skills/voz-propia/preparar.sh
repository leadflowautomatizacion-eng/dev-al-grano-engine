#!/bin/sh
# Monta la máquina de voz en ~/voz. Con "emociones", también ~/voz_emo (solo para dar emociones a voces nuevas).
set -e
V=$(cd "$(dirname "$0")" && pwd)
ram=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
disco=$(df -Pk "$HOME" | awk 'NR==2{print int($4/1048576)}')
echo "Memoria libre: ${ram} GB · disco libre: ${disco} GB · núcleos: $(nproc)"
[ "$ram" -ge 7 ] || { echo "NO PUEDE: hacen falta 7 GB de memoria libres. Lánzalo en Claude Code en la nube."; exit 1; }
[ "$disco" -ge 9 ] || { echo "NO PUEDE: hacen falta 9 GB de disco."; exit 1; }
curl -sfIL -m 20 https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/main/config.json >/dev/null || { echo "NO PUEDE: esta máquina no llega a huggingface.co, de donde se baja la voz. Lánzalo en Claude Code en la nube."; exit 1; }
command -v ffmpeg >/dev/null || { echo "Falta ffmpeg: apt-get install -y ffmpeg"; exit 1; }
command -v uv >/dev/null || pip install -q uv
monta() {
  [ -x "$1/bin/python" ] || uv venv -q -p 3.11 "$1"
  uv pip install -q -p "$1/bin/python" "torch==$2" "torchaudio==$2" --index-url https://download.pytorch.org/whl/cpu
  uv pip install -q -p "$1/bin/python" -r "$V/$3"
}
monta "$HOME/voz" 2.8.0 requisitos.txt
[ "$1" != emociones ] || monta "$HOME/voz_emo" 2.6.0 requisitos_emociones.txt
"$HOME/voz/bin/python" "$V/pruebas/prueba.py"
echo "MÁQUINA DE VOZ: LISTA"
