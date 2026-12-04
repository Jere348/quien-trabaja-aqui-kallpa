"""Pruebas del MDP, los niveles de apoyo y la simulación con semilla."""

from itertools import combinations
from random import Random

import pytest

from ia_models.agente_id3 import ATRIBUTOS, OFICIOS, nuevo_estado
from ia_models.entorno import (
    MAX_TURNOS,
    MIRA_BIEN,
    PERFILES,
    Jugador,
    acciones,
    clave,
    costo,
    nivel_apoyo,
    partida_simulada,
    politica_aleatoria,
)


def test_acciones_respeta_todas_las_combinaciones_de_pistas_dadas():
    for cantidad in range(len(ATRIBUTOS) + 1):
        for dadas in combinations(ATRIBUTOS, cantidad):
            disponibles = acciones({"dadas": set(dadas)})
            pendientes = set(ATRIBUTOS) - set(dadas)
            esperadas = (pendientes - {"lugar"}) or pendientes or {MIRA_BIEN}

            assert set(disponibles) == esperadas
            assert len(disponibles) == len(esperadas)


@pytest.mark.parametrize(
    ("historial", "apoyo_esperado"),
    [
        ([], 1),
        ([0], 0),
        ([0, 0, 1], 0),
        ([0, 1], 1),
        ([0, 1, 1], 1),
        ([1, 1, 2], 1),
        ([1, 2], 2),
        ([1, 2, 2], 2),
        ([8, 8, 0, 0, 1], 0),
        ([0, 0, 1, 2, 2], 2),
    ],
)
def test_nivel_apoyo_con_umbrales_inclusivos_y_ventana_de_tres(historial, apoyo_esperado):
    assert nivel_apoyo(historial) == apoyo_esperado


@pytest.mark.parametrize(("fallos", "fallos_en_clave"), [(0, 0), (2, 2), (3, 3), (8, 3)])
def test_clave_limita_fallos_y_conserva_el_resto_del_estado(fallos, fallos_en_clave):
    estado = {"dadas": {"ropa", "vehiculo"}, "fallos": fallos, "apoyo": 2}

    assert clave(estado, "médico") == (
        "médico",
        frozenset({"ropa", "vehiculo"}),
        fallos_en_clave,
        2,
    )


@pytest.mark.parametrize(
    ("accion", "costo_esperado"),
    [
        ("ropa", -1),
        ("vehiculo", -1),
        ("trabaja_con", -1),
        ("herramienta", -4),
        ("lugar", -4),
        (MIRA_BIEN, -5),
    ],
)
def test_costo_de_cada_accion(accion, costo_esperado):
    assert costo(accion) == costo_esperado


@pytest.mark.parametrize("acierta", [True, False], ids=["acierto_inmediato", "agota_turnos"])
def test_partida_simulada_suma_recompensas_y_notifica_el_fin(monkeypatch, acierta):
    objetivo = "médico"
    perfil = PERFILES["apoyo alto"]
    pasos = []

    def responder(jugador, malos):
        if acierta:
            return objetivo
        return min(set(OFICIOS) - malos - {objetivo})

    def registrar_paso(estado, accion, recompensa, siguiente, opciones):
        pasos.append((estado, accion, recompensa, siguiente, opciones))

    monkeypatch.setattr(Jugador, "responder", responder)

    resultado = partida_simulada(
        lambda estado, objetivo: acciones(estado)[0],
        perfil,
        Random(34),
        apoyo=2,
        objetivo=objetivo,
        al_paso=registrar_paso,
    )

    assert resultado["intentos"] == len(pasos) == (1 if acierta else MAX_TURNOS)
    assert resultado["resuelta"] is acierta
    assert resultado["fallos"] == (0 if acierta else MAX_TURNOS)
    assert resultado["retorno"] == pytest.approx(sum(paso[2] for paso in pasos))
    assert pasos[0][0] == clave(nuevo_estado() | {"apoyo": 2}, objetivo)
    assert pasos[-1][3:] == (None, None)
    for actual, posterior in zip(pasos, pasos[1:]):
        assert actual[3] == posterior[0]
        assert posterior[1] in actual[4]


def test_partida_simulada_repite_resultado_y_transiciones_con_la_misma_semilla():
    def simular(semilla):
        pasos = []
        resultado = partida_simulada(
            politica_aleatoria(Random(semilla)),
            PERFILES["apoyo alto"],
            Random(semilla),
            al_paso=lambda *paso: pasos.append(paso),
        )
        return resultado, pasos

    assert simular(2026) == simular(2026)
