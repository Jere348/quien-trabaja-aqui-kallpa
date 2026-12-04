"""Pruebas de lectura, estimación y propuesta de calibración."""
import csv
import json
from datetime import date

import pytest

from ia_models import calibrar, entorno
from ia_models.agente_id3 import OFICIOS


def escribir_registro(ruta, filas, campos):
    """Escribe un registro de prueba con las columnas indicadas."""
    with ruta.open("w", newline="", encoding="utf-8") as archivo:
        salida = csv.writer(archivo)
        salida.writerow(campos)
        salida.writerows(filas)


@pytest.mark.parametrize("columnas_opcionales", [False, True])
def test_leer_tablero_y_valor(tmp_path, columnas_opcionales):
    ruta = tmp_path / "partidas.csv"
    fila = ("2026-12-03", "sesion", 1, "medio", "médico", "vehiculo", "enfermero", 0, 1)
    if columnas_opcionales:
        escribir_registro(ruta, [fila + (3, "médico|enfermero")], calibrar.CAMPOS)
    else:
        escribir_registro(ruta, [fila], calibrar.CAMPOS[:9])

    turno, = calibrar.leer(ruta)
    assert turno["tablero"] == ({"médico", "enfermero"} if columnas_opcionales else set(OFICIOS))
    assert turno["tarjetas"] == (3 if columnas_opcionales else None)
    assert turno["valor"] == "ninguno"
    assert turno["acierto"] == 0
    assert turno["fallos"] == 1


def test_reconstruir_tachados_por_sesion_y_partida(tmp_path):
    ruta = tmp_path / "partidas.csv"
    escribir_registro(ruta, [
        ("2026-12-03", "a", 1, "medio", "médico", "ropa", "policía", 0, 1),
        ("2026-12-03", "b", 1, "medio", "médico", "ropa", "cartero", 0, 1),
        ("2026-12-03", "a", 1, "medio", "médico", "mira_bien", "veterinario", 0, 2),
        ("2026-12-03", "a", 1, "medio", "médico", "lugar", "médico", 1, 2),
        ("2026-12-03", "a", 2, "alto", "médico", "ropa", "médico", 1, 0),
        ("2026-12-03", "b", 1, "medio", "médico", "lugar", "médico", 1, 1),
    ], calibrar.CAMPOS[:9])

    turnos = calibrar.leer(ruta)
    assert [turno["tachados"] for turno in turnos] == [
        set(), set(), {"policía"}, {"policía", "veterinario"}, set(), {"cartero"},
    ]
    assert turnos[2]["valor"] is None


def test_estimar_momentos(tmp_path):
    ruta = tmp_path / "partidas.csv"
    tablero = "médico|enfermero|policía|bombero"
    escribir_registro(ruta, [
        ("2026-12-03", "a", 1, "medio", "médico", "lugar", "enfermero", 0, 1, 4, tablero),
        ("2026-12-03", "a", 1, "medio", "médico", "lugar", "policía", 0, 2, 4, tablero),
        ("2026-12-03", "a", 1, "medio", "médico", "mira_bien", "médico", 1, 2, 1, tablero),
        ("2026-12-03", "a", 2, "medio", "médico", "ropa", "médico", 1, 0, 3, tablero),
        ("2026-12-03", "a", 3, "alto", "médico", "vehiculo", "bombero", 0, 1, 3, tablero),
        ("2026-12-03", "a", 4, "bajo", "médico", "vehiculo", "médico", 1, 0, 3, "médico|enfermero"),
    ], calibrar.CAMPOS)

    por_pista, por_apoyo = calibrar.estimar(calibrar.leer(ruta))
    assert por_pista["lugar"] == (pytest.approx(1 / 7), 2)
    assert por_pista["ropa"] == (1.0, 1)
    assert por_pista["vehiculo"] == (0.0, 1)
    assert por_pista["herramienta"] == (None, 0)
    assert "mira_bien" not in por_pista
    assert por_apoyo == {"medio": (pytest.approx(11 / 23), 3), "alto": (0.0, 1), "bajo": (None, 0)}


def test_sintetico_autonomo(tmp_path, monkeypatch):
    """Admite siete puntos por despiste, pistas previas y variación muestral."""
    autonomo = entorno.PERFILES["autónomo"]
    assert autonomo["dificultad"] == 1
    monkeypatch.setattr(entorno, "PERFILES", {"autónomo": autonomo})
    ruta = tmp_path / "autonomo.csv"

    calibrar.generar_sintetico(ruta, sesiones=1000, semilla=12)
    turnos = calibrar.leer(ruta)
    por_pista, _ = calibrar.estimar(turnos)
    tasa, cantidad = por_pista["herramienta"]
    assert len({turno["sesion"] for turno in turnos}) == 1000
    assert cantidad >= 500
    assert tasa == pytest.approx(entorno.MODELO["comprension"]["herramienta"], abs=0.07)


def test_escribir_solo_la_propuesta(tmp_path, monkeypatch, capsys):
    origen_real = calibrar.DATOS / "modelo_jugador.json"
    datos_originales = origen_real.read_bytes()
    origen = tmp_path / origen_real.name
    origen.write_bytes(datos_originales)
    monkeypatch.setattr(calibrar, "DATOS", tmp_path)
    ruta = tmp_path / "partidas.csv"
    filas = [
        ("2026-12-03", "a", partida, "medio", "médico", "ropa", "médico", 1, 0)
        for partida in range(1, 31)
    ] + [
        ("2026-12-03", "b", partida, "medio", "médico", "lugar", "médico", 1, 0)
        for partida in range(1, 30)
    ]
    escribir_registro(ruta, filas, calibrar.CAMPOS[:9])

    calibrar.principal([str(ruta), "--escribir"])

    destino = tmp_path / "modelo_jugador_calibrado.json"
    esperado = json.loads(datos_originales)
    esperado["comprension"]["ropa"] = 1.0
    esperado["calibracion"] = {
        "fecha": date.today().isoformat(),
        "n": dict.fromkeys(calibrar.ATRIBUTOS, 0) | {"ropa": 30, "lugar": 29},
    }
    assert json.loads(destino.read_text(encoding="utf-8")) == esperado
    assert origen.read_bytes() == origen_real.read_bytes() == datos_originales
    assert str(destino) in capsys.readouterr().out
