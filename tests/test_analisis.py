"""Fase 2: agregación, filtros, estadísticas, generador, resta y entropía idénticos al original."""
import json
import operator
import re

import numpy as np
import pandas as pd
import pytest

from bicicore import agrupador, analisis, generador
from bicicore.estadisticas import Estadisticas
from bicicore.filtrador import Filtrador
from bicicore.fuentes import leer_csv
from bicicore.restar import restar_resultados
from conftest import DATOS, REFERENCIAS, requiere


@pytest.fixture(scope="module")
def ref():
    return requiere(REFERENCIAS / "analisis")


@pytest.fixture(scope="module")
def res():
    return analisis.cargar_resultados(requiere(REFERENCIAS / "marzo_reales"))


def iguales(df, ruta):
    esperado = pd.read_csv(ruta)
    obtenido = pd.read_csv(__import__("io").StringIO(df.to_csv(index=False)))
    assert list(obtenido.columns) == list(esperado.columns)
    assert obtenido.shape == esperado.shape
    assert np.array_equal(obtenido.to_numpy(dtype=float), esperado.to_numpy(dtype=float), equal_nan=True)


CASOS = {"ocup": ([0], False), "kms": ([2, 3], False), "pet_res": ([4, 5, 10], False), "resta": ([0, 6], True),
         "nores": ([6], False)}


@pytest.mark.parametrize("nombre", CASOS)
def test_seleccion_y_cambio_de_delta(nombre, res, ref):
    ids, restar = CASOS[nombre]
    m = analisis.seleccionar_matriz(res, ids, restar=restar)
    iguales(m, ref / f"deseada_{nombre}.csv")
    iguales(agrupador.colapsar_media(m, 15, 60), ref / f"media60_{nombre}.csv")
    iguales(agrupador.colapsar_acumulacion(m, 15, 60), ref / f"acum60_{nombre}.csv")
    iguales(agrupador.colapsar_acumulacion(m, 15, 1440), ref / f"acum1440_{nombre}.csv")


def test_filtros_y_estadisticas(res, ref):
    esperado = json.loads((ref / "analisis.json").read_text())
    rel = agrupador.colapsar_media(analisis.seleccionar_matriz(res, [1]), 15, 60)
    f = Filtrador(rel, 60)
    assert f.estaciones_superiores_a_valor(80.0, 10, 3, operator.ge) == esperado["filtro1"]
    assert f.estaciones_superiores_a_valor(5.0, 20, 0, operator.lt) == esperado["filtro1b"]
    assert f.estaciones_superiores_a_valor_en_dias(80.0, 10, list(range(30)), 3, operator.ge) == esperado["filtro2"]
    assert f.horas_con_porcentaje_estaciones(90, 10, operator.ge) == esperado["filtro3"]
    assert float(f.porcentaje_tiempo_estaciones(50, [0, 1, 2], operator.ge)) == esperado["filtro4"]
    f15 = Filtrador(analisis.seleccionar_matriz(res, [1]), 15)
    assert f15.estaciones_superiores_a_valor(80.0, 10, 3, operator.ge) == esperado["filtro1_15"]

    oc = agrupador.colapsar_media(analisis.seleccionar_matriz(res, [0]), 15, 60)
    e = Estadisticas(oc, 60)
    assert e.horas_estacion(5, [0, 1, 2]).tolist() == esperado["horas_est5"]
    assert e.horas_estacion(5, [0, 1, 2], media=False).tolist() == esperado["horas_est5_suma"]
    assert np.asarray(e.ocupacion_todas_estaciones(list(range(10)))).tolist() == esperado["todas_media"]
    assert np.asarray(e.ocupacion_todas_estaciones([3, 4], media=False)).tolist() == esperado["todas_suma"]
    assert e.ocupacion_todas_estaciones([3, 4], estaciones=[1, 7, 9]) == esperado["todas_sel"]
    assert e.grafica_acumulada_estacion(7, [0, 1, 2])["y"] == esperado["acum_est7"]


@pytest.mark.parametrize("metodo", ["ruleta", "horas"])
def test_generador(metodo, ref):
    carpeta = requiere(DATOS / "Marzo_Reales")
    deltas = leer_csv(next(carpeta.glob("*deltas*")))
    r = generador.generar(deltas, 15, 2, metodo=metodo, semilla=3)
    iguales(r, ref / f"generador_{metodo}.csv")


def test_restar(tmp_path, ref):
    restar_resultados(REFERENCIAS / "marzo_reales", REFERENCIAS / "capacidad21_reales", tmp_path)
    esperado = {re.sub(r"^\d+_\d+_", "", p.name): p for p in (ref / "resta").iterdir()}
    obtenido = {re.sub(r"^\d+_\d+_", "", p.name): p for p in tmp_path.iterdir()}
    assert set(esperado) == set(obtenido)
    for k in esperado:
        if k.endswith(".txt"):
            assert obtenido[k].read_text() == esperado[k].read_text()
        else:
            iguales(pd.read_csv(obtenido[k]), esperado[k])


def test_entropia(res, ref):
    cap = leer_csv(next(requiere(DATOS / "Marzo_Reales").glob("*capacidades*"))).to_numpy()
    iguales(analisis.entropia(res.matrices["Ocupacion_Original"], cap), ref / "entropia.csv")
