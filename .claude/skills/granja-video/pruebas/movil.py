"""La misma ciudad con una torre que se desplaza: el modo «vuelo» no vale y el examen tiene que decirlo."""
import runpy
from pathlib import Path

import bpy

runpy.run_path(str(Path(__file__).resolve().parent.parent / "ejemplo" / "ciudad.py"))
s = bpy.context.scene
s.cycles.samples, s.frame_end = 2, 60
o = next(x for x in bpy.data.objects if x.name.startswith("Cylinder"))
o.scale, o.location = (3, 3, 1), (-25, -8, 13)
o.keyframe_insert("location", frame=1)
o.location.x = 15
o.keyframe_insert("location", frame=60)
