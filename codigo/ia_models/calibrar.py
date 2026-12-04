"""Estima la comprensión efectiva de las pistas a partir del registro de partidas."""
import argparse
import csv
import json
import random
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from ia_models import entorno, q_learning
from ia_models.agente_id3 import ATRIBUTOS, OFICIOS
from rutas import DATOS, REGISTRO

CAMPOS = ("fecha", "sesion", "partida", "apoyo", "objetivo", "pista", "respuesta",
          "acierto", "fallos", "tarjetas", "tablero")
TABLERO_COMPLETO = frozenset(OFICIOS)
MINIMO_TURNOS = 30


def leer(ruta):
    """Devuelve los turnos con el tablero, los tachados previos y el valor de la pista."""
    turnos = []
    tachados = defaultdict(set)
    with Path(ruta).open(newline="", encoding="utf-8") as archivo:
        for fila in csv.DictReader(archivo):
            partida = fila["sesion"], fila["partida"]
            pista = fila["pista"]
            tablero = fila.get("tablero")
            cantidad = fila.get("tarjetas")
            turno = fila | {
                "acierto": int(fila["acierto"]),
                "fallos": int(fila["fallos"]),
                "tarjetas": int(cantidad) if cantidad else None,
                "tablero": frozenset(tablero.split("|")) if tablero else TABLERO_COMPLETO,
                "tachados": frozenset(tachados[partida]),
                "valor": None if pista == entorno.MIRA_BIEN else OFICIOS[fila["objetivo"]][pista],
            }
            turnos.append(turno)
            if not turno["acierto"]:
                tachados[partida].add(fila["respuesta"])
    return turnos


def estimar(turnos):
    """Devuelve pares (p, n) por pista y por apoyo, con p=None si faltan turnos informativos."""
    por_pista = {pista: [0.0, 0.0, 0] for pista in ATRIBUTOS}
    por_apoyo = {apoyo: [0.0, 0.0, 0] for apoyo in entorno.NIVELES_APOYO}
    for turno in turnos:
        pista = turno["pista"]
        if pista == entorno.MIRA_BIEN:
            continue
        disponibles = turno["tablero"] - turno["tachados"]
        compatibles = {oficio for oficio in disponibles if OFICIOS[oficio][pista] == turno["valor"]}
        if len(compatibles) == len(disponibles):
            continue
        azar = len(compatibles) / len(disponibles)
        compatible = turno["respuesta"] in compatibles
        for grupo in (por_pista[pista], por_apoyo[turno["apoyo"]]):
            grupo[0] += compatible - azar
            grupo[1] += 1 - azar
            grupo[2] += 1

    def tasas(grupos):
        return {clave: (max(0.0, min(1.0, exceso / margen)) if margen else None, cantidad)
                for clave, (exceso, margen, cantidad) in grupos.items()}

    return tasas(por_pista), tasas(por_apoyo)


def generar_sintetico(ruta, sesiones, semilla):
    """Registra sesiones simuladas con perfiles alternados y apoyo adaptativo."""
    azar = random.Random(semilla)
    tabla = q_learning.cargar()
    politica = (q_learning.politica_q(tabla, q_learning.VARIEDAD, azar)
                if tabla else entorno.politica_id3)
    perfiles = list(entorno.PERFILES.values())
    fecha = datetime.now().isoformat(sep=" ", timespec="seconds")
    tablero = "|".join(OFICIOS)
    with Path(ruta).open("w", newline="", encoding="utf-8") as archivo:
        salida = csv.writer(archivo)
        salida.writerow(CAMPOS)

        def narrar(estado, pista, respuesta, acierto):
            salida.writerow((fecha, sesion, partida, entorno.NIVELES_APOYO[apoyo], objetivo,
                             pista, respuesta, int(acierto), estado["fallos"], len(OFICIOS), tablero))

        for sesion in range(1, sesiones + 1):
            perfil = perfiles[(sesion - 1) % len(perfiles)]
            historial = []
            for partida in range(1, entorno.PARTIDAS_SESION + 1):
                apoyo = entorno.nivel_apoyo(historial)
                objetivo = azar.choice(list(OFICIOS))
                resultado = entorno.partida_simulada(politica, perfil, azar, apoyo, objetivo, narrar=narrar)
                historial.append(resultado["fallos"])


def guardar_propuesta(por_pista):
    """Copia el modelo y actualiza las pistas con suficiente evidencia."""
    origen = DATOS / "modelo_jugador.json"
    destino = DATOS / "modelo_jugador_calibrado.json"
    modelo = json.loads(origen.read_text(encoding="utf-8"))
    modelo["comprension"].update({pista: tasa for pista, (tasa, cantidad) in por_pista.items()
                                  if tasa is not None and cantidad >= MINIMO_TURNOS})
    modelo["calibracion"] = {
        "fecha": date.today().isoformat(),
        "n": {pista: cantidad for pista, (_, cantidad) in por_pista.items()},
    }
    with TemporaryDirectory(dir=DATOS) as temporal:
        archivo = Path(temporal) / destino.name
        archivo.write_text(json.dumps(modelo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        archivo.replace(destino)
    return destino


def principal(argumentos=None):
    """Calibra un registro real o simulado desde la línea de comandos."""
    opciones = argparse.ArgumentParser(description=__doc__)
    opciones.add_argument("ruta", nargs="?", type=Path, default=REGISTRO, help="registro CSV")
    opciones.add_argument("--sintetico", type=int, metavar="N", help="simular N sesiones")
    opciones.add_argument("--escribir", action="store_true", help="guardar una propuesta de calibración")
    parametros = opciones.parse_args(argumentos)
    if parametros.sintetico is not None:
        if parametros.sintetico < 1:
            opciones.error("--sintetico requiere al menos una sesión")
        with TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "partidas.csv"
            generar_sintetico(ruta, parametros.sintetico, semilla=0)
            turnos = leer(ruta)
    else:
        try:
            turnos = leer(parametros.ruta)
        except FileNotFoundError:
            print(f"No existe el registro de partidas en {parametros.ruta}")
            return

    por_pista, por_apoyo = estimar(turnos)
    print(f"{'Grupo':<8} {'Categoría':<12} {'p̂':>7} {'n':>7}")
    for nombre, grupos in (("Pista", por_pista), ("Apoyo", por_apoyo)):
        for categoria, (tasa, cantidad) in grupos.items():
            valor = "—" if tasa is None else f"{tasa:.3f}"
            print(f"{nombre:<8} {categoria:<12} {valor:>7} {cantidad:>7}")
    if parametros.escribir:
        print(f"Propuesta guardada en {guardar_propuesta(por_pista)}")


if __name__ == "__main__":
    principal()
