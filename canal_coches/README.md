# Máquina del canal de coches («por dentro en 3D»)

Vídeos largos que explican una duda real del conductor enseñando la pieza por dentro, en 3D y en movimiento, con veredicto y fuente.

```bash
python canal_coches/maquina.py canal_coches/temas/<id>.json                 # todo
python canal_coches/maquina.py canal_coches/temas/<id>.json --solo-montaje  # rehace montaje, audio, miniatura y QA
python canal_coches/maquina.py canal_coches/temas/<id>.json --bucles-aqui   # sin GitHub Actions (mucho más lento)
```
Salida en `canal_coches/produccion/<id>/`: `<id>.mp4`, `miniatura.png`, `publicacion.md`, `qa_hoja.png`.

## Biblioteca (`mecanica.py`)
Todo por código, con la física bien hecha:
- **Engranajes de evolvente reales** (20°), coronas interiores y **trenes planetarios** que engranan solos (fase calculada diente a diente) y giran con la ecuación de Willis.
- **Convertidor de par**: bomba, turbina y estátor con álabes, carcasa en rayos X y aceite circulando por el toro.
- **Paquete de embragues**: discos de acero y fricción que se aprietan (D) y se sueltan (N), pistón hidráulico.
- **Selector P R N D** con la marcha iluminada.
- **Motor de 4 cilindros**: cigüeñal de 180°, bielas y pistones con la cinemática biela-manivela exacta, bloque en rayos X, chispa en orden 1-3-4-2.
- **Freno de disco** ventilado y perforado con pinza; el disco brilla según la temperatura.
- **Rueda** con neumático y llanta.
- **Coche eléctrico**: pack de baterías de suelo (módulos, celdas y barras de cobre, LED de carga), inversor, motor síncrono de imanes (estátor con bobinas, rotor con imanes N/S), cables naranjas de alta tensión y **flujo de energía** animado en bucle exacto.
- Materiales: acero mecanizado con micro-rayado, acero pulido, aluminio fundido, hierro, cobre, goma, fricción, pintura con barniz, aceite luminoso, rayos X, color de corte.
- `estudio()`: luz de estudio real (HDRI CC0) + suelo con reflejo + luces de recorte. `dof()`: desenfoque de lente.
- `anclas()`: guarda dónde está cada pieza en pantalla para que el montaje le ponga etiqueta.

## Guion (`temas/<id>.json`)
Igual que el de la casa, más: `titulo` (rótulo grande), `etiquetas` (`{"ancla": "plano:pieza", "texto": …, "desde": s}`), `capitulo`, `miniatura`.
`visual` disponibles: `palanca`, `conv_general`, `conv_aceite`, `embragues`, `motor_general`, `motor_piston`, `freno_frio`, `freno_caliente`, `manual_engranajes`, `manual_embrague`, `ev_general`, `ev_motor`, `ev_frenada`, `tarjeta`, `grafica`.
Efectos encima de cualquier plano (`"efecto": {...}` en la escena): `tacometro` (rpm que cambian en el tiempo), `contador` (cifra que cuenta), `termometro`. Nuevo visual = escena en `escenas/` + línea en `VISUALES`.

## Fórmula de cada vídeo
1. Duda del conductor en el título y en los primeros 3 s («¿N o D en el semáforo?»).
2. La pieza por dentro, en movimiento, con etiquetas.
3. Qué cambia con cada opción.
4. Fuente oficial (manual del fabricante, RACE, DGT, IDAE) en pantalla.
5. Veredicto claro en tarjeta.

## Datos oficiales (gasolina, diésel, petróleo, luz)
- `maquinas/robot_datos.py` + workflow **Datos oficiales** (lanzar a mano en Actions): precios del día por provincia (Ministerio), Brent diario (FRED/EIA), luz PVPC (REE) y Boletín Petrolero de la UE con y sin impuestos desde 2005. Deja un artifact; `maquinas/datos.py` lo baja a `datos/`.
- `datos.tarjeta_linea(...)` y `datos.tarjeta_barras(...)` preparan la escena `grafica` con la fuente ya puesta.

## Antes de renderizar
```bash
python maquinas/revisar_guion.py canal_coches/temas/<id>.json
```
Plantilla: `temas/_plantilla_largo.json` (gancho, bucles abiertos, veredicto, puente). Ideas: `ideas.json`.
