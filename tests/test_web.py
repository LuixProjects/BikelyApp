"""Fachada JSON de la webapp (bicicore.web): mismos resultados que el original."""
import io
import json

import pandas as pd
import pytest

from bicicore import web
from conftest import REFERENCIAS, requiere
from test_analisis import iguales


@pytest.fixture(scope="module")
def ref():
    return requiere(REFERENCIAS / "analisis")


@pytest.fixture(scope="module")
def cargado():
    carpeta = requiere(REFERENCIAS / "marzo_reales")
    info = json.loads(web.cargar_resultados({p.name: p.read_bytes() for p in carpeta.iterdir()}))
    return info


@pytest.mark.parametrize("nombre,ids,restar,delta,media", [
    ("deseada_ocup", [0], False, None, True), ("media60_kms", [2, 3], False, 60, True),
    ("acum60_pet_res", [4, 5, 10], False, 60, False), ("acum1440_resta", [0, 6], True, 1440, False)])
def test_preparar(cargado, ref, nombre, ids, restar, delta, media):
    web.preparar(json.dumps({"ids": ids, "restar": restar, "delta_nuevo": delta, "media": media}))
    iguales(pd.read_csv(io.StringIO(web.matriz_csv())), ref / f"{nombre}.csv")


def test_mapas_filtros_y_graficas(cargado, ref):
    assert cargado["n_estaciones"] == 260 and len(cargado["estaciones"]) == 260
    web.preparar(json.dumps({"ids": [1], "delta_nuevo": 60, "media": True}))
    for tipo, n in [("densidad", 260), ("circulos", 260), ("voronoi", 259)]:
        assert len(json.loads(web.mapa(tipo, 10, "{}"))["features"]) == n
    esperado = json.loads((ref / "analisis.json").read_text())
    r = json.loads(web.filtrar("horas_valor", json.dumps({"condicion": ">=90", "porcentaje": 10})))
    assert r["resultado"] == esperado["filtro3"]
    r = json.loads(web.filtrar("estaciones_valor", json.dumps({"condicion": ">=80", "veces": 10, "dia": 3})))
    assert r["resultado"] == esperado["filtro1"]
    g = json.loads(web.grafica("media", json.dumps({"estacion": 3, "dias": [0, 1]})))
    assert len(g["y"]) == 24
    iguales(pd.read_csv(io.StringIO(web.entropia_resultados())), ref / "entropia.csv")


def test_simular_desde_la_web(tmp_path):
    import zipfile
    from comparar import diferencias
    from conftest import DATOS
    ref = requiere(REFERENCIAS / "marzo_reales_coste2_dias")
    datos = requiere(DATOS / "Marzo_Reales")
    z, info = web.simular({p.name: p.read_bytes() for p in datos.iterdir() if p.is_file()},
                          json.dumps({"delta": 15, "coste_andar": 2, "stress": 0, "tipo_stress": 3, "dias": [1, 2, 3]}))
    zipfile.ZipFile(io.BytesIO(z)).extractall(tmp_path)
    assert diferencias(tmp_path, ref) == []
    assert json.loads(info)["info"]["n_estaciones"] == 260


def test_analisis_completo_y_lote(cargado):
    import zipfile
    o = {"matrices": "1", "delta_media": "60", "grafica_media_estacion": "3-1;2", "mapa_voronoi": "5",
         "filtro_horas_valor": ">=90;10"}
    z, info = web.analizar_opciones(json.dumps(o))
    nombres = zipfile.ZipFile(io.BytesIO(z)).namelist()
    assert any("ficheroMatrizDeseada" in n for n in nombres) and any("MapaVoronoi" in n for n in nombres)
    lote = "cabecera\nent;sal;0;60;_;3-1\nent;sal;1;_;_;_;_;_;_;_;_;_;4\n"
    z, info = web.analizar_lote(lote)
    nombres = zipfile.ZipFile(io.BytesIO(z)).namelist()
    assert any(n.startswith("fila1/") for n in nombres) and any(n.startswith("fila2/MapaVoronoi") or
                                                                  "fila2/" in n and "Voronoi" in n for n in nombres)


def test_ficheros_y_conversion_a_60(cargado):
    import zipfile
    nombres = [f["nombre"] for f in json.loads(web.resultados_ficheros())]
    assert any("Resumen" in n for n in nombres) and len(nombres) >= 17
    assert sorted(zipfile.ZipFile(io.BytesIO(web.resultados_zip())).namelist()) == sorted(nombres)
    assert web.resultado_fichero(nombres[0])
    web.preparar(json.dumps({"ids": [1]}))  # delta 15
    with pytest.raises(ValueError):
        web.grafica("media", json.dumps({"estacion": 3, "dias": [0]}))
    a = json.loads(web.grafica("media", json.dumps({"estacion": 3, "dias": [0, 1], "convertir_a_60": True})))
    web.preparar(json.dumps({"ids": [1], "delta_nuevo": 60, "media": True}))
    b = json.loads(web.grafica("media", json.dumps({"estacion": 3, "dias": [0, 1]})))
    assert a["y"] == b["y"]
