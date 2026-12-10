"""Carga de resultados de simulación y preparación de la matriz a analizar.

Reproduce GuardarCargarMatrices.cargarSimulacionesParaAnalisis y la selección/agregación de matrices de
EjecutadorCMD.analizarCMD y de las ventanas de Mapa, Filtros y Estadísticas.
"""
import re
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

from . import agrupador
from . import constantes as C
from .fuentes import Fuente
from .matrices import DataMatrix, DesplazamientosMatrix
from .util import rellenar_filas_matriz


@dataclass
class Resultados:
    matrices: dict                      # nombre -> DataFrame
    resumen: list                       # valores de ResumenEjecucion (texto)
    coordenadas: np.ndarray             # [id, lat, lon]
    delta: float
    stress: float
    coste_andar: float  # OJO: la versión original leía aquí el 3er valor del resumen (km para coger bici);
                        # solo se usa para nombrar ficheros igual que antes.
    custom: Optional[pd.DataFrame] = None
    capacidades: Optional[np.ndarray] = None
    nombre: str = ""
    ficheros: dict = field(default_factory=dict)

    @property
    def n_estaciones(self):
        return self.matrices[C.OCUPACION].shape[1] - 1

    @property
    def n_instantes(self):
        return self.matrices[C.OCUPACION].shape[0]

    def resumen_dict(self):
        claves = ["delta", "stress", C.KMS_COGER_BICI, C.KMS_DEJAR_BICI, C.KMS_FICTICIOS_COGER,
                  C.KMS_FICTICIOS_DEJAR, C.PETICIONES_RESUELTAS_COGER_BICI, C.PETICIONES_RESUELTAS_SOLTAR_BICI,
                  C.PETICIONES_NORESUELTAS_COGER_BICI, C.PETICIONES_NORESUELTAS_SOLTAR_BICI,
                  C.PETICIONES_RESUELTAS_FICTICIAS_COGER_BICI, C.PETICIONES_RESUELTAS_FICTICIAS_DEJAR_BICI,
                  C.PETICIONES_NORESUELTAS_FICTICIAS_COGER_BICI, C.PETICIONES_NORESUELTAS_FICTICIAS_DEJAR_BICI]
        r = {}
        for k, v in zip(claves, self.resumen):
            try:
                r[k] = float(v)
            except ValueError:
                r[k] = None
        return r


def _buscar_matriz(f: Fuente, nombre):
    r = [n for n in f.nombres() if re.search(r"(^|_)" + nombre + r"_Resultado", n)]
    if not r:
        r = f.buscar(nombre)
    if not r:
        raise FileNotFoundError(f"Falta la matriz {nombre}")
    return r[0]


def cargar_resultados(origen) -> Resultados:
    """Lee una carpeta (o diccionario de ficheros) con la salida de una simulación."""
    f = Fuente(origen)
    resumen_n = f.buscar_uno("Resumen")
    resumen = f.texto(resumen_n).split(",")
    matrices, ficheros = {}, {"Resumen": resumen_n}
    for k in C.LISTA_MATRICES:
        n = _buscar_matriz(f, k)
        ficheros[k] = n
        df = f.csv(n)
        if k == C.DESPLAZAMIENTOS:
            matrices[k] = DesplazamientosMatrix(df).matrix
        else:
            matrices[k] = DataMatrix(df.shape[1] - 1, df).matrix
    coord_n = f.buscar_uno("coordenadas")
    coordenadas = f.csv(coord_n).to_numpy()
    custom = None
    custom_n = f.buscar_uno("Custom", obligatorio=False)
    if custom_n:
        c = f.csv(custom_n)
        custom = DataMatrix(c.shape[1] - 1, c).matrix
    capacidades = None
    cap_n = f.buscar_uno("capacidades", obligatorio=False)
    if cap_n:
        capacidades = f.csv(cap_n).to_numpy().ravel()
    return Resultados(matrices=matrices, resumen=resumen, coordenadas=coordenadas, delta=float(resumen[0]),
                      stress=float(resumen[1]) if resumen[1] else 0.0,
                      coste_andar=float(resumen[2]) if resumen[2] else 0.0,
                      custom=custom, capacidades=capacidades, nombre=f.nombre, ficheros=ficheros)


def cargar_matriz_custom(origen_csv) -> pd.DataFrame:
    from .fuentes import leer_csv
    c = leer_csv(origen_csv)
    return DataMatrix(c.shape[1] - 1, c).matrix


def seleccionar_matriz(res: Resultados, ids, restar=False, usar_custom=False):
    """Suma (o resta) las matrices indicadas por índice (posición en LISTA_MATRICES; -1 = matriz custom).

    Equivale a la "selección/agregación de matrices" de la versión original. Devuelve la matriz con todas
    las unidades temporales (rellenando con ceros las que faltan).
    """
    ids = list(ids)
    if -1 in ids:
        usar_custom = True
    if not usar_custom or res.custom is None:
        ids_m = [i for i in ids if i != -1]
        deseada = res.matrices[C.LISTA_MATRICES[ids_m[0]]]
        resto = ids_m[1:]
    else:
        deseada = res.custom
        resto = [i for i in ids if i != -1]
    for i in resto:
        otra = res.matrices[C.LISTA_MATRICES[i]]
        deseada = agrupador.sustraer_matrices(deseada, otra) if restar else agrupador.agrupar_matrices(deseada, otra)
    return rellenar_filas_matriz(deseada, res.matrices[C.OCUPACION].shape[0] - 1)


def cambiar_delta(matriz, delta_actual, delta_nuevo, media=True):
    """Agrupa la matriz en unidades temporales de ``delta_nuevo`` minutos (media o acumulado)."""
    if delta_nuevo is None or float(delta_nuevo) == float(delta_actual):
        return matriz
    if media:
        return agrupador.colapsar_media(matriz, delta_actual, delta_nuevo)
    return agrupador.colapsar_acumulacion(matriz, delta_actual, delta_nuevo)


def entropia(ocupacion: pd.DataFrame, capacidades) -> pd.DataFrame:
    """Matriz de entropía de cada estación (Script_Entropia.py): mide lo equilibrada que está entre bicis y huecos."""
    import math

    def formula(b, c):
        hueco = c - b
        if b == 0 or c == 0 or hueco == 0:
            return 0
        return -(b / c * math.log2(b / c) + hueco / c * math.log2(hueco / c))

    capacidades = np.asarray(capacidades).ravel()
    columnas = {ocupacion.columns[0]: ocupacion.iloc[:, 0].to_numpy()}
    for j in range(1, ocupacion.shape[1]):
        cap = capacidades[j - 1]
        columnas[ocupacion.columns[j]] = [formula(x, cap) for x in ocupacion.iloc[:, j].tolist()]
    return pd.DataFrame(columnas)
