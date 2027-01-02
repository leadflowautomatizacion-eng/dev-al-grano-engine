# dev-al-grano-engine
## NachoAudio: voz clonada gratis (`nacho_audio.py`, Chatterbox)
Locución con tu propia voz clonada, 0 €/mes. Por cada frase hace 3 tomas y elige sola la mejor (parecido con tu voz + palabras bien dichas con faster-whisper). Salida: `.wav` 48 kHz a -14 LUFS, `.mp3`, `.srt` e informe `.json` (marca `revisar` los fragmentos dudosos).

```bash
python -m venv .venv-nacho-audio && .venv-nacho-audio/bin/pip install -r requirements-nacho-audio.txt
.venv-nacho-audio/bin/python nacho_audio.py guion.txt --ref voces/mi_voz.wav --salida build/voz/mi_video
# la muestra puede salir de un vídeo: --ref video.mp4 --ref-inicio 20  (11 s limpios de voz sola)
```
- Ajustes probados: `--exaggeration 0.5 --cfg 0.5` (los que más se parecen). Con tarjeta gráfica NVIDIA va mucho más rápido; en CPU, unos 35 s por frase y toma.
- La muestra debe ser tu voz o de alguien con permiso. **`voces/` no se sube nunca** (repo público).
- Chatterbox añade una marca de agua inaudible (identifica el audio como IA).
