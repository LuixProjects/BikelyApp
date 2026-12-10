"""Genera referencias de análisis con el código original: matrices agregadas, filtros, estadísticas,
generador estadístico (con semilla), resta de carpetas y entropía. Uso:
    python tools/legacy_analisis.py LEGACY CARPETA_RESULTADOS CARPETA_RESULTADOS_2 DATOS SALIDA
"""
import json, os, random, shutil, sys
from os.path import join
legacy, res1, res2, datos, salida = sys.argv[1:6]
sys.path.insert(0, legacy)
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
from Backend import Constantes
from Backend.Auxiliares import auxiliaresCalculos
from Backend.GuardarCargarDatos import GuardarCargarMatrices
from Backend.Manipuladores import Agrupador
from Backend.Manipuladores.Filtrador import Filtrador
from Backend.estadisticasOcupacionHorarias import estadisticasOcupacionHorarias
from Backend.OperacionesDeltas.SimuladorDeltasEstadistico import SimuladorDeltasEstadistico

os.makedirs(salida, exist_ok=True)
out = {}
matrices, resumen = GuardarCargarMatrices.cargarSimulacionesParaAnalisis(res1)
L = Constantes.LISTA_MATRICES

def deseada(ids, op=1):
    m = matrices[L[ids[0]]].matrix
    for i in ids[1:]:
        m = Agrupador.agruparMatrices(m, matrices[L[i]].matrix) if op == 1 else Agrupador.sustraerMatrices(m, matrices[L[i]].matrix)
    return auxiliaresCalculos.rellenarFilasMatrizDeseada(m, matrices[Constantes.OCUPACION].matrix.shape[0] - 1)

casos = {"ocup": ([0], 1), "kms": ([2, 3], 1), "pet_res": ([4, 5, 10], 1), "resta": ([0, 6], -1), "nores": ([6], 1)}
for nombre, (ids, op) in casos.items():
    m = deseada(ids, op)
    m.to_csv(join(salida, f"deseada_{nombre}.csv"), index=False)
    Agrupador.colapsarDeltasMedia(m, 15, 60).to_csv(join(salida, f"media60_{nombre}.csv"), index=False)
    Agrupador.colapsarDeltasAcumulacion(m, 15, 60).to_csv(join(salida, f"acum60_{nombre}.csv"), index=False)
    Agrupador.colapsarDeltasAcumulacion(m, 15, 1440).to_csv(join(salida, f"acum1440_{nombre}.csv"), index=False)

# Filtros sobre ocupación relativa por horas (media)
rel = Agrupador.colapsarDeltasMedia(deseada([1]), 15, 60)
f = Filtrador(rel, 60)
import operator
out["filtro1"] = [int(x) for x in f.consultarEstacionesSuperioresAUnValor(80.0, 10, 3, operator.ge)]
out["filtro1b"] = [int(x) for x in f.consultarEstacionesSuperioresAUnValor(5.0, 20, 0, operator.lt)]
out["filtro2"] = [int(x) for x in f.consultarEstacionesSuperioresAUnValorEnVariosDias(80.0, 10, list(range(30)), diasPerdon=3, operador=operator.ge)]
out["filtro3"] = [int(x) for x in f.consultarHorasEstacionesSuperioresAUnValor(90, 10, operator.ge)]
out["filtro4"] = float(f.consultarPorcentajeTiempoEstacionSuperiorAUnValor(50, [0, 1, 2], operator.ge))
f15 = Filtrador(deseada([1]), 15)
out["filtro1_15"] = [int(x) for x in f15.consultarEstacionesSuperioresAUnValor(80.0, 10, 3, operator.ge)]

# Estadísticas (datos, sin dibujar)
oc = Agrupador.colapsarDeltasMedia(deseada([0]), 15, 60)
e = estadisticasOcupacionHorarias(oc, 60, crearFigure=False)
out["horas_est5"] = e.getInformacionDiaEnHorasEstacion(5, [0, 1, 2]).tolist()
out["horas_est5_suma"] = e.getInformacionDiaEnHorasEstacion(5, [0, 1, 2], media=False).tolist()
out["todas_media"] = np.asarray(e.getOcupacionTodasEstaciones(list(range(10)))).tolist()
out["todas_suma"] = np.asarray(e.getOcupacionTodasEstaciones([3, 4], media=False)).tolist()
out["todas_sel"] = np.asarray(e.getOcupacionTodasEstaciones([3, 4], listaEstaciones=[1, 7, 9])).tolist()
acum = np.array([0] * 24)
for d in [0, 1, 2]:
    acum = acum + e.getInformacionDiaEnHorasEstacion(7, [d])
out["acum_est7"] = acum.tolist()
json.dump(out, open(join(salida, "analisis.json"), "w"))

# Generador estadístico (sembrado)
deltas = pd.read_csv([join(datos, x) for x in os.listdir(datos) if "deltas" in x][0])
for metodo in ("ruleta", "horas"):
    random.seed(3); np.random.seed(3)
    g = SimuladorDeltasEstadistico(deltas, 15)
    r = g.simularDatosEstadisticos_PeriodoTotal(2) if metodo == "ruleta" else g.simularDatosEstadisticos_Horas([0, 1])
    r.to_csv(join(salida, f"generador_{metodo}.csv"), index=False)

# Resta de carpetas
Constantes.DELTA_TIME = 15; Constantes.PORCENTAJE_ESTRES = 0.0; Constantes.COSTE_ANDAR = 1
os.makedirs(join(salida, "resta"), exist_ok=True)
import types, importlib.util, shutil
src = open(join(legacy, "Frontend", "EjecutadorCMD.py")).read()
ini = src.index("def restarDirectorios"); fin = src.index("'''", ini)
ns = {"Constantes": Constantes, "auxiliar_ficheros": __import__("Backend.Auxiliares.auxiliar_ficheros", fromlist=["x"]),
      "shutil": shutil, "join": join, "np": np, "pd": pd, "Agrupador": Agrupador}
exec(src[ini:fin], ns)
ns["restarDirectorios"]([0, 0, res1, res2, join(salida, "resta")])

# Entropía (Script_Entropia.py)
import math
cap = pd.read_csv([join(datos, x) for x in os.listdir(datos) if "capacidades" in x][0])
datosOc = matrices[Constantes.OCUPACION].matrix.copy()
nuevos = datosOc.copy()
def formulaEntropia(b, c):
    h = c - b
    if b == 0 or c == 0 or h == 0:
        return 0
    return -(b / c * math.log2(b / c) + h / c * math.log2(h / c))
for j in range(1, datosOc.shape[1]):
    capacidad = cap.iloc[j - 1, 0]
    nuevos.iloc[:, j] = datosOc.iloc[:, j].apply(lambda x: formulaEntropia(x, capacidad))
nuevos.to_csv(join(salida, "entropia.csv"), index=False)
print("ok")
