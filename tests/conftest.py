"""Configuración de pytest: permite importar los paquetes de codigo/."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "codigo"))
