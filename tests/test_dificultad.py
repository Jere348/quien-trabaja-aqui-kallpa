"""Pruebas del selector de dificultad y tableros reducidos."""
import csv
import random
from types import SimpleNamespace

import gradio as gr
import pytest

from backend import partida
from frontend import juego
from ia_models.agente_id3 import ATRIBUTOS, OFICIOS, dar_pista, evaluar, nuevo_estado
from ia_models import entorno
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
def test_simulacion_termina_siempre_con_tableros_reducidos(tamano, monkeypatch):
    """La simulación con tableros de 4 y 6 tarjetas termina, resuelve todo y solo responde dentro del tablero."""
    original = entorno.Jugador.responder

    def vigilado(jugador, malos):
        respuesta = original(jugador, malos)
        assert len(jugador.tablero) == tamano
        assert respuesta in jugador.tablero
        return respuesta

    monkeypatch.setattr(entorno.Jugador, "responder", vigilado)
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


def test_partida_abandonada_no_comparte_numero_con_la_siguiente(monkeypatch, tmp_path):
    """Si se cambia la dificultad a mitad de partida, la nueva ronda tiene otro número en el registro."""
    destino = tmp_path / "partidas.csv"
    monkeypatch.setattr(partida, "REGISTRO", destino)
    est, objetivo, _, _, _, sesion = partida.iniciar_partida(None, tamano=12)
    otro = next(o for o in est["tablero"] if o != objetivo)
    partida.procesar_eleccion(est, objetivo, sesion, otro)
    est, objetivo, _, _, _, sesion = partida.iniciar_partida(sesion, tamano=4)
    partida.procesar_eleccion(est, objetivo, sesion, objetivo)

    with destino.open(newline="", encoding="utf-8") as archivo:
        filas = list(csv.DictReader(archivo))
    assert [f["partida"] for f in filas] == ["1", "2"]
    assert [f["tarjetas"] for f in filas] == ["12", "4"]


def test_toque_de_un_tablero_anterior_no_cuenta_en_la_partida_nueva(monkeypatch, tmp_path):
    """Un toque que llega con el número de una partida anterior se ignora."""
    monkeypatch.setattr(partida, "REGISTRO", tmp_path / "partidas.csv")
    salida = juego.nueva_partida(None, "12")
    salida = juego.nueva_partida(salida[6], "6")
    est, objetivo, sesion = salida[0], salida[1], salida[6]
    vieja = SimpleNamespace(oficio=objetivo, partida=est["partida"] - 1)
    assert juego.elegir(est, objetivo, sesion, vieja) == (gr.skip(),) * 8
    actual = SimpleNamespace(oficio=objetivo, partida=est["partida"])
    assert juego.elegir(est, objetivo, sesion, actual)[1] is None


def test_el_servidor_no_publica_el_registro_de_partidas():
    """Solo los pictogramas son descargables; el registro anónimo no se expone en la versión web."""
    from rutas import DATOS, REGISTRO
    assert str(DATOS) not in juego.ARCHIVOS_PUBLICOS
    assert not any(str(REGISTRO).startswith(p) for p in juego.ARCHIVOS_PUBLICOS)
