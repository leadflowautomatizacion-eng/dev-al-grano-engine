# CLAUDE.md — Reglas maestras de **Dev Al Grano**

> Este archivo manda. Cualquier guion, render o script de este repo debe cumplirlo.

## 1. Canal
- **Dev Al Grano**: español directo, sin relleno, sin saludos de cortesía.
- Enfoque: software **Open Source**, **IA en local**, **herramientas CLI** y **ahorro real (0 $/mes)**.

## 2. Los 4 pilares
1. **Alternativas Open Source** a software de pago.
2. **IA y automatización en local** sin pagar APIs.
3. **Herramientas Dev y CLI «al grano»**.
4. **Análisis «sin humo»** con pruebas reales (benchmarks, comandos, números).

## 3. Retención
- **Largos**: ~8 min, `1920x1080`, **60 fps**.
  - Gancho en **0–15 s**, sin saludos.
  - **Bucles abiertos** cada **90–120 s**.
  - **Cambio visual / animación** cada **4–6 s**.
  - **Veredicto final** claro.
- **Shorts**: `1080x1920`, **60 fps**, **30–50 s**, nativos (no recortes del largo) y con **puente al vídeo largo**.

## 4. Pantalla viva de cristal luminoso (`pantalla_cristal.html`)
- Fondo claro luminoso: `#F8FAFC` / `#EEF2F6` / `#BAE6FD` / `#CFFAFE`.
- **Un único panel central** de cristal esmerilado (~80 % del lienzo).
- **Ecualizador LED multicolor de 20 barras**: `#2563EB` → `#06B6D4` → `#10B981` → `#F59E0B` → `#EC4899`, reactivo a `audio_levels.json`.
- **Borde luminoso** reactivo al `rms`.
- **Subtítulos inferiores** con palabra clave en `#38BDF8` y **cero solapamientos**.

## 5. Doble capa fonética
- **Pantalla y subtítulos**: ortografía técnica exacta (`GitHub`, `Docker`, `CLI`…).
- **Voz (`edge-tts`)**: pronunciación adaptada al español vía `diccionario_fonetico.json`.
- El diccionario se **actualiza en cada guion** (campo `fonetica` del episodio para extras puntuales).

## 6. QA obligatorio (`qa_check.py`)
Verificar siempre:
1. Texto/fonética (subtítulos con ortografía exacta; voz sin términos sin adaptar).
2. `ffprobe`: resolución, 60 fps, pista de audio, duración.
3. DOM: sin `overflow` ni solapamientos.
4. `audio_levels.json`: variación real y sincronía con el audio del `.mp4`.

**Entregar solo con `QA: OK`**, tras corregir cualquier fallo.

## 7. Autocorrección (por defecto, sin órdenes)
Cada guion subido a `episodios/` pasa por `pipeline.py`, que se corrige solo:
- **Limpieza** (`autofix.py`): quita emojis, URLs, markdown y comillas tipográficas.
- **Palabras clave**: si falta, no aparece en el texto o es demasiado larga, elige otra válida.
- **Fonética automática**: los términos en inglés que no están en el diccionario se adaptan solos.
  - Siglas deletreadas: `RTX` → «erre te equis».
  - Reglas inglés→español: `Ghostty` → «gosti», `Qwen4` → «cuen 4».
  - Se guardan en `diccionario_fonetico.json` → `terminos_auto`. Para corregir una, cópiala a `terminos`: lo manual manda.
- **Reintentos** (hasta 3):
  - Si el Short sale de 30–50 s, ajusta la velocidad de la voz (de -10 % a +25 %).
  - Si hay solapes en pantalla, acorta los subtítulos.
- **Al terminar con `QA: OK`**, el bot hace commit del diccionario aprendido y del guion limpio.

## 8. Pipeline
```bash
python pipeline.py episodios/<ep>.json --guardar          # TODO en uno: autofix + voz + render + QA + reintentos
python generar_niveles_audio.py episodios/<ep>.json        # voz + audio_levels.json + timeline.json
python render_video.py episodios/<ep>.json                 # Playwright + FFmpeg a 60 fps
python qa_check.py episodios/<ep>.json                     # QA: OK / QA: FAIL
python .claude/skills/empaquetador-youtube/empaquetar.py auto <video.mp4>   # título + miniatura + descripción + tags
python radar_viral.py --dias 7                             # ideas: vídeos recientes en inglés + transcripciones
```
Salida en `build/<id>/` (`audio.wav`, `audio_levels.json`, `timeline.json`, `<id>.mp4`).
En la nube: workflow **Render Dev Al Grano** (`.github/workflows/render.yml`) → Artifact `.mp4`.

### Radar viral (`radar_viral.py`)
- Automático cada **lunes 06:17 UTC** (`.github/workflows/radar.yml`) o manual desde Actions.
- Busca vídeos **en inglés** de la semana dentro de los 4 pilares, ordenados por visitas.
- Filtra por nicho y detecta **temas calientes** (mismo producto en ≥3 canales).
- Guarda `radar/<fecha>/radar.json` y `RADAR.md` en `main`. Las transcripciones van solo en el Artifact.
- Fallbacks sin trucos anti-bot: búsqueda pública → `YOUTUBE_API_KEY` (oficial) → `YT_COOKIES` (tu cuenta) → solo datos de búsqueda.
- **Nunca copiar cifras del vídeo original**: reproducir la prueba y usar números propios.

## 9. Formato de guion (`episodios/*.json`)
```json
{
  "id": "ep001",
  "formato": "short",            // "short" | "largo"
  "titulo": "Docker sin pagar",
  "voz": "es-ES-AlvaroNeural",
  "velocidad": "+5%",
  "fonetica": { "Portainer": "Portéiner" },
  "escenas": [ { "texto": "…", "clave": "Docker" } ]
}
```

## 10. Reglas de calidad de vídeo y control de errores (QA) — Remotion / FFmpeg

### 10.1 Estándares de renderizado
- Resolución: 1920x1080 (horizontal) o 1080x1920 (Shorts/Reels) a 30/60 fps constantes.
- Códec de vídeo: `h264` (`libx264`) con `--crf=18` y `--pixel-format=yuv420p`.
- Códec de audio: `aac` a `192k` o superior, normalizado a `-14 LUFS`.
- Prohibido usar `requestAnimationFrame` o animaciones CSS no deterministas en Remotion; todo debe depender de `useCurrentFrame()`.

### 10.2 Protocolo obligatorio de verificación (NO entregar sin pasar esto)
Después de generar cualquier vídeo, ejecuta:
`python3 scripts/qa_video.py <ruta_video.mp4> --subs <archivos_subtitulos_o_tsx>`

Abre e inspecciona visualmente las imágenes generadas en `qa_frames/*.png` con tu herramienta de lectura de archivos y verifica:
1. **Márgenes seguros (guía roja del 5 %):** ningún texto, etiqueta, cifra de gráfica ni barra puede tocar o cruzar el rectángulo rojo ni cortarse por el borde.
2. **Sin caracteres rotos (`[]` / `□`):** prohibido usar emojis del sistema que fallen al renderizar; usa siempre iconos SVG inline.
3. **Moneda unificada:** nunca mezclar `$` / USD y `€` / EUR en el mismo vídeo (titular, gráficos y subtítulos deben usar la misma divisa).
4. **Comandos y nombres técnicos limpios:** verifica barras `/` en URLs/comandos `curl` y nombres técnicos bien escritos (`Node.js 22`, etc.).
5. **Shorts (9:16):** el `frame 0` debe estar ya cargado visualmente (sin pantallas vacías ni intros lentas de logo), sin logos duplicados y dejando libre de texto crítico de `1500px` a `1920px` (UI de YouTube Shorts).

Si falla cualquier punto técnico o visual, corrige el código, vuelve a renderizar y repite el QA hasta que salga limpio.

## 11. Empaquetado (skill `empaquetador-youtube`)
- Sirve para **cualquier canal**, no solo este. Cuando se suba un vídeo terminado o se pida «empaqueta», seguir `.claude/skills/empaquetador-youtube/SKILL.md`.
- Las reglas de las secciones 1–10 son de Dev Al Grano: no aplicarlas a vídeos de otros canales.
- Además del paquete, entregar siempre **qué grabar después**: temas que están funcionando en la competencia, con enlaces que lo prueben.
- «busca nichos» usa la misma skill (`NICHOS.md`, `nichos.py`): mercado inglés frente a hueco español, dinero estimado, meses hasta monetizar y panel. Salida en `nichos/`.
- Salida en `paquetes/<id>/` (no se sube a git). Entregar solo con `QA: OK` y tras **mirar** las miniaturas.
- Sin vidIQ ni API de pago. **Nunca presentar la nota como visitas garantizadas.**

## 12. Voz (skill `voz-propia`)
- Locución propia y gratuita, sin ElevenLabs en ningún paso, para **cualquier canal**: guion con marcas de emoción → WAV, MP3 y SRT. Seguir `.claude/skills/voz-propia/SKILL.md`.
- Solo se clonan voces del usuario o con permiso de su dueño. Sus grabaciones no se suben a git.
- Entregar solo con `QA: OK`. `pipeline.py` sigue con `edge-tts` hasta que se pida cambiarlo.
