# Cazar nichos: dónde hay hueco y dinero en español

Cuándo: «busca nichos», «qué canal abro», «qué está petando», «ideas para ganar dinero», «analiza el nicho X».
Solo datos públicos de YouTube del momento. Si falla el acceso, dilo lo primero y no rellenes con memoria.

## Pasos
```bash
python $P/nichos.py explorar                 # mercado inglés ahora: 51 temáticas y canales nuevos
python $P/nichos.py descubrir                # sin lista: canales nuevos de nichos que no conocemos
python $P/nichos.py comparar --top 6         # los más calientes, inglés frente a español
python $P/nichos.py comparar --desde 6 --top 6 --sumar     # los siguientes, sumados al mismo informe
```
Cada orden tiene tiempo limitado en claude.ai: tandas de 5-6. Si se corta, repite la misma: retoma lo ya bajado.

**1. Lee `nichos/DESCUBIERTO.md` y `nichos/EXPLORACION.md` enteros.** Las temáticas de `semillas.json` son un punto de partida, no el mercado. Lo de DESCUBIERTO no encaja en ninguna: si 2 o más canales repiten formato, es un nicho nuevo. Ponle nombre, añádelo a `subnichos.json` y mídelo. Un canal suelto puede ser solo una persona con gancho. La mejor pista son los canales de pocos meses con muchas visitas repartidas en varios vídeos.
Si ves un subnicho concreto que se repite (p. ej. «controles de tráfico explicados por un abogado» dentro de «derecho»), escríbelo tú y mídelo: los subnichos ganan a las temáticas amplias.

**2. Escribe `subnichos.json` con 5-10 subnichos y compáralos.** Este paso es el que encuentra lo que otros no ven.
```json
[{"nicho": "Qué hacer si te para la policía", "cat": "legal", "en": ["traffic stop mistakes lawyer", "what to say to police"], "es": ["qué hacer si te para la policía abogado", "control de tráfico derechos"]}]
```
`cat` es una clave de `dinero.json`. Opcional: `"formato": {"ia": "alta", "tipo": "…", "como": "…", "evita": "…"}` si el de su categoría no encaja. Las búsquedas en español, como las escribiría alguien de aquí, no traducidas al pie de la letra.
```bash
python $P/nichos.py comparar subnichos.json --sumar
```

**3. Comprueba las ideas antes de proponerlas.** Escribe títulos en español adaptados a España y pásalos:
```bash
python $P/nichos.py idea "título 1" "título 2" …
```
LIBRE: nadie lo ha hecho. PROBADA: ya funcionó, hazla mejor. RECIÉN HECHA: busca otro ángulo. FLOJA: se hizo y no interesó.

**4. Entrega**
- `nichos/PANEL.html`: muéstralo como artefacto o archivo para abrir.
- **El nicho recomendado** y 2 alternativas. De cada uno: hueco, meses hasta monetizar, ingreso estimado, 2 canales ingleses que lo prueban con enlace, duración recomendada y riesgo.
- **Qué tipo de vídeo hacer**: formato, cómo producirlo con IA, qué evitar y 2-3 canales de referencia. Parte de `formatos.json`, pero abre las miniaturas y títulos de esas referencias y concreta: estructura del vídeo, estilo visual y voz. No afirmes que un canal usa IA si no lo sabes.
- **Los 5 primeros vídeos** del nicho recomendado: título, texto de miniatura, vídeo inglés en que se apoya y resultado de `idea`.
- Qué haría que lo abandonaras: p. ej. «si con 12 vídeos ninguno pasa de 1.000 visitas, cambia».

## Criterio
- El usuario hace casi todos sus vídeos con IA: entre nichos parecidos, prioriza los de facilidad «alta» y avisa de los que piden persona real o grabación propia.
- ENTRAR exige éxito en inglés, hueco en español y dinero. Si ninguno sale ENTRAR, dilo; no subas uno a la fuerza.
- Tu lectura manda sobre la nota: descarta nichos que dependan de una noticia, de material ajeno o de una persona famosa.
- Traer un formato a España es adaptar tema y mecanismo. Traducir o doblar vídeos de otros es contenido reutilizado: YouTube no lo monetiza, ni con permiso.
- Plantillas en serie y vídeos casi iguales tampoco monetizan. Un presentador de IA que aconseja sobre salud, dinero, leyes o política, tampoco.
- Meta: desde el 1-feb-2027, un canal nuevo necesita 1.000 suscriptores y 8.000 horas en 365 días (o 20 M de visitas de Shorts en 90) para cobrar anuncios. Con 500 suscriptores, 3 subidas en 90 días y 3.000 horas ya se abren membresías y Super Thanks. Compruébalo en https://support.google.com/youtube/answer/12843009 si ha pasado tiempo.

- Para el plan de arranque del canal usa `YOUTUBE.md`. Si el nicho interesa en cualquier país, suma la vía internacional: grabar en español y doblar a inglés.

## Honestidad
- El dinero es RPM × visitas. YouTube no publica ingresos y casi todos los RPM son de terceros sin medir. Si el usuario da su RPM real de YouTube Studio, ponlo en `dinero.json`.
- Los meses hasta monetizar salen de canales que ya asoman: los fracasados no se ven. Dilo.
- Nada garantiza ingresos. Es dónde hay más opciones, no una promesa.
