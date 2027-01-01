"""Guion de prueba al estilo de los de verdad: monta la escena, recorre F y renderiza él mismo. La torre crece."""
import os
import runpy
import sys
from pathlib import Path

import bpy

sys.argv, sal = sys.argv[:1], Path(sys.argv[1])
runpy.run_path(str(Path(__file__).parent / "ciudad.py"), run_name="escena")
s = bpy.context.scene
s.render.resolution_x, s.render.resolution_y = 480, 270
bpy.ops.mesh.primitive_cube_add(size=1)
o = bpy.context.object
for f in [int(x) for x in os.environ["F"].split(",")]:
    fn = sal / f"{f:04d}.png"
    if fn.exists():
        continue
    s.frame_set(1 + f)
    o.scale = (8, 8, 2 + f)
    o.location = (0, 0, 1 + f / 2)
    s.render.filepath = str(fn)[:-4] + "_t.png"
    bpy.ops.render.render(write_still=True)
    os.replace(s.render.filepath, fn)
