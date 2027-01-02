# Instrucciones del canal de coches («por dentro en 3D»)

Manual para trabajar **de forma autónoma** en este canal: de la idea al vídeo listo para que NACHO lo suba.
Léelo entero antes de empezar. Si algo de aquí choca con lo que diga NACHO, manda NACHO.

---

## 1. Qué es el canal
Vídeos **largos (8-12 min), 16:9, 60 fps**, que responden a una duda real del conductor (cambio automático,
frenos, motor, coche eléctrico, precios de carburantes, impuestos…) **enseñando la pieza por dentro, en 3D y
en movimiento**, con datos oficiales y un veredicto claro. Nada de Shorts. El canal aún no tiene nombre.

## 2. Reglas que no se saltan nunca
1. **Coste 0 €.** No uses Modal, RunPod, ElevenLabs, Magnific, vidIQ ni ningún servicio de pago sin decirle a NACHO el precio y esperar su «sí».
2. **Nada de imágenes ni vídeo generados por IA**, salvo que NACHO lo pida para un plano concreto. Todo sale de la biblioteca 3D.
3. **No inventes datos ni textos.** Cada cifra lleva fuente oficial (RACE, DGT, Ministerio para la Transición Ecológica, Boletín Petrolero de la UE, IDAE, BOE, manual del fabricante…) en `fuentes` y dicha en voz. **Nunca** copies cifras de otros canales.
4. **No se entrega sin `QA: OK`** y sin haber mirado tú `qa_hoja.png` fotograma a fotograma.
5. **NACHO sube los vídeos.** No se publica nada sin su permiso.
6. **No toques** los archivos de Blender ni los guiones de Python de NACHO, ni `nacho_farm/`.
7. **No recrees coches, marcas ni logotipos reales.** El coche de la biblioteca es un modelo de concepto sin marca.
8. Moneda única por vídeo (todo en €). Sin emojis en pantalla. Sin URLs en la voz.

## 3. Dónde está la máquina
- Repositorio: **`leadflowautomatizacion-eng/dev-al-grano-engine`**, rama **`main`**.
- Máquina de este canal: **`canal_coches/maquina.py`** (usa el núcleo común `maquinas/nucleo.py`).

```
canal_coches/
├── maquina.py          ← la máquina (dict CANAL con los visuales disponibles)
├── INSTRUCCIONES.md    ← este archivo
├── ideas.json          ← banco de temas con sus visuales y su fuente
├── temas/              ← guiones: _plantilla_largo.json + uno por vídeo (ejemplo: n_o_d_prueba.json)
├── escenas/            ← escenas 3D (Blender) y tarjeta HTML
├── mecanica.py         ← engranajes, convertidor, embragues, motor, frenos, eléctrico…
├── coche.py            ← coche entero, conductor, calle y semáforo, paso a rayos X
└── produccion/<id>/    ← salida de cada vídeo (no se sube al repo)
maquinas/               ← núcleo común, datos oficiales, efectos (tacómetro…), revisor de guiones, gráficas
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
El modelo del coche (Car Concept, Khronos Group, CC BY 4.0) se descarga solo la primera vez a `~/.cache/maquinas/khronos/`.

### 4.2 La granja (Nacho Farm)
`nacho_farm/` es código de NACHO y **no está en el repo**. Si no la tienes ya, pídele a NACHO `nacho-farm.zip` y descomprímelo en la raíz:
```bash
unzip nacho-farm.zip -d .
```
Tiene que quedar `nacho_farm/granja.py`.

### 4.3 GitHub Actions
La voz (`tts_lineas.yml`) y los planos `bucle` y `actions` (`render_bucle.yml`) se hacen gratis en GitHub Actions.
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
1. **Elegir tema** en `canal_coches/ideas.json` o uno nuevo que NACHO apruebe.
2. **Buscar la fuente oficial** y apuntarla. Ni una cifra sin fuente.
3. **Escribir el guion**: copia `temas/_plantilla_largo.json` a `temas/<id>.json` y rellénalo (ver 6). Mira `temas/n_o_d_prueba.json` como ejemplo terminado.
4. **Revisar el guion**:
   ```bash
   python3 maquinas/revisar_guion.py canal_coches/temas/<id>.json
   ```
5. **Lanzar la máquina**:
   ```bash
   python3 canal_coches/maquina.py canal_coches/temas/<id>.json
   ```
   Solo rehacer montaje, audio, miniatura y QA:
   ```bash
   python3 canal_coches/maquina.py canal_coches/temas/<id>.json --solo-montaje
   ```
6. **QA**: la máquina termina con `QA: OK` o `QA: FAIL`. Con FAIL, corrige y relanza.
7. **Revisión visual obligatoria** de `produccion/<id>/qa_hoja.png` (ver 8).
8. **Entregar a NACHO**: `produccion/<id>/<id>.mp4`, `miniatura.png` y `publicacion.md`. Él decide si se publica.
9. Marcar el tema como hecho en `ideas.json` y hacer commit del guion (no de `produccion/`).

## 6. El guion (`temas/<id>.json`)
- `id`, `formato: "largo"`, `titulo`, `descripcion`, `voz` (`es-ES-AlvaroNeural`), `rate`, `miniatura`, `fuentes`, `etiquetas_yt`.
- `escenas`: cada una con `visual` (ver 7) y `texto` (voz: una idea por escena, 6-12 s). Opcionales: `titulo`, `capitulo`, `bucle_abierto: true`, `veredicto: true`, `miniatura: true`, `etiquetas` (`{"ancla": "plano:pieza", "texto": …, "desde": s}`), `datos`, `efecto`.
- Tarjeta (`visual: "tarjeta"`): `datos: {"titulo": …, "acento": "#ff5a4f", "paso": 2.6, "lineas": [{"icono": "no"|"ojo"|"si", "texto": …}], "fuente": "ORGANISMO, fecha"}`.
- Gráfica (`visual: "grafica"`): datos reales con `maquinas/datos.py` → `tarjeta_linea(...)` / `tarjeta_barras(...)`.
- Efectos encima de cualquier plano (`"efecto": {"tipo": …}`): `tacometro` (rpm que cambian en el tiempo), `contador`, `termometro`.
- Estructura: **gancho (0-15 s; empieza con `intro_coche`) → promesa → cómo funciona → bloques con bucle abierto cada 90-120 s → veredicto**.

## 7. Visuales disponibles
| Visual | Qué enseña |
|---|---|
| `intro_coche` | calle con semáforo en rojo, el coche parado con su conductor; la cámara se acerca y la carrocería pasa a rayos X hasta la caja de cambios |
| `palanca` | selector P R N D con la marcha iluminada |
| `conv_general`, `conv_aceite` | convertidor de par: bomba, turbina, estátor y el aceite circulando |
| `embragues` | paquete de embragues que se aprieta (D) y se suelta (N) |
| `motor_general`, `motor_piston` | motor de 4 cilindros en rayos X, cigüeñal, bielas, pistones y chispa |
| `freno_frio`, `freno_caliente` | freno de disco con pinza; el disco brilla al calentarse |
| `manual_engranajes`, `manual_embrague` | caja manual y embrague |
| `ev_general`, `ev_motor`, `ev_frenada` | eléctrico: batería, inversor, motor de imanes, cables de alta tensión y flujo de energía (también en frenada regenerativa) |
| `tarjeta` | tarjeta con iconos y fuente |
| `grafica` | línea o barras con datos oficiales (carburantes, Brent, PVPC, Boletín Petrolero UE) |

**Visual nuevo** = escena en `escenas/` (usa `mecanica.py` / `coche.py`) + una línea en `VISUALES` de `maquina.py`.
Antes de usarlo, renderiza 2-3 fotogramas sueltos y míralos.

## 8. Revisión visual (antes de entregar)
1. Nada toca ni cruza el **margen rojo del 5 %**.
2. Subtítulos sin palabras pegadas ni espacios comidos.
3. Las **fuentes** de tarjetas y gráficas se leen (arriba, nunca tapadas por subtítulos).
4. Ningún plano desenfocado, en negro o vacío; las etiquetas apuntan a su pieza.
5. Sin caracteres rotos (□), sin emojis, una sola moneda.
6. Títulos y nombres técnicos bien escritos («¿N o D?», «Node.js 22», «kWh»…).

## 9. Datos oficiales
Workflow **«Datos oficiales»** (`datos.yml`): se lanza a mano desde Actions y deja el artifact `datos-oficiales`
(carburantes por provincia, Brent, PVPC, Boletín Petrolero de la UE). `maquinas/datos.py` → `actualizar()` lo baja a `datos/`.
El PVPC aún no se ha probado: revisa que salga bien antes de usarlo.

## 10. Problemas conocidos
- Planos con mucho desenfoque o brillos fallan el QA de la granja en tipo `vuelo`: pásalos a tipo `actions` (se renderizan enteros en Actions).
- La granja guarda trozos en `produccion/<id>/produccion/`: si cambias una escena, borra la carpeta de ese plano.
- Límite de Actions: 256 trabajos por lanzamiento (la máquina ya reparte los fotogramas).
- Si el render se corta a mitad, relanza el mismo comando: aprovecha lo ya hecho.
