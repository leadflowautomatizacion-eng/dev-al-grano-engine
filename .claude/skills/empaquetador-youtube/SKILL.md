---
name: empaquetador-youtube
description: Ve un vídeo terminado de YouTube (largo o Short, de cualquier canal) y entrega el mejor título, miniatura, descripción y tags, comparando con lo que busca la gente, los competidores y los vídeos que han triunfado sobre el tema. Además analiza a la competencia y propone qué vídeos grabar después. Úsala siempre que el usuario suba un vídeo, o diga «empaqueta», «título», «miniatura», «descripción», «tags» o «SEO» de un vídeo, o pida ideas o temas a partir de uno. También caza nichos: compara en directo lo que triunfa en inglés con el hueco en español, el dinero estimado y los meses hasta monetizar. Úsala también con «busca nichos», «qué canal abro», «qué está petando», «ideas para ganar dinero con YouTube» o «analiza el nicho…».
---

# Empaquetador de YouTube

Genérica: no hay lista de canales que mantener. Nicho, idioma y competidores salen del propio vídeo.
No uses vidIQ ni generación de imágenes de pago. `P` es la carpeta de esta skill.

**¿Pide nichos, canales nuevos o ideas para ganar dinero, sin vídeo?** Haz la preparación y sigue `NICHOS.md`, no el flujo de abajo.

**¿Dudas de estrategia, algoritmo, monetización o herramientas de YouTube (doblaje, idiomas, pruebas A/B)?** Responde con `YOUTUBE.md`, separando lo oficial del criterio propio.

## Preparación (una vez por sesión)
```bash
pip install -q -r $P/requirements.txt          # si falla por el sistema: añade --break-system-packages
python $P/empaquetar.py comprobar
```
`comprobar` dice qué falta y cómo activarlo. Si falta el navegador: `playwright install chromium`.

**En claude.ai** (chat o proyecto):
- El vídeo está en `/mnt/user-data/uploads/`. Trabaja en tu carpeta y copia lo entregable a `/mnt/user-data/outputs/`.
- Ejecuta los pasos uno a uno, no `auto`: cada orden tiene tiempo limitado.
- **Sin acceso a YouTube**: dilo lo primero y pide activarlo (ajustes de Claude → Capacidades → salida de red). Mientras tanto puedes investigar con tu búsqueda web, pero avisa de que esa parte no está medida y no des multiplicadores ni notas de competencia. No intentes saltarte el bloqueo.
- **Sin Hugging Face**: pide los subtítulos `.srt` y usa `--subs`. Si no hay, trabaja con los fotogramas y pregunta de qué va.
- Si YouTube corta la conexión a mitad, espera un minuto y repite el paso una vez.

## Flujo por vídeo
**1. Ver**
```bash
python $P/empaquetar.py ver video.mp4            # --subs video.srt si hay subtítulos: más rápido y exacto
```
Lee `paquetes/<id>/transcripcion.txt` ENTERA y mira `hoja_fotogramas.jpg`. Corrige mentalmente los nombres que Whisper haya oído mal.

**2. Investigar.** Decide tú, a partir de lo visto:
- `--tema`: cómo lo escribiría alguien en el buscador («Las Meninas», no «el cuadro del espejo»).
- `--busquedas`: 3-5 búsquedas que el vídeo responde de verdad.
- `--nicho`: 2-4 búsquedas que describan el TIPO de canal («cuadros explicados»). De aquí salen los competidores.
- `--pais ES` (MX, CO…): siempre que el tema dependa del país (pensiones, leyes, ayudas, impuestos). Mejora mucho los competidores.
- `--excluir "…; …"`: palabras que delatan vídeos que no sirven (p. ej. «seguro social» en un canal de España). Míralo tras la primera pasada.
- `--canal @handle` y `--competidores "@a; @b"`: solo si el usuario los ha dado. Los suyos mandan. No los inventes.
```bash
python $P/empaquetar.py investigar <id> --tema "…" --busquedas "…; …" --nicho "…; …"
```
Lee `INVESTIGACION.md` y mira `ganadoras.jpg`. Si los competidores no son del nicho, repite con otro `--nicho`.
Fíjate en qué tienen en común las ganadoras y en qué hueco dejan libre.

**3. Escribir `paquetes/<id>/candidatos.json`**
```json
{
  "titulos": ["12 o más"],
  "miniaturas": [{"plantilla": "foto", "fotograma": 1, "texto": "No la mires", "resalta": "No"}],
  "descripcion": "2 párrafos; la búsqueda principal en la primera frase",
  "capitulos": [{"t": "0:00", "titulo": "…"}],
  "tags": [], "hashtags": [], "enlaces": [], "comentario": "pregunta para fijar", "pie": ""
}
```
- **Títulos**: menos de 55 caracteres, la búsqueda cerca del principio y una tensión real que el vídeo resuelva. Ángulos distintos entre sí. Nada que el vídeo no cumpla.
- **Miniaturas**: 6 o más. Máximo 4 palabras que NO repitan el título. Mejor `foto` o `marco` con un fotograma real.
  - Plantillas: `foto`, `marco`, `cifra`, `versus`, `alerta`, `terminal`. Opcionales: `sub`, `contra`, `icono`, `lado`, `tono` (noche, claro, impacto).
  - `imagen`: ruta relativa a `paquetes/<id>/` de una cara, logo o captura del usuario. `encuadre`: `[x, y, zoom]` si el recorte automático no acierta.
- **Capítulos**: solo en largos; mínimo 3, de 10 s o más.
- `colores` (opcional): `{fondo, tinta, ac, actinta, panel, halo, cif, foto}` si el canal tiene marca.
- `intriga: true`: solo si el canal evita nombrar el tema en el título.
- Una cifra que no salga en el vídeo se descarta. Si la has verificado fuera, añádela a `datos_verificados`.

**4. Puntuar y montar**
```bash
python $P/empaquetar.py final <id>
```
**Mira** `miniatura_A/B/C.jpg` y `estanteria.jpg` (la tuya junto a las ganadoras, a tamaño real). ¿Destaca? ¿Se lee? ¿Cara entera?
Si no, cambia `candidatos.json` y repite. Entrega solo con `QA: OK`.

Tu criterio cuenta: si la nota pone primero un título peor que otro, dilo y recomienda el bueno con el motivo.

**5. Qué grabar después** (siempre, salvo que no lo quiera)
```bash
python $P/empaquetar.py ideas <id>
```
Lee `IDEAS.md` y mira `ideas.jpg`. Los grupos son automáticos: júntalos, ponles nombre y descarta los que no encajen (otro país, otro público, noticia caducada).
Elige **5 ideas**, la primera como «graba esta ahora». Para cada una:
- **Tema** y título propuesto (menos de 55 caracteres) con texto de miniatura.
- **Por qué ahora**: 1-3 vídeos reales con enlace, su multiplicador y cuándo se subieron. Nunca sin prueba.
- **Tu ángulo**: qué no han contado ellos. Copiar el tema sí; el título, el guion o las cifras, no.
- **Fuerza**: confirmado (3+ canales), prometedor (2) o apuesta (1), y si es urgente (actualidad) o aguanta meses.

Prioriza confirmados y recientes; mezcla parecidos al vídeo y otros temas del nicho. Descarta lo marcado «ya lo tienes» salvo que sea una segunda parte clara.
Un canal diminuto con x1000 no es una prueba: mira también las visitas totales.
En salud, dinero o leyes, avisa de que hay que comprobar los datos en la fuente oficial antes de grabar.

## Entrega
Si el vídeo es largo, añade **«Saca más partido»** con lo que aplique de `YOUTUBE.md`: prueba A/B, y si el tema interesa fuera de España, título y descripción en inglés listos para pegar y cómo activar el doblaje.
Envía `miniatura_A.jpg` (y B, C) y, listos para copiar: título, 2 alternativas, descripción, tags y comentario fijado.
En una línea, por qué gana: qué búsqueda ataca y en qué se diferencia de las ganadoras.
En Shorts la portada se elige entre los fotogramas: hay que meter la miniatura dentro del vídeo.

## Honestidad
- Nadie conoce el algoritmo. La nota ordena candidatos; **no predice visitas**.
- El peso de los datos depende de lo que aciertan en canales no vistos. Si no aciertan, pesan 0 y el paquete lo dice.
- Comprobado en 5 nichos (unos 1.300 vídeos): que un tema funcionara en otros canales casi no predice por sí solo que vuelva a funcionar (relación ≈ 0,05 de 1). Las ideas dicen dónde hay interés, no qué va a triunfar.
- El interés de búsqueda es una estimación: YouTube no publica volúmenes.
- Recomienda subir A, B y C a «Probar y comparar» de YouTube Studio: esa es la prueba real.

## Sin Claude
`python $P/empaquetar.py auto video.mp4` hace todo solo, con Ollama si está abierto o con frases del vídeo. Da peor resultado.

Pruebas: `python $P/pruebas/prueba.py`
