"""Ejecuta la simulación con el código original (sin GUI) replicando EjecutadorCMD.simularCMD."""
import sys, os, time
from os.path import join
legacy = sys.argv[1]; sys.path.insert(0, legacy); os.chdir(legacy)
import pandas as pd
from Backend import Constantes
from Backend.Auxiliares import auxiliar_ficheros, Extractor
from Backend.GuardarCargarDatos import GuardarCargarMatrices
from bike_simulator5 import bike_simulator5

import random
rutaEntrada, rutaSalida, comando_stress, tipoStress, coste, delta = sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), float(sys.argv[6]), int(sys.argv[7])
dias = sys.argv[8] if len(sys.argv) > 8 else "_"
seed = int(sys.argv[9]) if len(sys.argv) > 9 else 0
random.seed(seed)
if '+' in comando_stress:
    estaciones_stress = list(map(int, comando_stress.split('+')[1].split(';'))); stress = float(comando_stress.split('+')[0])
else:
    stress = float(comando_stress); estaciones_stress = 'All'
os.makedirs(rutaSalida, exist_ok=True)
Constantes.DELTA_TIME = delta; Constantes.COSTE_ANDAR = coste; Constantes.PORCENTAJE_ESTRES = stress; Constantes.RUTA_SALIDA = rutaSalida
ficheros, ficheros_distancia = GuardarCargarMatrices.cargarDatosParaSimular(rutaEntrada)
if dias != "_":
    d = list(map(int, dias.split(";")))
    p = join(rutaSalida, auxiliar_ficheros.formatoArchivo("Extraccion_" + str(d), "csv"))
    Extractor.extraerDias(ficheros[0], delta, d, p, mantenerPrimeraFila=True)
    ficheros[0] = p
if stress > 0:
    f1 = join(rutaSalida, auxiliar_ficheros.formatoArchivo("Dstress", "csv"))
    Extractor.extraerStressAplicado(ficheros[0], f1, stress, tipoStress=tipoStress, listaEstaciones=estaciones_stress)
    f2 = join(rutaSalida, auxiliar_ficheros.formatoArchivo("Tendencias_stress", "csv"))
    Extractor.extraerStressAplicado(ficheros[5], f2, stress, tipoStress=tipoStress, listaEstaciones=estaciones_stress)
    ficheros[0] = f1; ficheros[5] = f2
t = time.time()
bs = bike_simulator5()
a, b, c, dd, cap, coor = bs.load_data(directorios=ficheros, directorios_DiastanciasAndarBicicleta=ficheros_distancia)
coste_, m = bs.evaluate_solution(cap, c, dd, a, b)
print("segundos simulación:", round(time.time() - t, 1))
resumen = auxiliar_ficheros.hacerResumenMatricesSalida(m)
auxiliar_ficheros.guardarMatricesEnFicheros(m, resumen, rutaSalida)
pd.DataFrame(Constantes.COORDENADAS).to_csv(join(rutaSalida, "coordenadas.csv"), index=False)
print(resumen)
pd.read_csv(ficheros[1]).to_csv(join(rutaSalida, "capacidades.csv"), index=False)
