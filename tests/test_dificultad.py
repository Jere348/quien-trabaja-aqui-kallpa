"""Pruebas del selector de dificultad y tableros reducidos."""
import csv
import random
from types import SimpleNamespace

import gradio as gr
import pytest

from backend import partida
from frontend import juego
from ia_models.agente_id3 import ATRIBUTOS, OFICIOS, dar_pista, evaluar, nuevo_estado
from ia_models.entorno import MAX_TURNOS, PERFILES, politica_id3, sesion_simulada
from ia_models.q_learning import cargar, politica_q


@pytest.mark.parametrize("tamano", [4, 6])
def test_tableros_contienen_objetivo_y_sin_repetidos(tamano):
    """Los tableros de 4 y 6 tarjetas incluyen al objetivo, no repiten y respetan el orden original."""
    sesion = None
    for _ in range(24):
        est, objetivo, _, _, _, sesion = partida.iniciar_partida(sesion, tamano=tamano)
        tab = est["tablero"]
        assert len(tab) == tamano
        assert len(set(tab)) == tamano
        assert objetivo in tab
        assert tab == [o for o in partida.LISTA if o in tab]
        assert est["cands"] <= set(tab)


@pytest.mark.parametrize("tamano", [4, 6])
def test_agente_nunca_deja_candidatos_fuera_del_tablero(tamano):
    """Ni ID3 ni Q-Learning dejan candidatos fuera del tablero reducido."""
    rng = random.Random(42)
    Q = cargar()
    politicas = [None]
    if Q:
        politicas.append(politica_q(Q, rng=random.Random(7)))

    for pol in politicas:
        for objetivo in OFICIOS:
            otros = [o for o in OFICIOS if o != objetivo]
            tab = [objetivo, *rng.sample(otros, tamano - 1)]
            permitidos = set(tab)
            est = nuevo_estado(tab) | {"apoyo": 1}
            assert est["cands"] == permitidos
            for _ in range(len(ATRIBUTOS) + 1):
                dar_pista(est, objetivo, pol)
                assert est["cands"] <= permitidos
                assert objetivo in est["cands"]
                errores = sorted(est["cands"] - {objetivo})
                if errores:
                    evaluar(est, objetivo, errores[0])
                    assert est["cands"] <= permitidos


def test_elegir_ignora_oficio_fuera_del_tablero(monkeypatch, tmp_path):
    """elegir ignora clics sobre oficios que no pertenecen al tablero activo."""
    monkeypatch.setattr(partida, "REGISTRO", tmp_path / "partidas.csv")
    est, objetivo, _, _, _, _, sesion, _ = juego.nueva_partida(None, tamano=4)
    fuera = next(o for o in partida.LISTA if o not in est["tablero"])
    salida = juego.elegir(est, objetivo, sesion, SimpleNamespace(oficio=fuera))
    assert len(salida) == 8
    assert all(x == gr.skip() for x in salida)
    assert est["malos"] == []
    assert est["fallos"] == 0


@pytest.mark.parametrize("tamano", [4, 6])
def test_simulacion_termina_siempre_con_tableros_reducidos(tamano):
    """La simulación con tableros de 4 y 6 tarjetas termina y resuelve todas las partidas."""
    Q = cargar()
    politicas = [politica_id3]
    if Q:
        politicas.append(politica_q(Q, rng=random.Random(11)))

    for pol in politicas:
        rng = random.Random(123)
        for perfil in PERFILES.values():
            for _ in range(20):
                resultados = sesion_simulada(pol, perfil, rng, tamano=tamano)
                for r in resultados:
                    assert r["resuelta"] is True
                    assert 1 <= r["intentos"] <= min(tamano, MAX_TURNOS)


def test_registro_csv_incluye_tarjetas_y_tablero(monkeypatch, tmp_path):
    """El registro CSV guarda las columnas tarjetas y tablero al final de cada fila."""
    destino = tmp_path / "partidas.csv"
    monkeypatch.setattr(partida, "REGISTRO", destino)
    est, objetivo, _, _, _, sesion = partida.iniciar_partida(None, tamano=6)
    res = partida.procesar_eleccion(est, objetivo, sesion, objetivo)
    assert res["acierto"] is True
    with destino.open(encoding="utf-8") as f:
        filas = list(csv.reader(f))
    assert filas[0][-2:] == ["tarjetas", "tablero"]
    assert filas[1][-2] == "6"
    assert filas[1][-1].split("|") == est["tablero"]


def test_registro_no_rompe_si_falla_escritura(monkeypatch):
    """Si el archivo de registro no puede escribirse, el turno continúa sin lanzar error."""
    class RutaSoloLectura:
        @property
        def parent(self):
            return self

        def mkdir(self, exist_ok=False):
            raise PermissionError("solo lectura")

        def exists(self):
            return False

        def open(self, *args, **kwargs):
            raise PermissionError("solo lectura")

    monkeypatch.setattr(partida, "REGISTRO", RutaSoloLectura())
    est, objetivo, _, _, _, sesion = partida.iniciar_partida(None, tamano=4)
    res = partida.procesar_eleccion(est, objetivo, sesion, objetivo)
    assert res["acierto"] is True
    assert len(sesion["historial"]) == 1
