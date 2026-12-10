"""Funciones auxiliares de tiempo, nombres de fichero y relleno (equivalentes a Backend/Auxiliares)."""
import datetime
import io
import math

import numpy as np
import pandas as pd


def formato_numero(x):
    """str() de Python, igual que la versión original al construir nombres y resúmenes."""
    return str(x)


def nombre_fichero(nombre, extension, delta, stress, coste, ahora=None):
    ahora = ahora or datetime.datetime.now()
    return (ahora.strftime("%Y%m%d_%H%M%S") + "_" + nombre + "D" + str(delta) + "S" + str(stress) + "C" + str(coste)
            + "." + extension)


def dia_a_delta(dia_comienzo, dia_final, delta):
    """Índices (inicio, final) de las unidades temporales de un rango de días (auxiliar_tiempo.diaToDelta)."""
    delta_dia = (60 / delta) * 24
    indice_comienzo = dia_comienzo * delta_dia
    indice_final = (dia_final * delta_dia) + delta_dia - 1
    if indice_final < 0:
        return delta_dia, delta_dia
    return indice_comienzo, indice_final


def rellenar_con_0(matriz: np.ndarray, delta):
    """Completa con filas de ceros hasta tener días completos (auxiliaresCalculos.rellenarCon0)."""
    dias = matriz.shape[0] / (24 * (60 / delta))
    if not dias.is_integer():
        necesarias = (math.trunc(dias) + 1) * 24 * (60 / delta)
        for _ in range(int(abs(matriz.shape[0] - necesarias))):
            matriz = np.vstack((matriz, np.zeros((1, matriz.shape[1]))))
        if not (matriz.shape[0] / (24 * (60 / delta))).is_integer():
            raise ValueError("Error al completar las deltas con ceros.")
    return matriz


def rellenar_filas_matriz(matriz: pd.DataFrame, deltas_max):
    """Añade filas a cero para que existan todas las unidades temporales 0..deltas_max."""
    nueva = matriz.set_index(matriz.columns[0])
    nueva = nueva.reindex(range(deltas_max + 1), fill_value=0).copy()
    return nueva.reset_index()


def ida_y_vuelta_csv(array) -> np.ndarray:
    """Escribe y vuelve a leer un array como CSV, igual que hacía el programa original entre pasos."""
    texto = pd.DataFrame(array).to_csv(index=False)
    from .fuentes import leer_csv
    return leer_csv(io.BytesIO(texto.encode())).to_numpy(), texto


def parse_lista_enteros(texto, sep=";"):
    if texto is None:
        return None
    if isinstance(texto, (list, tuple)):
        return [int(x) for x in texto]
    texto = str(texto).strip()
    if texto in ("", "_"):
        return None
    return [int(x) for x in texto.replace(",", sep).split(sep) if x.strip() != ""]
