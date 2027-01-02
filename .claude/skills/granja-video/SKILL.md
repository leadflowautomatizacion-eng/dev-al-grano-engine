---
name: granja-video
description: Granja propia para producir vídeos largos sin instalar nada en el ordenador del usuario. Reparte las escenas entre motores (Blender con pocas imágenes reales y vuelo de cámara calculado, web/HTML/Three.js, imagen, clips), monta en H.265 y pasa un examen. Úsala cuando pidan producir, renderizar, montar o abaratar un vídeo, una escena 3D de Blender, mapas o gráficos animados, o hablen de Modal, GPU, créditos o de que el render va lento.
---

# Granja de vídeo

`G` es la carpeta de esta skill. Todo corre en la nube: el usuario no instala nada. El montaje va en la máquina de la sesión (gratis). Blender también puede ir ahí, sin GPU; Modal solo cuando haga falta ir más rápido.

Empieza siempre por `python $G/maquina.py`: dice qué puede hacer esta máquina. Si no da para la escena, dilo antes de empezar.

```bash
pip install -r $G/requisitos.txt                 # bpy pide la versión de Python que indique su rueda (bpy 5.3 → 3.13)
python $G/granja.py plan proyecto.json           # coste y tiempo. No gasta
python $G/granja.py hacer proyecto.json          # produce; si se corta, repite y sigue
```

## Elegir motor: el más barato que lo haga bien
| Escena | Motor | GPU |
|---|---|---|
| Cámara que vuela sobre algo quieto | `blender`, modo `vuelo` | 1-2 renders por segundo |
| Guion propio en Python que monta y renderiza la escena (ciudades de Constantinopla y parecidas) | `guion` | 1 imagen real por segundo |
| Gente, agua, obras, luces que cambian | `blender`, modo `todo` | todos los fotogramas |
| Mapas, rutas, gráficos, cifras, textos, 3D ligero | `web` | ninguna |
| Foto, cuadro o render fijo con movimiento | `imagen` | ninguna |
| Grabación o clip de IA ya hecho | `video` | ninguna |

Reserva `todo` para los momentos en que el movimiento importa, en planos de 2-4 s. Ahí se va el dinero. Una ciudad que crece desde el aire va bien con `guion`: lo que nace entre dos imágenes sube desde abajo.

## Proyecto
Modelo en `ejemplo/proyecto.json`. Por escena: `id`, `motor`, `archivo` y
- `blender`: `desde`, `hasta`, `modo`. El archivo es un .blend o un .py que construye la escena. Las muestras y los materiales no se tocan.
- `guion`: `archivo` y `orden` (p. ej. `["bash","t5.sh","{salida}","6"]`), `fps` del guion, `desde`, `hasta`, `cada` (una real cada tantos), `extra` (reales de más, donde más crece), `env`, `textura` (lado máximo sin GPU), `lista` (variable con la que el guion recibe qué imágenes hacer; `F` por defecto). **No edites el guion del usuario**: la granja intercepta `bpy.ops.render.render()` e impone tamaño, profundidad y limpieza de ruido. El nombre de cada imagen debe llevar su número.
- `web`: `segundos`, `datos`. La página define `window.pintar(segundo, duracion, datos)`; mismo segundo, misma imagen: sin `setTimeout`, transiciones CSS ni `Math.random`. Modelo: `ejemplo/tarjeta.html`. Librerías, en local y con licencia libre.
- `imagen`: `segundos`, `de` y `a` = [zoom, centro x, centro y].
- `video`: `segundos`, `desde`. Si el clip es corto, falla en vez de congelarse.
General: `fps`, `ancho`, `alto`, `kbps` (80000 por defecto; para YouTube bastan 20000 y pesa cuatro veces menos), `audio`.

## Blender sin GPU (0 $): prueba esto primero
- `hacer` renderiza en la máquina de la sesión si no hay GPU. El ruido se limpia fuera de Blender y, si falta memoria, sigue donde iba.
- Medido en una ciudad muy pesada que crece, con 2.600 personas (4 núcleos, 16 GB más 12 GB en disco, 1920×1080, 6 muestras): 50-55 s por imagen real. Un minuto de vídeo a 30 fps = 74 imágenes reales, 70 min de render sin cortes y 9 min de montaje. Los 1.727 fotogramas restantes se calculan: 92-95 % de parecido con el render de verdad. Mide tres imágenes antes de prometer plazos.
- Si se queda sin memoria, la granja añade disco como memoria cuando puede. Si aun así no cabe, baja `textura` a 512 y díselo al usuario: en planos cercanos se nota.
- La sesión se borra si queda parada: lanza por partes y entrega cada plano según sale.

## Blender en Modal
Modal da crédito mensual gratis (30 $ en el plan Starter; compruébalo en modal.com/pricing).
1. `plan`, y mira lo gastado: `modal billing summary`. Di el coste previsto y **espera el sí del usuario antes de lanzar GPU**.
2. Sube `motor_blender.py` y `vuelo.py` a `codigo/`, y las escenas con sus texturas a `entrada/<id>/`, en el volumen `granja` (`modal-volume-url upload`).
3. Despliega `modal_gpu.py` si no lo está. Lanza una llamada por archivo de Blender, no por plano: abrir la ciudad se paga cada vez. `modal.Function.from_name("granja", "escena").spawn(orden)` con cada orden de `ordenes_blender(p, escenas, "/g/entrada/<id>", "/g/salida/<id>")`.
   En modo `todo`, reparte con `--parte 0/4`, `1/4`…
4. **Primero una sola escena**: apunta segundos por render y rehaz el plan con `--segundos`. Después, el resto.
5. Descarga `salida/<id>/<escena>` a `produccion/<id>/<escena>` y ejecuta `hacer`. Borra del volumen lo entregado: guardar también gasta.

## Cómo funciona el vuelo
Blender da la distancia exacta de cada píxel. `motor_blender.py` hace un ensayo rápido en pequeño, elige las imágenes necesarias para no dejar huecos y renderiza solo esas a tamaño completo. `vuelo.py` las recoloca en 3D para cada fotograma. No hay IA: no inventa nada.
Lo que existe en una imagen real y en la siguiente no se detecta con la profundidad: lo grande sube desde abajo y lo pequeño se funde. En el borde del cuadro, donde la otra imagen no llega a ver, puede aparecer de golpe.
Límites: lo que se mueve (gente cercana, barcos, sombras) sale doble o a saltos; en agua brillante, cristal y espejos los reflejos se funden; en follaje fino puede haber bordes sucios.

## Examen: no entregar sin `QA: OK`
Compara un fotograma calculado, lejos de las imágenes reales, con el mismo renderizado de verdad. Se mide a mitad de tamaño para no contar el grano: por debajo de 90 % suspende, y dos píxeles de desajuste ya dan 80 %. Mira además las imágenes de `produccion/<id>/examen/` y un trozo en movimiento: gente pequeña duplicada puede no hacer saltar el aviso.
Si falla por movimiento, pasa esa escena a `todo` o saca lo que se mueve. Si falla por huecos, baja `hueco` a .002.

## IA de imagen a vídeo
No está incluida: inventa edificios y deforma gente, y el usuario no quiere eso. Si la pide para un plano concreto, el clip entra por el motor `video` y antes se revisa fotograma a fotograma. Comprueba la licencia del modelo para uso comercial.

Prueba de la instalación: `python $G/pruebas/prueba.py` (un minuto, sin GPU).
