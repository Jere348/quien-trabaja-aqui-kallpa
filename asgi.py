"""Aplicación ASGI del juego para servidores web con uvicorn (por ejemplo, PythonAnywhere).

Uso:
    uvicorn asgi:app
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "codigo"))

import gradio as gr
from fastapi import FastAPI

from frontend.juego import ARCHIVOS_PUBLICOS, CLARO, CSS, FUENTE, demo

app = gr.mount_gradio_app(FastAPI(), demo, path="/", allowed_paths=ARCHIVOS_PUBLICOS, css=CSS, js=CLARO, head=FUENTE)
