"""Renders de Blender en la GPU de Modal. Se despliega una vez; cada vídeo solo paga los segundos que renderiza.

Volumen «granja»:  codigo/ (motor_blender.py, vuelo.py)   entrada/<id>/ (escenas)   salida/<id>/<escena>/"""
import subprocess

import modal

app = modal.App("granja")
vol = modal.Volume.from_name("granja", create_if_missing=True)
imagen = (modal.Image.debian_slim(python_version="3.13")
          .apt_install("libgl1", "libxrender1", "libxi6", "libxkbcommon0", "libsm6", "libgomp1", "libxfixes3", "libxxf86vm1", "libegl1", "libglib2.0-0")
          .pip_install("bpy==5.3.1", "numba", "opencv-python-headless", "OpenEXR"))


@app.function(image=imagen, gpu="A10", cpu=4, memory=16384, volumes={"/g": vol}, timeout=3600, max_containers=8, scaledown_window=2, retries=1, restrict_modal_access=True)
def escena(orden: list[str]) -> str:
    """orden = argumentos de motor_blender.py con rutas del volumen. Lo ya hecho no se repite."""
    q = subprocess.Popen(["python", "/g/codigo/motor_blender.py", *orden], cwd="/g/codigo", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    cola = []
    for x in q.stdout:
        if x.startswith("[blender]"):
            print(x, end="", flush=True)
            vol.commit()                       # si se corta, lo pagado queda guardado
        cola = [*cola[-25:], x]
    vol.commit()
    if q.wait():
        raise RuntimeError("".join(cola))
    return orden[1]
