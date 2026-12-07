# revisar/

Sube aquí cualquier vídeo `.mp4` hecho fuera del motor (otra herramienta, otro editor...),
opcionalmente con sus subtítulos o guion con el **mismo nombre**: `mi_video.srt` / `mi_video.json` / `mi_video.txt`.

El workflow **QA de vídeo externo** lo revisa solo:
- **Formato:** resolución, 60 fps, audio a 48 kHz y duración del Short (30–50 s).
- **Imagen y audio:** pantallas negras, fotogramas congelados y silencios.
- **Moneda:** que no se mezclen $ y € entre la pantalla y la narración.
- **Pantalla:** textos cortados, cajas solapadas, vídeo 16:9 incrustado en el vertical y zona segura de Shorts.

El resultado sale en el resumen del workflow. La hoja de fotogramas se descarga como Artifact `qa-<video>`.
Para publicar, el vídeo debe dar `QA: OK`. Si no lo da, la vía recomendada es rehacerlo con el motor: sube el guion a `episodios/`.
