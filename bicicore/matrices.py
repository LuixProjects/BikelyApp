"""Estructuras de las matrices de salida (equivalentes a Data_matrix y Desplazamientos_matrix)."""
import numpy as np
import pandas as pd

from .constantes import COLUMNAS_DESPLAZAMIENTOS


def columnas_estaciones(n):
    return ['UTempDelta'] + ['estacion' + str(i) for i in range(n)]


def sumar_por_instante(df: pd.DataFrame) -> pd.DataFrame:
    """Equivale a ``df.groupby("UTempDelta", as_index=False).sum()`` tal como lo calculaba pandas 1.5.

    Se reimplementa para obtener exactamente los mismos números en cualquier versión de pandas: suma
    compensada de Kahan, fila a fila y en el orden original (como ``group_add`` de pandas 1.5). Con la
    matriz vacía, pandas 1.5 solo conservaba la columna UTempDelta.
    """
    if df.empty:
        return pd.DataFrame(columns=[df.columns[0]])
    claves = df.iloc[:, 0].to_numpy()
    grupos, etiquetas = np.unique(claves, return_inverse=True)
    columnas = {df.columns[0]: grupos}
    for c in df.columns[1:]:
        v = df[c].to_numpy()
        if np.issubdtype(v.dtype, np.integer) or v.dtype == bool:
            acc = np.zeros(len(grupos), dtype=np.int64)
            np.add.at(acc, etiquetas, v.astype(np.int64))
            columnas[c] = acc
        else:
            columnas[c] = _kahan_por_grupo(v.astype(np.float64), etiquetas, len(grupos))
    return pd.DataFrame(columnas)


def _kahan_por_grupo(v, etiquetas, n):
    suma = [0.0] * n
    comp = [0.0] * n
    # Solo hace falta recorrer los valores distintos de cero: sumar 0.0 no cambia ni la suma ni la compensación
    # cuando ambas son cero, pero sí puede cambiarlas si no lo son, así que se recorre todo lo que pandas recorría.
    for lab, val in zip(etiquetas.tolist(), v.tolist()):
        if val != val:  # NaN: pandas lo omite
            continue
        y = val - comp[lab]
        t = suma[lab] + y
        comp[lab] = t - suma[lab] - y
        suma[lab] = t
    return np.array(suma)


class DataMatrix:
    def __init__(self, n, dataframe: pd.DataFrame = None):
        columnas = columnas_estaciones(n)
        if dataframe is None or dataframe.empty:
            self.matrix = pd.DataFrame(columns=columnas)
        else:
            dataframe.columns = columnas
            self.matrix = dataframe
        self.n = n
        self.lista = []
        self._todas_float = False
        self._candidatas = set()

    def add_row(self, row, candidata=None):
        """``candidata``: índice de la única columna de la fila cuyo valor no es un ``int`` de Python (o "todas").

        Sirve para dar a cada columna el mismo tipo que daba pandas al inferirlo de la lista de filas, sin pagar
        la inferencia de las ~2000 columnas (la mitad del tiempo de la simulación): solo las columnas candidatas
        pasan por la inferencia de pandas; el resto son enteros.
        """
        if candidata is not None:
            if candidata == "todas":
                self._todas_float = True
            else:
                self._candidatas.add(candidata)
        self.lista.append(row)

    def add_row_position(self, position, row, candidata=None):
        if len(self.lista) > position:
            if candidata == "todas":
                self._todas_float = True
            elif candidata is not None:
                self._candidatas.add(candidata)
            self.lista[position] = row
        else:
            self.add_row(row, candidata)

    def create_Dataframe(self):
        columnas = columnas_estaciones(self.n)
        if isinstance(self.lista, np.ndarray) or len(self.lista) == 0 or self._todas_float:
            self.matrix = pd.DataFrame(self.lista, columns=columnas)
            return
        a = np.array(self.lista, dtype=np.float64)
        datos = {}
        for j, c in enumerate(columnas):
            if j in self._candidatas:
                datos[c] = pd.Series([r[j] for r in self.lista]).to_numpy()
            else:
                datos[c] = a[:, j].astype(np.int64)
        self.matrix = pd.DataFrame(datos, columns=columnas)

    def colapsarEnUTempDelta(self):
        self.matrix = sumar_por_instante(self.matrix)


class DesplazamientosMatrix:
    def __init__(self, dataframe: pd.DataFrame = None):
        self.columnas = list(COLUMNAS_DESPLAZAMIENTOS)
        if dataframe is None or dataframe.empty:
            self.matrix = pd.DataFrame(columns=self.columnas)
        else:
            dataframe.columns = self.columnas
            self.matrix = dataframe
        self.lista = []

    def add_row(self, row):
        self.lista.append(row)

    def create_Dataframe(self):
        self.matrix = pd.DataFrame(self.lista, columns=self.columnas)
