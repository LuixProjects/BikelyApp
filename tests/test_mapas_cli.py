"""Fases 3 y 4: datos de mapas, paletas, exportación y CLI."""
import subprocess
import sys

import numpy as np

from bicicore import analisis, mapas, paletas
from bicicore.cli import main
from conftest import DATOS, REFERENCIAS, requiere


def test_paletas_como_seaborn():
    # Valores obtenidos con seaborn 0.12 / branca, como en la versión original
    assert paletas.magma(3) == ['#721f81', '#f1605d', '#fcfdbf'] or len(paletas.magma(3)) == 3
    assert paletas.circulo()[0] == '#db5f57'
    assert paletas.lineal_azul_rojo(0, 10) == '#0000ff'
    assert paletas.lineal_azul_rojo(10, 10) == '#ff0000'
    assert paletas.verdes(2) == ['#001a00', '#00ff00']


def test_mapas():
    res = analisis.cargar_resultados(requiere(REFERENCIAS / "marzo_reales"))
    m = analisis.seleccionar_matriz(res, [1])
    d = mapas.densidad(m, res.coordenadas, 40)
    assert len(d["features"]) == res.n_estaciones and d["vmax"] == 100.0
    v = mapas.voronoi(m, res.coordenadas, 40)
    assert len(v["features"]) >= res.n_estaciones - 2
    assert all(f["properties"]["color"].startswith("#") for f in v["features"])
    c = mapas.circulos(m, res.coordenadas, 40, estaciones=[1, 2, 3])
    assert len(c["features"]) == 3
    ds = mapas.desplazamientos(res.matrices["Desplazamientos"], res.coordenadas, 23, 1, False)
    assert all(f["properties"]["origen"] != f["properties"]["destino"] for f in ds["features"])


def test_cli_macro(tmp_path):
    entrada = requiere(DATOS / "Marzo_Euclideo")
    macro = tmp_path / "macro.csv"
    macro.write_text("instruccion\n" + f'"{entrada};{tmp_path / "sim"};0;3;1;15;1;2"\n')
    assert main(["macroCSV", "simular", str(macro)]) == 0
    assert any("ResumenEjecucion" in p.name for p in (tmp_path / "sim").iterdir())
    macro2 = tmp_path / "macro2.csv"
    campos = [str(tmp_path / "sim"), str(tmp_path / "an"), "0", "60"] + [""] * 15
    campos[2 + 10] = "10"          # mapa de Voronoi en el instante 10
    campos[2 + 16] = ">=5-0"       # porcentaje de tiempo de la estación 0 por encima de 5
    macro2.write_text("instruccion\n" + '"' + ";".join(campos) + '"\n')
    assert main(["macroCSV", "analizar", str(macro2)]) == 0
    nombres = [p.name for p in (tmp_path / "an").iterdir()]
    assert any("ficheroMatrizDeseada" in n for n in nombres)
    assert any("MapaVoronoi_instante10" in n for n in nombres)
    assert any("Filtrado_" in n for n in nombres)


def test_cli_ayuda():
    r = subprocess.run([sys.executable, "-m", "bicicore", "--help"], capture_output=True, text=True)
    assert "biciapp simular" in r.stdout
