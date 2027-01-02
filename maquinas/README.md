# Núcleo de las máquinas de vídeo

Lo comparten todas las máquinas de canal (`canal_casa/`, `canal_coches/`). Coste: 0 €.

| Paso | Qué hace | Dónde corre |
|---|---|---|
| Voz | edge-tts (Álvaro) con el **tiempo exacto de cada palabra** | GitHub Actions (`tts_lineas.yml`) |
| Planos en vuelo | cámara que se mueve sobre una escena quieta: pocos renders reales + reproyección por profundidad | **Nacho Farm**, aquí |
| Planos en bucle | piezas que giran (engranajes, convertidor, motor): se renderiza **una vuelta exacta** y se repite | GitHub Actions (`render_bucle.yml`), hasta 20 máquinas a la vez, gratis |
| Tarjetas | datos, veredictos, fuentes (HTML con `window.pintar`) | Nacho Farm, motor web |
| Montaje | subtítulos palabra a palabra, etiquetas que siguen a las piezas en 3D, títulos con rebote, destello en cada corte, viñeta y grano | aquí (skia + ffmpeg) |
| Audio | voz comprimida + **música propia sintetizada** que baja sola cuando hablo + ambiente + transiciones + «pop» en cada rótulo, a −14 LUFS | aquí |
| QA | resolución, 60/30 fps, códec, audio, duración, volumen (LUFS), emojis, monedas mezcladas, hoja de fotogramas con el margen seguro del 5 % | aquí |
| Publicación | `miniatura.png` (1280×720), `publicacion.md` (título, descripción, capítulos, fuentes, créditos) | aquí |

## Archivos
- `nucleo.py`: todo lo anterior (`ejecutar(CANAL)`).
- `recursos.py`: cielos HDRI, texturas PBR y modelos 3D **CC0 de Poly Haven** (dominio público, se pueden monetizar). Se bajan una vez a `~/.cache/maquinas`; sin red, cada escena sigue con sus materiales de código.

## Cómo se añade un canal
Una carpeta con `maquina.py` (un dict `CANAL`), `escenas/` y `temas/`. Ver `canal_coches/maquina.py`: son 30 líneas.

## Reglas que cumple sola
Nada de imágenes ni vídeo generados por IA · coste 0 · fuentes oficiales en el guion y en la descripción · nunca cifras copiadas de otros canales · no se entrega sin `QA: OK` y sin mirar la hoja de fotogramas · quien sube el vídeo es NACHO.
