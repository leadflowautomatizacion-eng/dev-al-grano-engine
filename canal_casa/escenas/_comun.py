"""Lee tiempos.json (fotogramas por plano) de la carpeta de producción que indica la variable CASA_TIEMPOS."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
def tiempos():
    return json.loads(Path(os.environ["CASA_TIEMPOS"]).read_text())
