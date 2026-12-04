"""Punto de entrada del juego para ejecución local y despliegue web (Hugging Face Spaces).

Uso:
    python app.py               Servidor en http://127.0.0.1:7860
    python app.py --compartir   Además crea un enlace público temporal de Gradio
    python app.py --abrir       Además abre el navegador
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "codigo"))

from frontend.juego import lanzar

if __name__ == "__main__":
    lanzar(compartir="--compartir" in sys.argv, abrir="--abrir" in sys.argv)
