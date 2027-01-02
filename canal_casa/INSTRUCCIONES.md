# Instrucciones del proyecto «Tu casa en España, explicada»

Manual para trabajar **de forma autónoma** en este canal: de la idea al vídeo listo para que NACHO lo suba.
Léelo entero antes de empezar. Si algo de aquí choca con lo que diga NACHO, manda NACHO.

---

## 1. Qué es el canal
Vídeos **largos (8-12 min), 16:9, 60 fps**, que responden a una duda real sobre la vivienda en España
(ruido, frío, humedad, instalaciones, normativa, obra nueva…) **enseñando la casa por dentro en 3D**,
con datos oficiales y un veredicto claro. Nada de Shorts.

## 2. Reglas que no se saltan nunca
1. **Coste 0 €.** No uses Modal, RunPod, ElevenLabs, Magnific, vidIQ ni ningún servicio de pago sin decirle a NACHO el precio y esperar su «sí».
2. **Nada de imágenes ni vídeo generados por IA**, salvo que NACHO lo pida para un plano concreto. Todo sale de la biblioteca 3D hecha por código.
3. **No inventes datos ni textos.** Cada cifra lleva fuente oficial (BOE, CTE, IDAE, INE, REE, AEMET…) en `fuentes` y dicha en voz. **Nunca** copies cifras de otros canales: se reproduce la comprobación con fuente propia.
4. **No se entrega sin `QA: OK`** y sin haber mirado tú `qa_hoja.png` fotograma a fotograma.
5. **NACHO sube los vídeos.** No se publica nada sin su permiso.
6. **No toques** los archivos de Blender ni los guiones de Python de NACHO, ni `nacho_farm/`.
7. **`canal_casa/datos/normativa.json` tiene `verificado: false`**: antes de usar un dato de ahí, compruébalo en el BOE y cámbialo a `true`.
8. Moneda única por vídeo (todo en €). Sin emojis en pantalla. Sin URLs en la voz.

## 3. Dónde está la máquina
- Repositorio: **`leadflowautomatizacion-eng/dev-al-grano-engine`**, rama **`main`**.
- Máquina de este canal: **`canal_casa/maquina.py`** (usa el núcleo común `maquinas/nucleo.py`).

```
canal_casa/
├── maquina.py          ← la máquina (dict CANAL con los visuales disponibles)
├── INSTRUCCIONES.md    ← este archivo
├── ideas.json          ← banco de temas con sus visuales y su fuente
├── temas/              ← guiones: _plantilla_largo.json + uno por vídeo
├── escenas/            ← escenas 3D (Blender) y tarjetas HTML
├── piezas.py, biblioteca.py, maquinaria.py, vivienda.py, equipamiento.py   ← biblioteca 3D
├── datos/normativa.json   ← tablas de normativa (verificar en el BOE)
└── produccion/<id>/    ← salida de cada vídeo (no se sube al repo)
maquinas/               ← núcleo común, datos oficiales, revisor de guiones, gráficas
nacho_farm/             ← granja de render de NACHO (NO está en el repo: ver 4.2)
```

## 4. Puesta en marcha (una vez por máquina o sesión)
### 4.1 Dependencias
```bash
pip install bpy==5.3.1 skia-python numpy openpyxl
```
```bash
sudo apt-get install -y ffmpeg
```
Python 3.13 (es lo que pide `bpy` 5.3.1). Chromium + Playwright para las tarjetas HTML (en las sesiones en la nube ya vienen).

### 4.2 La granja (Nacho Farm)
`nacho_farm/` es código de NACHO y **no está en el repo**. Si no la tienes ya, pídele a NACHO `nacho-farm.zip` y descomprímelo en la raíz:
```bash
unzip nacho-farm.zip -d .
```
Tiene que quedar `nacho_farm/granja.py`. Sin ella no salen las tarjetas.

### 4.3 GitHub Actions
La voz (`tts_lineas.yml`) y todos los planos 3D (`render_bucle.yml`, tipos `actions` y `bucle`) se hacen gratis en GitHub Actions, hasta 20 máquinas a la vez.
Hace falta `gh` con acceso al repositorio. Sin Actions: `--bucles-aqui` (mucho más lento).

### 4.4 Cómo se usa la granja
- **No hay que lanzarla a mano**: la máquina prepara `produccion/<id>/proyecto.json` y llama sola a
  `nacho_farm/granja.py hacer proyecto.json --blender-aqui` para las tarjetas web (los planos 3D se renderizan en GitHub Actions, gratis y en paralelo).
- `--blender-aqui` = renderiza en esta máquina, **gratis**. La granja también sabe usar GPU de pago (`modal_gpu.py`):
  **no la uses nunca** sin decirle a NACHO el precio y esperar su «sí».
- El manual completo de la granja es `nacho_farm/INSTRUCCIONES.md` (de NACHO; léelo, no lo modifiques).
- Comandos útiles, desde `produccion/<id>/`:
  ```bash
  python3 ../../../nacho_farm/granja.py plan proyecto.json
  ```
  (cuántas imágenes reales, cuánto tarda y cuánto costaría; no gasta nada)
  ```bash
  python3 ../../../nacho_farm/granja.py revisar proyecto.json
  ```
  (examen del resultado: parecido entre lo calculado y lo real por plano)
- Si la granja da un plano por malo, mira la sección 10 (Problemas conocidos).

### 4.5 Máquinas gratis de GitHub (úsalas siempre)
- Cada plano 3D se reparte en GitHub Actions entre **hasta unas 20 máquinas a la vez**, gratis (el repo es público: minutos sin límite).
- **No hay que hacer nada a mano**: la máquina lanza el workflow `render_bucle.yml`, espera y se baja los fotogramas.
- Para verlo: pestaña **Actions** del repo (runs «Bucle <plano>»), o
  ```bash
  gh api "repos/leadflowautomatizacion-eng/dev-al-grano-engine/actions/workflows/render_bucle.yml/runs?per_page=5" --jq '.workflow_runs[]|[.display_title,.status,.conclusion]|@tsv'
  ```
- Si el repo pasara a privado, los minutos gratis tendrían límite mensual: avisa a NACHO antes.
- Un visual nuevo debe ser tipo `actions` (plano entero) o `bucle` (si se repite exacto): nunca `vuelo`, que va en local y es mucho más lento.

## 5. Flujo de trabajo de un vídeo
1. **Elegir tema** en `canal_casa/ideas.json` (los que no tienen `"hecho": true`) o uno nuevo que NACHO apruebe.
2. **Buscar la fuente oficial** y apuntarla. Ni una cifra sin fuente.
3. **Escribir el guion**: copia `temas/_plantilla_largo.json` a `temas/<id>.json` y rellénalo (ver 6).
4. **Revisar el guion**:
   ```bash
   python3 maquinas/revisar_guion.py canal_casa/temas/<id>.json
   ```
   Corrige todo lo que marque: duración, gancho ≤15 s, bucles abiertos cada 90-120 s, visuales que existen,
   cifras con fuente, emojis/URLs, monedas mezcladas, veredicto.
5. **Lanzar la máquina**:
   ```bash
   python3 canal_casa/maquina.py canal_casa/temas/<id>.json
   ```
   Tarda de 30 min a 2 h. Solo rehacer montaje, audio, miniatura y QA:
   ```bash
   python3 canal_casa/maquina.py canal_casa/temas/<id>.json --solo-montaje
   ```
6. **QA**: la máquina termina con `QA: OK` o `QA: FAIL`. Con FAIL, corrige y relanza.
7. **Revisión visual obligatoria** de `produccion/<id>/qa_hoja.png` (ver 8). Si algo falla, corrige la escena o el guion, borra la caché de ese plano (`produccion/<id>/produccion/<id>/<eN>/`) y relanza.
8. **Entregar a NACHO**: `produccion/<id>/<id>.mp4`, `miniatura.png` y `publicacion.md` (título, descripción, capítulos, fuentes y créditos). Él decide si se publica.
9. Marcar el tema como `"hecho": true` en `ideas.json` y hacer commit del guion (no de `produccion/`).

## 6. El guion (`temas/<id>.json`)
Campos principales (la plantilla los trae todos):
- `id`, `formato: "largo"`, `titulo` (50-60 caracteres, la duda del espectador), `descripcion`, `voz` (`es-ES-AlvaroNeural`), `rate` (`+6%`).
- `miniatura`: `{"texto": "LÍNEA 1|LÍNEA 2|LÍNEA 3", "resalta": 0, "sello": "…"}`.
- `fuentes`: lista de fuentes oficiales. `etiquetas_yt`: 5-8 etiquetas.
- `escenas`: lista. En cada una:
  - `visual` (ver 7) y `texto` (lo que dice la voz: una idea por escena, 6-12 s).
  - Opcionales: `titulo` (rótulo grande), `capitulo`, `bucle_abierto: true`, `veredicto: true` (la última), `miniatura: true` (el fotograma de la miniatura), `etiquetas` (`{"ancla": "plano:pieza", "texto": …, "desde": s}`), `datos` (para tarjetas y gráficas), `efecto` (`contador`, `termometro`, `ondas`…).
- Estructura que funciona: **gancho (0-15 s) → promesa → contexto → bloques con bucle abierto cada 90-120 s → veredicto**.
- 1.300-1.500 palabras ≈ 8-10 min.

## 7. Visuales disponibles
| Visual | Qué enseña |
|---|---|
| `fachada` | bloque de los 70 desde la calle |
| `seccion` | el bloque cortado: dos salones vecinos y el tabique, termina en el enchufe |
| `enchufe` | el enchufe cortado: cajas de plástico y ladrillo hueco |
| `ondas` | el sonido atravesando el punto débil |
| `epocas` | calle con bloques de los 50, 70, 90 y actual |
| `clima_frio`, `clima_calor`, `clima_humedad`, `clima_aislado` | habitación cortada con flechas de calor, termómetro y humedad |
| `obra_general`, `obra_grua`, `obra_excavadora` | obra en marcha: grúa torre, excavadora, hormigonera, andamio |
| `nueva_general`, `nueva_tejado`, `nueva_terraza`, `nueva_jardin` | obra nueva actual: placas solares, aire acondicionado, cerramiento de terraza, piscina y riego |
| `eq_fachada`, `eq_toldo`, `eq_ventana`, `eq_canalon`, `eq_garaje` | canalón con agua, toldo, ventanas de aluminio, rejas, puerta de garaje seccional |
| `eq_salon`, `eq_chimenea`, `eq_caldera`, `eq_estufa`, `eq_brasero` | radiador, caldera, chimenea, estufa de leña, mesa camilla con brasero |
| `cifra` | tarjeta con una cifra grande: `datos: {"grande": "50 dBA", "texto": "…", "nota": "FUENTE"}` |
| `tabla` | «Busca tu año»: filas que aparecen una a una |
| `grafica` | línea o barras con datos oficiales (ver `maquinas/datos.py`: `tarjeta_linea`, `tarjeta_barras`) |

**Visual nuevo** = escena en `escenas/` (usa la biblioteca) + una línea en `VISUALES` de `maquina.py`.
Antes de usarlo, renderiza 2-3 fotogramas sueltos y míralos. Nada de copiar personajes, marcas ni logotipos.

## 8. Revisión visual (antes de entregar)
En `qa_hoja.png` y, si hace falta, en fotogramas del `.mp4`:
1. Nada toca ni cruza el **margen rojo del 5 %**.
2. Subtítulos sin palabras pegadas ni espacios comidos; la palabra clave resaltada.
3. Las **fuentes** de tarjetas y gráficas se leen (arriba, nunca tapadas por subtítulos).
4. Ningún plano en negro, vacío o mirando una pared sin nada.
5. Sin caracteres rotos (□), sin emojis, una sola moneda.
6. Nombres técnicos bien escritos (CTE, DB-HR, NBE-CA-81…).

## 9. Datos oficiales
- Carburantes, Brent, PVPC y Boletín Petrolero de la UE: workflow **«Datos oficiales»** (`datos.yml`), que se lanza a mano desde Actions y deja el artifact `datos-oficiales`. `maquinas/datos.py` → `actualizar()` lo baja a `datos/`.
- Normativa: `canal_casa/datos/normativa.json` (verificar en el BOE).

## 10. Problemas conocidos
- Todos los planos 3D son tipo `actions` (render completo en Actions) o `bucle`. El tipo `vuelo` (granja en local) sigue existiendo pero es mucho más lento: no lo uses salvo que Actions no esté disponible.
- La granja guarda los trozos en `produccion/<id>/produccion/`. Si cambias una escena, borra la carpeta de ese plano para que se renderice de nuevo.
- Si el render se corta a mitad, relanza el mismo comando: aprovecha lo ya hecho.
