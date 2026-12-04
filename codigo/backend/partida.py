"""Lógica de sesión, turnos, política del agente y registro CSV de partidas."""
import csv
import random
import time
import uuid

from backend.voz import pregunta
from ia_models.agente_id3 import OFICIOS, dar_pista, evaluar, nuevo_estado, tarjetas
from ia_models.entorno import MIRA_BIEN, NIVELES_APOYO, nivel_apoyo
from ia_models.q_learning import VARIEDAD, cargar, politica_q
from rutas import REGISTRO

CAMPOS = ["fecha", "sesion", "partida", "apoyo", "objetivo", "pista", "respuesta", "acierto", "fallos",
          "tarjetas", "tablero"]
LISTA = list(OFICIOS)
Q = cargar()
POLITICA = politica_q(Q, VARIEDAD) if Q else None


def registrar(sesion, est, objetivo, respuesta, acierto):
    """Añade el turno a la matriz de eventos, sin datos personales, para calibrar el modelo del jugador."""
    oficios = est.get("tablero", LISTA)
    try:
        REGISTRO.parent.mkdir(exist_ok=True)
        nuevo = not REGISTRO.exists()
        with REGISTRO.open("a", newline="", encoding="utf-8") as f:
            salida = csv.writer(f)
            if nuevo:
                salida.writerow(CAMPOS)
            salida.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), sesion["id"], len(sesion["historial"]) + 1,
                             NIVELES_APOYO[est["apoyo"]], objetivo, est["pista"], respuesta, int(acierto),
                             est["fallos"], len(oficios), "|".join(oficios)])
    except OSError:
        pass


def siguiente_turno(est, objetivo, dicho):
    """Solicita la siguiente pista al agente y devuelve la pista, palabras y frases de voz."""
    pista = dar_pista(est, objetivo, POLITICA)
    est["pista"] = pista[0] if pista else MIRA_BIEN
    if pista:
        palabras = tarjetas(*pista)
        dicho = [*dicho, pregunta(palabras)]
    else:
        palabras = sorted(est["cands"])
        dicho = [*dicho, "Mira bien.", *palabras]
    return pista, palabras, dicho


def iniciar_partida(sesion, tamano=12):
    """Inicia una partida: saca el oficio de una bolsa sin repetición y fija el apoyo según la sesión."""
    sesion = sesion or {"id": uuid.uuid4().hex[:8], "historial": [], "bolsa": []}
    if not sesion["bolsa"]:
        sesion["bolsa"] = random.sample(LISTA, len(LISTA))
    objetivo = sesion["bolsa"].pop()
    n = int(tamano)
    if n < len(LISTA):
        elegidos = {objetivo, *random.sample([o for o in LISTA if o != objetivo], n - 1)}
        oficios = [o for o in LISTA if o in elegidos]
    else:
        oficios = list(LISTA)
    est = nuevo_estado(oficios) | {"malos": [], "apoyo": nivel_apoyo(sesion["historial"]), "tablero": oficios}
    pista, palabras, dicho = siguiente_turno(est, objetivo, ["¿Quién trabaja aquí?"])
    return est, objetivo, pista, palabras, dicho, sesion


def procesar_eleccion(est, objetivo, sesion, respuesta):
    """Evalúa la respuesta del jugador, registra el turno y actualiza la sesión o prepara la siguiente pista."""
    acierto = evaluar(est, objetivo, respuesta)
    registrar(sesion, est, objetivo, respuesta, acierto)
    if acierto:
        partida = len(sesion["historial"]) + 1
        sesion["historial"].append(est["fallos"])
        return {"acierto": True, "dicho": ["¡Muy bien!", f"Es el {objetivo}."], "partida": partida}
    est["malos"].append(respuesta)
    pista, palabras, dicho = siguiente_turno(est, objetivo, [f"No es {respuesta}.", "¡Intenta otra vez!"])
    return {"acierto": False, "pista": pista, "palabras": palabras, "dicho": dicho}
