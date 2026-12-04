"""Rutas compartidas del proyecto."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
DOCS = RAIZ / "docs"
PICTOS = DATOS / "pictogramas"
AUDIO = DATOS / "audio"
REGISTRO = DATOS / "registro" / "partidas.csv"
