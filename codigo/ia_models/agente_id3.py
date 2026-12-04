"""Agente guía basado en ganancia de información (ID3) para "¿Quién trabaja aquí?".

Uso:
    python -m ia_models.agente_id3          Partida en consola.
    python -m ia_models.agente_id3 --sim    Simulación de 1000 partidas.
"""
import json
import math
import random
import sys
from collections import Counter

from rutas import DATOS as DIR_DATOS

DATOS = json.loads((DIR_DATOS / "escenarios.json").read_text(encoding="utf-8"))
OFICIOS = {o["oficio"]: o for o in DATOS["oficios"]}
ATRIBUTOS = DATOS["atributos"]
FRASES = DATOS["frases"]
FUERTES = DATOS["pistas_fuertes"]
FALLOS_FUERTE = DATOS["fallos_para_pista_fuerte"]

assert len({tuple(o[a] for a in ATRIBUTOS) for o in OFICIOS.values()}) == len(OFICIOS), "hay oficios con atributos idénticos"


def ganancia(cands, attr):
    """Ganancia de información ID3: H(C) - H(C|A), con clases equiprobables."""
    n = len(cands)
    conteo = Counter(OFICIOS[o][attr] for o in cands)
    return math.log2(n) - sum(nv / n * math.log2(nv) for nv in conteo.values())


def elegir_pista(est):
    """Selecciona la pista de mayor ganancia; las pistas fuertes se reservan como ayuda progresiva."""
    utiles = [a for a in ATRIBUTOS if a not in est["dadas"] and a not in FUERTES and ganancia(est["cands"], a) > 0]
    fuertes = [a for a in FUERTES if a not in est["dadas"]]
    if fuertes and (est["fallos"] >= FALLOS_FUERTE or not utiles):
        return fuertes[0]
    return max(utiles, key=lambda a: ganancia(est["cands"], a), default=None)


def tarjetas(attr, valor):
    """Tokens de la pista, uno por pictograma."""
    return FRASES.get(f"{attr}:{valor}", FRASES[attr]).format(valor).lower().split()


def frase(attr, valor):
    """Representación textual de la pista en pictogramas."""
    return " + ".join(f"[{p.upper()}]" for p in tarjetas(attr, valor))


def nuevo_estado(tablero=None):
    """Estado inicial: candidatos, pistas dadas y fallos."""
    return {"cands": set(OFICIOS if tablero is None else tablero), "dadas": set(), "fallos": 0}


def dar_pista(est, objetivo, politica=None):
    """Aplica la siguiente pista al estado. Retorna (atributo, valor) o None.

    politica(est, objetivo) permite sustituir el baseline ID3 por otro motor de decisión.
    """
    attr = politica(est, objetivo) if politica else elegir_pista(est)
    if attr not in ATRIBUTOS:
        return None
    valor = OFICIOS[objetivo][attr]
    est["dadas"].add(attr)
    est["cands"] = {o for o in est["cands"] if OFICIOS[o][attr] == valor}
    return attr, valor


def evaluar(est, objetivo, respuesta):
    """Función de transición; retorna True si la respuesta es correcta."""
    if respuesta == objetivo:
        return True
    est["fallos"] += 1
    est["cands"].discard(respuesta)
    return False


def partida(objetivo, responder, decir=print, politica=None, est=None):
    """Ejecuta una partida. Retorna (pistas, intentos)."""
    est = est or nuevo_estado()
    while True:
        pista = dar_pista(est, objetivo, politica)
        if pista:
            decir(f"\n🤖 Pista: {frase(*pista)}")
        else:
            decir(f"\n🤖 Mira bien: {' / '.join(f'[{c.upper()}]' for c in sorted(est['cands']))}")
        r = responder(est)
        if evaluar(est, objetivo, r):
            decir(f"🎉 ¡Muy bien! Es el [{objetivo.upper()}]")
            return len(est["dadas"]), est["fallos"] + 1
        decir(f"🤖 No es [{r.upper()}]. ¡Intenta otra vez!")


def humano(est):
    lista = list(OFICIOS)
    while True:
        r = input("👉 ¿Quién es? (número o nombre): ").strip().lower()
        if r.isdigit() and 1 <= int(r) <= len(lista):
            return lista[int(r) - 1]
        if r in OFICIOS:
            return r
        print("No entendí, escribe un número del tablero.")


def simular(n=1000):
    """Evalúa el agente con un jugador que elige al azar entre los candidatos."""
    random.seed(0)
    res = [partida(random.choice(list(OFICIOS)), lambda est: random.choice(sorted(est["cands"])), decir=lambda *_: None)
           for _ in range(n)]
    pistas, intentos = zip(*res)
    assert max(intentos) <= len(OFICIOS), "una partida no terminó a tiempo"
    print(f"Partidas: {n} | éxito: 100%")
    print(f"Pistas promedio: {sum(pistas) / n:.2f} | intentos promedio: {sum(intentos) / n:.2f}")
    print(f"Acierta al primer intento: {intentos.count(1) / n:.0%} | máx. intentos: {max(intentos)}")


if __name__ == "__main__":
    if "--sim" in sys.argv:
        simular()
    else:
        print("=== ¿QUIÉN TRABAJA AQUÍ? ===")
        for i, o in enumerate(OFICIOS, 1):
            print(f"{i:>2}. [{o.upper()}]", end="\n" if i % 4 == 0 else "\t")
        partida(random.choice(list(OFICIOS)), humano)
