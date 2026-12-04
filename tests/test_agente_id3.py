"""Pruebas de las reglas del juego y de la selección de pistas con ID3."""

from math import log2
from random import Random

import pytest

from ia_models.agente_id3 import (
    ATRIBUTOS,
    OFICIOS,
    dar_pista,
    elegir_pista,
    evaluar,
    frase,
    ganancia,
    nuevo_estado,
    partida,
    tarjetas,
)


def test_ganancia_de_ropa_con_doce_oficios_equiprobables():
    entropia_inicial = log2(12)
    entropia_condicional = (3 * 2 / 12) * log2(2) + (6 / 12) * log2(1)

    assert len(OFICIOS) == 12
    assert ganancia(list(OFICIOS), "ropa") == pytest.approx(
        entropia_inicial - entropia_condicional
    )


@pytest.mark.parametrize(
    ("fallos", "pista_esperada"),
    [(0, "ropa"), (1, "ropa"), (2, "herramienta"), (3, "herramienta")],
)
def test_reserva_las_pistas_fuertes_hasta_dos_fallos(fallos, pista_esperada):
    estado = nuevo_estado()
    estado["fallos"] = fallos

    assert elegir_pista(estado) == pista_esperada


@pytest.mark.parametrize(
    ("candidatos", "dadas", "pista_esperada"),
    [
        (set(OFICIOS), {"ropa"}, "trabaja_con"),
        ({"médico"}, {"ropa"}, "herramienta"),
        ({"médico"}, {"ropa", "herramienta"}, "lugar"),
    ],
)
def test_omite_pistas_dadas_y_recurre_a_las_fuertes_sin_debiles_utiles(
    candidatos, dadas, pista_esperada
):
    estado = nuevo_estado() | {"cands": candidatos, "dadas": dadas, "fallos": 1}

    assert elegir_pista(estado) == pista_esperada


@pytest.mark.parametrize(
    ("atributo", "valor", "palabras", "representacion"),
    [
        ("ropa", "bata", ["quién", "lleva", "bata"], "[QUIÉN] + [LLEVA] + [BATA]"),
        ("vehiculo", "ninguno", ["quién", "no", "maneja"], "[QUIÉN] + [NO] + [MANEJA]"),
    ],
)
def test_formato_exacto_de_pictogramas(atributo, valor, palabras, representacion):
    assert tarjetas(atributo, valor) == palabras
    assert frase(atributo, valor) == representacion


def test_dar_pista_filtra_candidatos_y_registra_el_atributo():
    estado = nuevo_estado()

    assert dar_pista(estado, "médico") == ("ropa", "bata")
    assert estado == {"cands": {"médico", "veterinario"}, "dadas": {"ropa"}, "fallos": 0}


@pytest.mark.parametrize("objetivo", list(OFICIOS))
def test_no_repite_pistas_al_avanzar_la_partida(objetivo):
    estado = nuevo_estado()

    for _ in ATRIBUTOS:
        anteriores = estado["dadas"].copy()
        pista = dar_pista(estado, objetivo)
        if pista is None:
            break
        atributo, valor = pista
        assert atributo not in anteriores
        assert estado["dadas"] == anteriores | {atributo}
        assert objetivo in estado["cands"]
        assert all(OFICIOS[oficio][atributo] == valor for oficio in estado["cands"])
        assert valor == OFICIOS[objetivo][atributo]
    assert elegir_pista(estado) is None


def test_dar_pista_devuelve_none_al_agotar_atributos():
    estado = {"cands": {"médico"}, "dadas": set(ATRIBUTOS), "fallos": 2}

    assert dar_pista(estado, "médico") is None
    assert estado == {"cands": {"médico"}, "dadas": set(ATRIBUTOS), "fallos": 2}


def test_evaluar_descarta_el_error_y_conserva_el_estado_al_acertar():
    estado = nuevo_estado()

    assert evaluar(estado, "médico", "enfermero") is False
    assert estado["fallos"] == 1
    assert estado["cands"] == set(OFICIOS) - {"enfermero"}
    assert evaluar(estado, "médico", "médico") is True
    assert estado["fallos"] == 1
    assert estado["cands"] == set(OFICIOS) - {"enfermero"}


@pytest.mark.parametrize("objetivo", list(OFICIOS))
def test_partida_termina_con_jugador_aleatorio_entre_candidatos(objetivo):
    for semilla in range(10):
        azar = Random(semilla)
        respuestas = []

        def responder(estado):
            assert len(respuestas) < len(OFICIOS)
            assert objetivo in estado["cands"]
            assert estado["cands"].isdisjoint(respuestas)
            respuesta = azar.choice(sorted(estado["cands"]))
            respuestas.append(respuesta)
            return respuesta

        pistas, intentos = partida(objetivo, responder, decir=lambda mensaje: None)

        assert 1 <= pistas <= len(ATRIBUTOS)
        assert intentos == len(respuestas)
        assert respuestas[-1] == objetivo
