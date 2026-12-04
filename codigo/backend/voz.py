"""Síntesis de voz con gTTS y caché local de fragmentos MP3."""
import base64
import hashlib
import re
import threading
import time

from gtts import gTTS

from ia_models.agente_id3 import ATRIBUTOS, OFICIOS, tarjetas
from rutas import AUDIO


def pregunta(palabras):
    """Convierte la lista de tokens de una pista en pregunta hablada."""
    return f"¿{' '.join(palabras)}?"


def voz(texto, sintetizar=True):
    """Fragmento MP3 cacheado en disco; lo sintetiza si falta. Retorna None si no está disponible."""
    texto = re.sub(r"[^\w\s¡!¿?.,:]", "", texto).strip().lower()
    archivo = AUDIO / f"{hashlib.md5(texto.encode()).hexdigest()}.mp3"
    if not archivo.exists() and sintetizar:
        tmp = archivo.with_suffix(f".{threading.get_ident()}.tmp")
        try:
            AUDIO.mkdir(exist_ok=True)
            gTTS(texto, lang="es", tld="com.mx", timeout=5).save(tmp)
            tmp.replace(archivo)
        except Exception:
            tmp.unlink(missing_ok=True)
    return archivo if archivo.exists() else None


def precargar():
    """Genera en segundo plano todos los fragmentos de voz del juego."""
    lista = list(OFICIOS)
    fijos = ["¿Quién trabaja aquí?", "¡Intenta otra vez!", "Mira bien.", "¡Muy bien!"]
    por_oficio = [f for o in lista for f in (o, f"No es {o}.", f"Es el {o}.")]
    pistas = {pregunta(tarjetas(a, OFICIOS[o][a])) for o in lista for a in ATRIBUTOS}
    for frase in [*fijos, *por_oficio, *sorted(pistas)]:
        voz(frase)


def sonido(dicho):
    """Concatena los fragmentos cacheados en un <audio> oculto; el nonce fuerza repetir frases iguales."""
    partes = [voz(f, sintetizar=False) for f in dicho or []]
    mp3 = b"".join(p.read_bytes() for p in partes if p)
    if not mp3:
        return ""
    return f'<audio src="data:audio/mpeg;base64,{base64.b64encode(mp3).decode()}" data-n="{time.time_ns()}"></audio>'
