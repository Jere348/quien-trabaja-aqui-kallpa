"""Pruebas de los manejadores Gradio y de la continuidad de la sesión."""

from copy import deepcopy
from importlib import import_module
from types import SimpleNamespace

import pytest

from backend import partida, voz
from ia_models.agente_id3 import OFICIOS


@pytest.fixture
def interfaz_local(monkeypatch, tmp_path):
    def impedir_sintesis(*argumentos, **opciones):
        pytest.fail("Una prueba intentó sintetizar voz con gTTS")

    ruta = tmp_path / "registro" / "partidas.csv"
    monkeypatch.setattr(partida, "REGISTRO", ruta)
    monkeypatch.setattr(voz, "gTTS", impedir_sintesis)
    monkeypatch.setenv("GRADIO_ANALYTICS_ENABLED", "False")
    return import_module("frontend.juego"), ruta


@pytest.mark.parametrize("caso", ["tachada", "inexistente", "sin_oficio", "terminada"])
def test_elegir_ignora_jugadas_invalidas_sin_cambiar_el_estado(interfaz_local, caso):
    juego, registro = interfaz_local
    estado, objetivo, _, _, _, _, sesion, _ = juego.nueva_partida(None)
    otro_oficio = next(oficio for oficio in OFICIOS if oficio != objetivo)
    if caso == "tachada":
        estado, objetivo, _, _, _, _, sesion, _ = juego.elegir(
            estado, objetivo, sesion, SimpleNamespace(oficio=otro_oficio)
        )
        evento = SimpleNamespace(oficio=otro_oficio)
    elif caso == "inexistente":
        evento = SimpleNamespace(oficio="oficio inexistente")
    elif caso == "sin_oficio":
        evento = SimpleNamespace()
    else:
        estado, objetivo, _, _, _, _, sesion, _ = juego.elegir(
            estado, objetivo, sesion, SimpleNamespace(oficio=objetivo)
        )
        assert objetivo is None
        evento = SimpleNamespace(oficio=otro_oficio)

    estado_previo = deepcopy(estado)
    sesion_previa = deepcopy(sesion)
    registro_previo = registro.read_bytes() if registro.exists() else None

    assert juego.elegir(estado, objetivo, sesion, evento) == (juego.gr.skip(),) * 8
    assert estado == estado_previo
    assert sesion == sesion_previa
    assert (registro.read_bytes() if registro.exists() else None) == registro_previo


def test_elegir_respuesta_incorrecta_tacha_y_da_otra_pista(interfaz_local):
    juego, _ = interfaz_local
    estado, objetivo, _, _, _, _, sesion, _ = juego.nueva_partida(None)
    pistas_previas = estado["dadas"].copy()
    respuesta = next(oficio for oficio in OFICIOS if oficio != objetivo)

    salida = juego.elegir(estado, objetivo, sesion, SimpleNamespace(oficio=respuesta))

    assert isinstance(salida, tuple)
    assert len(salida) == 8
    estado, objetivo_actual, panel, tablero, _, dicho, sesion, _ = salida
    assert objetivo_actual == objetivo
    assert estado["fallos"] == 1
    assert estado["malos"] == [respuesta]
    assert respuesta not in estado["cands"]
    assert pistas_previas < estado["dadas"]
    assert estado["dadas"] - pistas_previas == {estado["pista"]}
    assert f'data-o="{respuesta}" disabled' in tablero
    assert f"No es {respuesta.upper()}." in panel
    assert dicho[:2] == [f"No es {respuesta}.", "¡Intenta otra vez!"]
    assert sesion["historial"] == []


def test_doce_partidas_completas_de_una_sesion_no_repiten_oficio(interfaz_local):
    juego, _ = interfaz_local
    sesion = None
    objetivos = []

    for _ in range(12):
        estado, objetivo, _, _, _, _, sesion, _ = juego.nueva_partida(sesion)
        objetivos.append(objetivo)
        _, pendiente, _, _, _, _, sesion, _ = juego.elegir(
            estado, objetivo, sesion, SimpleNamespace(oficio=objetivo)
        )
        assert pendiente is None

    assert len(objetivos) == len(set(objetivos)) == 12
    assert set(objetivos) == set(OFICIOS)
    assert sesion["historial"] == [0] * 12
    assert sesion["bolsa"] == []


def test_nivel_de_apoyo_sube_en_la_misma_sesion_tras_varios_fallos(interfaz_local):
    juego, _ = interfaz_local
    estado, objetivo, _, _, _, _, sesion, informe = juego.nueva_partida(None)
    assert estado["apoyo"] == 1
    assert "Apoyo medio" in informe
    apoyos = []

    for fallos in (0, 0, 3, 3):
        respuestas = [oficio for oficio in OFICIOS if oficio != objetivo][:fallos]
        for respuesta in respuestas:
            estado, objetivo, _, _, _, _, sesion, _ = juego.elegir(
                estado, objetivo, sesion, SimpleNamespace(oficio=respuesta)
            )
        _, pendiente, _, _, _, _, sesion, _ = juego.elegir(
            estado, objetivo, sesion, SimpleNamespace(oficio=objetivo)
        )
        assert pendiente is None
        estado, objetivo, _, _, _, _, sesion, informe = juego.nueva_partida(sesion)
        apoyos.append(estado["apoyo"])

    assert sesion["historial"] == [0, 0, 3, 3]
    assert apoyos == [0, 0, 1, 2]
    assert "Apoyo alto" in informe
