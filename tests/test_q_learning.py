"""Pruebas de persistencia, selección de acciones y entrenamiento de Q-Learning."""

from random import Random

import pytest

from ia_models.agente_id3 import nuevo_estado
from ia_models.entorno import (
    MIRA_BIEN,
    PERFILES,
    acciones,
    clave,
    medir,
    politica_aleatoria,
    politica_id3,
)
from ia_models.q_learning import cargar, entrenar, guardar, politica_q


def test_guardar_y_cargar_conservan_la_tabla_a_tres_decimales(tmp_path):
    ruta = tmp_path / "tabla.json"
    tabla = {
        ("médico", frozenset(), 0, 1): {"ropa": 0.0, "trabaja_con": 1.125},
        ("médico", frozenset({"vehiculo", "ropa"}), 2, 0): {"herramienta": -3.125},
        ("policía", frozenset({"ropa"}), 3, 2): {},
    }

    guardar(tabla, ruta=ruta, semilla=7)

    assert cargar(ruta) == tabla


def test_guardar_redondea_a_tres_decimales_sin_cambiar_la_mejor_accion(tmp_path):
    ruta = tmp_path / "tabla.json"
    clave = ("médico", frozenset(), 0, 1)
    tabla = {clave: {"ropa": 1.23456, "vehiculo": 1.2301}}

    guardar(tabla, ruta=ruta)
    cargada = cargar(ruta)

    assert cargada[clave] == pytest.approx(tabla[clave], abs=5e-4)
    assert max(cargada[clave], key=cargada[clave].get) == "ropa"


def test_cargar_devuelve_none_si_no_existe_el_archivo(tmp_path):
    assert cargar(tmp_path / "ausente.json") is None


def test_politica_q_ignora_acciones_invalidas_aunque_tengan_mejor_valor():
    objetivo = "médico"
    estado = nuevo_estado() | {"dadas": {"ropa"}, "apoyo": 1}
    tabla = {
        clave(estado, objetivo): {
            "ropa": 100,
            "lugar": 99,
            MIRA_BIEN: 98,
            "vehiculo": 2,
            "trabaja_con": 1,
        }
    }
    politica = politica_q(tabla, rng=Random(31))

    assert politica(estado, objetivo) == "vehiculo"


def test_politica_q_recurre_a_id3_en_un_estado_desconocido():
    estado = nuevo_estado() | {"fallos": 2, "apoyo": 1}
    objetivo = "médico"
    politica = politica_q({}, rng=Random(31))

    assert politica(estado, objetivo) == politica_id3(estado, objetivo) == "herramienta"


@pytest.mark.xfail(
    reason="El respaldo ID3 puede elegir lugar mientras quedan otras acciones",
    strict=True,
    raises=AssertionError,
)
def test_politica_q_respeta_acciones_validas_tambien_en_estados_desconocidos():
    estado = nuevo_estado() | {
        "cands": {"médico"},
        "dadas": {"ropa", "herramienta"},
        "fallos": 1,
        "apoyo": 1,
    }
    politica = politica_q({}, rng=Random(31))

    assert politica(estado, "médico") in acciones(estado)


def test_politica_q_con_variedad_solo_elige_dentro_del_margen():
    estado = nuevo_estado() | {"apoyo": 1}
    objetivo = "médico"
    tabla = {
        clave(estado, objetivo): {
            "ropa": 2.0,
            "vehiculo": 1.75,
            "trabaja_con": 1.749,
            "herramienta": -1.0,
            "lugar": 100.0,
        }
    }
    politica = politica_q(tabla, variedad=0.25, rng=Random(71))

    assert {politica(estado, objetivo) for _ in range(40)} == {"ropa", "vehiculo"}


def test_entrenamiento_reproduce_tabla_e_historia_con_la_misma_semilla():
    parametros = dict(episodios=600, cada=300, evaluar_con=12, semilla=19)

    tabla, historia = entrenar(**parametros)

    assert tabla
    assert [punto["episodio"] for punto in historia] == [300, 600]
    assert (tabla, historia) == entrenar(**parametros)


def test_tabla_entregada_supera_a_la_politica_aleatoria_en_retorno_medio():
    tabla = cargar()
    assert tabla
    perfiles = list(PERFILES.values())
    semilla = 9

    aprendida = medir(politica_q(tabla, rng=Random(semilla)), perfiles, sesiones=12, semilla=semilla)
    aleatoria = medir(politica_aleatoria(Random(semilla)), perfiles, sesiones=12, semilla=semilla)

    assert aprendida["retorno"] > aleatoria["retorno"]
