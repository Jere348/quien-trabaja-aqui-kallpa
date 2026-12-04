"""Pruebas del caché de voz y del registro CSV de turnos."""

import csv
from base64 import b64decode
from datetime import datetime
from re import search

import pytest

from backend import partida, voz

CABECERA = [
    "fecha", "sesion", "partida", "apoyo", "objetivo", "pista", "respuesta", "acierto", "fallos", "tarjetas", "tablero"]


@pytest.fixture
def audio_local(monkeypatch):
    def impedir_sintesis(*argumentos, **opciones):
        pytest.fail("Una prueba intentó sintetizar voz con gTTS")

    monkeypatch.setattr(voz, "gTTS", impedir_sintesis)
    return voz


@pytest.fixture
def archivo_registro(monkeypatch, tmp_path):
    ruta = tmp_path / "registro" / "partidas.csv"
    monkeypatch.setattr(partida, "REGISTRO", ruta)
    return ruta


def test_voz_recupera_mp3_cacheados_y_devuelve_none_si_no_existen(audio_local):
    ruta = audio_local.voz("¡Muy bien!", sintetizar=False)

    assert ruta is not None
    assert ruta.is_file()
    assert ruta.suffix == ".mp3"
    assert audio_local.voz("  ¡MUY BIEN!  ", sintetizar=False) == ruta
    assert audio_local.voz("El colibrí inventó un oficio en Marte.", sintetizar=False) is None


def test_sonido_sin_frases_devuelve_cadena_vacia(audio_local):
    assert audio_local.sonido([]) == ""


def test_sonido_codifica_en_base64_las_frases_cacheadas_en_orden(audio_local):
    frases = ["¡Muy bien!", "¡Intenta otra vez!"]
    html = audio_local.sonido(frases)
    fuente = search(r'src="data:audio/mpeg;base64,([^"]+)"', html)

    assert html.startswith("<audio ")
    assert fuente is not None
    mp3 = b64decode(fuente[1], validate=True)
    assert mp3
    assert mp3 == b"".join(audio_local.voz(frase, sintetizar=False).read_bytes() for frase in frases)


def test_registro_escribe_una_cabecera_y_una_fila_por_turno(archivo_registro):
    sesion = {"id": "sesión-prueba", "historial": [1], "bolsa": ["médico"]}
    estado, objetivo, _, _, _, sesion = partida.iniciar_partida(sesion)
    primera_pista = estado["pista"]

    fallo = partida.procesar_eleccion(estado, objetivo, sesion, "enfermero")
    segunda_pista = estado["pista"]
    acierto = partida.procesar_eleccion(estado, objetivo, sesion, objetivo)

    assert fallo["acierto"] is False
    assert acierto["acierto"] is True
    with archivo_registro.open(newline="", encoding="utf-8") as archivo:
        filas = list(csv.reader(archivo))

    assert filas[0] == CABECERA
    assert [fila[1:] for fila in filas[1:]] == [
        ["sesión-prueba", "2", "medio", "médico", primera_pista, "enfermero", "0", "1", "12", "|".join(partida.LISTA)],
        ["sesión-prueba", "2", "medio", "médico", segunda_pista, "médico", "1", "1", "12", "|".join(partida.LISTA)],
    ]
    for fila in filas[1:]:
        datetime.strptime(fila[0], "%Y-%m-%d %H:%M:%S")


def test_registro_agrega_cabecera_a_un_archivo_vacio(archivo_registro):
    archivo_registro.parent.mkdir()
    archivo_registro.touch()
    sesion = {"id": "sesión-prueba", "historial": []}
    estado = {"apoyo": 1, "pista": "ropa", "fallos": 0}

    partida.registrar(sesion, estado, "médico", "médico", True)

    with archivo_registro.open(newline="", encoding="utf-8") as archivo:
        assert next(csv.reader(archivo)) == CABECERA


def test_registro_conserva_un_archivo_con_columnas_antiguas_y_empieza_otro(archivo_registro):
    archivo_registro.parent.mkdir()
    archivo_registro.write_text("fecha,sesion,partida\n2026-11-01,a,1\n", encoding="utf-8")
    sesion = {"id": "s", "historial": [], "bolsa": ["médico"]}
    estado, objetivo, _, _, _, sesion = partida.iniciar_partida(sesion)

    partida.procesar_eleccion(estado, objetivo, sesion, objetivo)

    antiguos = [r for r in archivo_registro.parent.glob("partidas_*.csv")]
    assert len(antiguos) == 1
    assert antiguos[0].read_text(encoding="utf-8").startswith("fecha,sesion,partida\n")
    with archivo_registro.open(newline="", encoding="utf-8") as archivo:
        assert next(csv.reader(archivo)) == CABECERA
