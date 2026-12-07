---
name: revisor-videos
description: Revisa y corrige vídeos de YouTube (Shorts y largos) antes de entregarlos. Úsala SIEMPRE que crees, renderices o exportes un vídeo (Remotion, HTML + Playwright, ffmpeg, MoviePy o cualquier otro método) y siempre que el usuario suba un .mp4 para revisar, corregir o "arreglar errores". Detecta textos cortados o solapados, cajas encima de otras, caracteres que no se ven (cuadraditos), monedas mezcladas ($ y €), mala pronunciación de términos técnicos en inglés, fps, audio y duración, y aplica las correcciones sin cambiar el diseño.
---

# Revisor de vídeos

Objetivo: **ningún vídeo se entrega con errores**. Se revisa, se corrige y se vuelve a revisar hasta `QA: OK`.

Regla de oro: **corrige sin cambiar el diseño**. No sustituyas la plantilla, la voz, los colores ni la
duración del vídeo del usuario salvo que lo pida. Arreglar ≠ rehacer.

## A. Si estás CREANDO un vídeo (lo más importante: que el error no llegue a existir)

Antes de renderizar:

1. **Voz con pronunciación española de términos técnicos.** El texto de pantalla/subtítulos lleva la
   ortografía real (`GitHub`, `React`, `OpenClaw`); el texto que va al TTS pasa antes por:
   ```bash
   python3 scripts/fonetica.py --archivo narracion.txt > narracion_voz.txt
   ```
   Usa `narracion_voz.txt` solo para la voz. Revisa en stderr los términos adaptados automáticamente;
   si alguno suena mal, añádelo a `scripts/diccionario_fonetico.json` → `terminos`.
2. **Una sola moneda** en título, pantalla y narración (o todo `$`/dólares, o todo `€`/euros).
3. **Que todo el texto quepa.** En HTML/Remotion, cada caja de texto debe ajustar su tamaño de fuente
   hasta que no desborde y nunca usar texto más ancho que su contenedor. Comprobación en el navegador
   (Playwright) en varios instantes del vídeo:
   ```js
   [...document.querySelectorAll('*')].filter(e => e.children.length === 0 && e.textContent.trim() &&
     (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1 ||
      e.getBoundingClientRect().right > innerWidth || e.getBoundingClientRect().left < 0))
   ```
   Debe devolver `[]`. Comprueba también que ninguna caja de texto se cruza con otra
   (`getBoundingClientRect` por pares).
4. **Shorts nativos 9:16.** Nada de meter una escena 16:9 dentro del vertical: el texto de los bordes
   queda cortado. Zona segura: deja libre el 12 % inferior y el 20 % derecho de la mitad inferior
   (los tapa la interfaz de YouTube).
5. **Fuentes con todos los glifos.** Si usas iconos o símbolos (★, →, €), comprueba que la fuente los tiene;
   si no, aparecen cuadraditos vacíos. Ante la duda, usa SVG para iconos.
6. **Formato:** 1080x1920 (Short) o 1920x1080 (largo), **60 fps**, audio 48 kHz, Shorts de **30–50 s**.
7. **Movimiento:** que la imagen no se quede congelada más de ~1,5 s (cambio visual cada 4–6 s).

Después de renderizar → apartado C (revisión). Si falla, corrige el **origen** (guion, plantilla,
tamaños) y vuelve a renderizar. No parchees el MP4 si puedes regenerarlo.

## B. Si el usuario sube un MP4 terminado

1. Revisión (apartado C). Si tienes el guion o los subtítulos, pásalos con `--subs`.
2. Mira tú mismo `qa_frames/<video>/hoja.png` (hoja de fotogramas): el OCR no ve todo
   (cuadraditos de glifos que faltan, textos que se salen de su etiqueta, etc.).
3. Transcribe el audio si puedes (`faster-whisper`, modelo `small`, idioma `es`) y compáralo con el texto de
   pantalla: moneda, cifras y nombres deben coincidir. Si Whisper solo reconoce un nombre técnico cuando
   se lo das en `initial_prompt`, avisa de que la pronunciación puede ser mala.
4. Aplica **solo los arreglos seguros** automáticamente:
   ```bash
   python3 scripts/arreglos_seguros.py video.mp4 video_arreglado.mp4
   ```
   (60 fps, audio 48 kHz y -14 LUFS, H.264 compatible). No cambia diseño, voz ni duración.
5. Textos quemados en la imagen (cortados, moneda equivocada, glifos rotos): lo correcto es regenerar el
   vídeo desde su origen. Si no existe, y el usuario lo pide, se pueden parchear fotograma a fotograma:
   localizar el elemento, borrarlo (inpaint o copia de fondo liso) y redibujarlo completo con una fuente
   parecida siguiendo su posición, giro y opacidad. Ver `referencia/ejemplo_parche_texto.py` (caso real).
   Enseña capturas antes/después antes de entregar.
6. Lo que no se puede arreglar sin cambiar el vídeo (duración corta, escenas congeladas, voz mal
   pronunciada) **no lo cambies**: díselo al usuario y que decida.
7. Entrega el MP4 corregido para descargar y una lista corta: qué se ha corregido y qué queda pendiente.

## C. Revisión (obligatoria antes de entregar)

```bash
# dependencias: ffmpeg, pillow; opcional tesseract-ocr + tesseract-ocr-spa (lectura de texto en pantalla)
python3 scripts/qa_video.py video.mp4 --subs guion.txt --formato short
```

Última línea `QA: OK` o `QA: FAIL`. Revisa:
- Formato: resolución, 60 fps, audio, duración.
- Salud: pantallas negras, imagen congelada, silencios, saturación.
- Texto: monedas mezcladas ($ y €), caracteres rotos (Ã, â€, �), guion vs pantalla.
- Pantalla (con OCR): textos cortados en los bordes, cajas solapadas, zona segura de Shorts, 16:9 incrustado.

Falsos positivos conocidos del OCR: botones con texto grande (p. ej. «Vídeo completo en el canal»)
pueden marcarse como solapados o fuera de zona segura; confírmalo mirando la hoja.

**Entrega solo con `QA: OK`**, o con los fallos restantes explicados al usuario uno por uno.
