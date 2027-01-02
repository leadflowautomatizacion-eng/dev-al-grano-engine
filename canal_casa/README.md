# Máquina «Tu casa en España, explicada»

Vídeos largos 3D (estilo maqueta) hechos 100 % por código y sin coste: guion → voz → escenas 3D en Blender → render con **Nacho Farm** → montaje → QA.
Solo vídeo largo (1920×1080, 30 fps). Sin Shorts: se prima el tiempo de visionado.

```bash
python canal_casa/maquina.py canal_casa/temas/<id>.json                 # todo
python canal_casa/maquina.py canal_casa/temas/<id>.json --solo-montaje  # rehace el montaje sin volver a renderizar
```
Salida en `canal_casa/produccion/<id>/` (no se sube al repo): `<id>.mp4`, `qa/*.png` (un fotograma por escena), `mezcla.wav`.

## Piezas
| Archivo | Qué hace |
|---|---|
| `maquina.py` | Orquesta: voz (edge-tts vía GitHub Actions), tiempos, proyecto de Nacho Farm, montaje y QA |
| `piezas.py` | Base: materiales (ladrillo visto, terrazo…), cámara en vuelo, atardecer, bloque de los 70, calle, árboles, coches, salones, enchufe, tabique en corte |
| `biblioteca.py` | Catálogo ampliado: bloques de los 50, 90 y actuales, chalet, tejados, muro capuchina, forjado, pladur, aislantes, fontanería (cobre, plomo, PVC, cisterna alta, bajantes, calentador), electricidad, ventanas, radiadores, aire acondicionado, chimenea, habitaciones y muebles, flechas de calor/frío/agua, humedad, termómetro, carteles 3D |
| `escenas/*.py` | Escenas de Blender: cada una lee `tiempos.json` y coloca su cámara |
| `escenas/cifra.html` | Tarjeta de dato con fuente (motor web de Nacho Farm) |
| `../nacho_farm/` | La granja: renderiza pocas imágenes reales y calcula el resto con la profundidad |

## Guion (`temas/<id>.json`)
```json
{
 "id": "enchufe", "titulo": "¿Por qué oyes al vecino por el enchufe?",
 "voz": "es-ES-AlvaroNeural", "rate": "+4%",
 "fuentes": ["CTE DB-HR 2.1.1", "RD 1909/1981 (NBE-CA-81)"],
 "escenas": [
  {"id": "e1", "texto": "lo que dice la voz (números en letra)", "sub": "lo que sale escrito (números en cifra)", "visual": "fachada"},
  {"id": "e5", "texto": "…", "visual": "cifra", "datos": {"grande": "1981", "texto": "Primera norma de ruido", "nota": "NBE-CA-81"}}
 ]
}
```
`visual` disponibles: `fachada`, `seccion`, `enchufe`, `ondas`, `cifra`. Cada visual nuevo = una escena en `escenas/` + una línea en `VISUALES` de `maquina.py`.

## Reglas de cada vídeo largo (retención)
1. **Gancho en 0-15 s**: la situación que le pasa al espectador en su casa, sin saludo.
2. **Bucles abiertos cada 90-120 s** («y lo peor no es eso…», «al final verás cuánto cuesta arreglarlo»).
3. **Cambio visual cada 4-6 s** (corte, vuelo, gráfico).
4. **Prueba real propia**: una medición nuestra (p. ej. decibelios con el móvil antes y después).
5. **Solución con precio en euros** y si se puede hacer uno mismo.
6. **«Busca tu año»**: qué tiene tu piso según la década de construcción.
7. **Fuentes oficiales en pantalla** (CTE, BOE, normas). Nunca copiar cifras de otros canales.
8. **Cierre** que lleve al siguiente vídeo de la serie.

## Reglas de la casa
- Coste 0 €: no se usa Modal ni nada de pago sin decir el precio y esperar el sí.
- Nada de imágenes o vídeo inventados por IA.
- No se entrega sin `QA: OK` y sin revisar los fotogramas de `qa/`.
- NACHO sube los vídeos: la máquina solo entrega el MP4.


## Máquina actual (núcleo común)
`python canal_casa/maquina.py canal_casa/temas/<id>.json` → voz con tiempos por palabra, render, montaje, música propia, miniatura, `publicacion.md` y QA.

Visuales: `fachada`, `seccion`, `enchufe`, `ondas`, `clima_frio`, `clima_calor`, `clima_humedad`, `clima_aislado`, `epocas`, `cifra`, `tabla`, `grafica`.
- Realismo: cielo HDRI, ladrillo, asfalto y acera PBR, sofás, mesas y plantas reales (Poly Haven CC0). `piezas.REALISTA = False` para volver a lo de código.
- `datos/normativa.json`: tablas «Busca tu año» (aislamiento, ruido, electricidad) con su referencia del BOE. Marcar `verificado: true` tras mirarlas en boe.es.
- `ideas.json`: banco de temas con fuente oficial. `temas/_plantilla_largo.json`: estructura de 8-10 min.
- Revisar antes de renderizar: `python maquinas/revisar_guion.py canal_casa/temas/<id>.json`.
