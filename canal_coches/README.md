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
- Materiales: acero mecanizado con micro-rayado, acero pulido, aluminio fundido, hierro, cobre, goma, fricción, pintura con barniz, aceite luminoso, rayos X, color de corte.
- `estudio()`: luz de estudio real (HDRI CC0) + suelo con reflejo + luces de recorte. `dof()`: desenfoque de lente.
- `anclas()`: guarda dónde está cada pieza en pantalla para que el montaje le ponga etiqueta.

## Guion (`temas/<id>.json`)
Igual que el de la casa, más: `titulo` (rótulo grande), `etiquetas` (`{"ancla": "plano:pieza", "texto": …, "desde": s}`), `capitulo`, `miniatura`.
`visual` disponibles: `palanca`, `conv_general`, `conv_aceite`, `embragues`, `tarjeta`. Nuevo visual = escena en `escenas/` + línea en `VISUALES`.

## Fórmula de cada vídeo
1. Duda del conductor en el título y en los primeros 3 s («¿N o D en el semáforo?»).
2. La pieza por dentro, en movimiento, con etiquetas.
3. Qué cambia con cada opción.
4. Fuente oficial (manual del fabricante, RACE, DGT, IDAE) en pantalla.
5. Veredicto claro en tarjeta.
