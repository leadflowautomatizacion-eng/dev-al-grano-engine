---
name: voz-propia
description: Máquina de voz propia y gratuita que sustituye a ElevenLabs para cualquier canal. Convierte un guion en locución con emociones (triste, alegre, enfadado, misterio, épico, suave o fuerte), pausas y ritmo, clona la voz del usuario desde una grabación suya, inventa voces nuevas y entrega WAV, MP3 y subtítulos a -14 LUFS. Úsala cuando pidan voz, locución, narración, voz en off, doblaje, clonar o crear una voz, TTS, audio de un guion, o nombren ElevenLabs.
---

# Voz propia

`V` es la carpeta de esta skill. Todo corre en la nube, sin GPU, sin claves y sin coste. **No uses ElevenLabs en ningún paso**, ni como recurso de emergencia.

## 1. Preparar (una vez por sesión)
```bash
sh $V/preparar.sh
```
Tarda unos minutos y acaba en `MÁQUINA DE VOZ: LISTA`. Si dice `NO PUEDE`, díselo al usuario tal cual y para. La primera locución descarga además 3 GB.
No lances dos a la vez: comparten procesador y se quedan sin memoria.

## 2. Locutar
```bash
~/voz/bin/python $V/voz.py voces                                  # biblioteca
~/voz/bin/python $V/voz.py hacer guion.txt --voz narrador         # → voz_guion/guion.wav .mp3 .srt
~/voz/bin/python $V/voz.py hacer script.txt --voz daniela --idioma en
```
En guiones largos lánzalo en segundo plano. Si se corta, repite la misma orden: sigue donde iba. Si cambia una frase, solo rehace esa.

El guion es texto normal, un párrafo por línea. Marcas, en cualquier punto:

| Marca | Efecto |
|---|---|
| `[triste]` `[alegre]` `[enfadado]` `[misterio]` `[epico]` | emoción fuerte, hasta la siguiente marca |
| `[triste suave]`, `[alegre suave]`… | la misma, contenida |
| `[normal]` | vuelve al tono neutro |
| `[pausa 1.5]` | silencio de 1,5 s |
| `[ritmo 1.1]` | más rápido (0.8 a 1.3); `--ritmo` lo cambia en todo el guion |
| `[voz leo]` | cambia de voz: diálogos |
| `// nota` | no se lee |

Cómo poner emociones: si el usuario no las marca, proponlas tú leyendo el guion y enséñale el guion marcado. Casi todo en `[normal]`; la emoción, en el gancho, el giro y el cierre. En narración, mejor la versión suave. Cambia de emoción en frase nueva, nunca a mitad.

Cifras, monedas, siglos, unidades y fechas se leen solos. Palabras inglesas o nombres raros: añádelos a `pronuncia.json` como suenan en español (`"GitHub": "guitjab"`), o pasa `--pronuncia otro.json`. En este repositorio sirve `--pronuncia diccionario_fonetico.json`. Los subtítulos conservan la ortografía del guion.

Tiempo medido en 4 núcleos sin GPU: 2 min de voz en 6–7 min. Un vídeo de 10 min, media hora larga; uno de 30, hora y media o algo más. Dilo antes de empezar.

## 3. Examen
Cada frase se transcribe y se compara letra a letra con el guion; si falta, sobra o se repite algo, se graba otra vez (hasta 4). También mide que la voz sea la misma, el ritmo, los silencios y el volumen.
- `QA: OK`: entrega.
- `QA: REVISAR`: enseña las frases señaladas. Arregla `pronuncia.json` o la frase y repite.

En las voces de hombre, `[epico]` y `[misterio]` fuertes pueden sesear alguna palabra; si el canal exige acento de España, usa su versión suave.

Tú no oyes el audio: no digas que «suena natural» ni «emocionante». Di lo medido y pide al usuario que escuche 30 segundos antes de locutar un vídeo entero con una voz nueva.

## 4. Clonar la voz del usuario
Pide **30–60 s de su grabación original**: una sola persona, sin música ni eco, hablando como en sus vídeos.
```bash
~/voz/bin/python $V/voz.py clonar nick grabacion.mp3 --origen "voz propia del usuario"
```
Lee el texto que imprime; si no es exacto, corrígelo en `ficha.json`. Si además graba un trozo con una emoción, `--tono triste` guarda su tristeza real, mejor que la calculada.

**Solo voces propias o con permiso de su dueño**; anótalo en `--origen`. No clones desde audio generado por ElevenLabs (lo prohíben sus condiciones) ni voces de su catálogo: son de otras personas. En su lugar, crea una de estilo parecido y di que es parecida, no igual.
Las grabaciones de personas reales no se suben a git.

## 5. Inventar una voz
```bash
~/voz/bin/python $V/voz.py crear marta "Mujer de 40 años, española, voz grave y serena, ritmo pausado, micrófono cercano" --hz 160 220 --cuantas 2
```
Describe edad, sexo, registro, timbre, ritmo y uso. Descarga otros 4,5 GB. Hombre: `--hz 85 145`.

## 6. Dar emociones a una voz nueva (una vez por voz, unos 20 min)
```bash
sh $V/preparar.sh emociones                                            # segundo entorno
~/voz_emo/bin/python $V/emociones.py nick --genero hombre              # conserva su acento
~/voz_emo/bin/python $V/emociones.py marta --genero mujer --acento     # además fija el acento de España
```
`--acento` solo en voces inventadas: las que salen de `crear` suelen sesear. Después, `voces` las muestra.

## Licencias
Qwen3-TTS: Apache 2.0. Chatterbox: MIT. Whisper: MIT. Todas permiten vídeos monetizados. Las voces de la biblioteca son inventadas y no salen de ninguna persona ni de ElevenLabs. YouTube pide marcar el contenido sintético realista cuando pueda confundir; recuérdalo si la voz imita a una persona real.
