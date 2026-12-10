"""Estadísticas horarias por estación (port de estadisticasOcupacionHorarias, sin SQL ni matplotlib).

Cada función devuelve los datos de la gráfica (listas de valores); dibujarlas es cosa de la interfaz
(web: Plotly.js; CLI: matplotlib, si está instalado).
"""
import numpy as np
import pandas as pd

from . import agrupador
from .util import dia_a_delta


class Estadisticas:
    def __init__(self, matriz: pd.DataFrame, delta):
        self.matriz = matriz
        self.delta = delta

    def _filas(self, matriz, delta, dia):
        ini, fin = dia_a_delta(dia, dia, delta)
        t = matriz.iloc[:, 0]
        return matriz[(t >= ini) & (t <= fin)]

    def _array_sql(self, df):
        """Imita el array que devolvía la consulta SQL: índice + columnas, con el tipo que daba numpy."""
        filas = [[i] + list(r) for i, r in zip(df.index.tolist(), df.itertuples(index=False, name=None))]
        return np.array(filas)

    def horas_estacion(self, estacion, dias, media=True):
        """Valores por hora (24) de una estación, sumados o promediados en los días indicados."""
        horas = np.array([0] * 24)
        col = "estacion" + str(estacion)
        for d in dias:
            sel = self._filas(self.matriz, self.delta, d)
            vals = np.transpose(np.array([[v] for v in sel[col].tolist()]))[0] if len(sel) else np.array([])
            horas = horas + vals
        if media:
            horas = horas / len(dias)
        return horas

    def ocupacion_todas_estaciones(self, dias, estaciones=None, media=True):
        """Valor medio (o total) de cada estación en los días indicados."""
        n = self.matriz.shape[1] - 1
        lista = np.array([0] * n)
        for d in dias:
            arr = self._array_sql(self._filas(self.matriz, self.delta, d))
            if media:
                lista = lista + np.sum(arr[:, 2:], axis=0) / 24
            else:
                lista = lista + np.sum(arr[:, 2:], axis=0)
        if media:
            lista = lista / len(dias)
        if estaciones is not None:
            lista = np.array(lista)[estaciones].tolist()
        return lista

    # --- Gráficas (devuelven diccionarios listos para dibujar) ---

    def grafica_media_estacion(self, estacion, dias):
        return {"tipo": "barras", "x": list(range(24)), "y": _lista(self.horas_estacion(estacion, dias)),
                "eje_x": "hora", "eje_y": "valor", "titulo": f"Media de la estación {estacion}"}

    def grafica_acumulada_estacion(self, estacion, dias):
        horas = np.array([0] * 24)
        for d in dias:
            horas = horas + self.horas_estacion(estacion, [d])
        return {"tipo": "barras", "x": list(range(24)), "y": _lista(horas), "eje_x": "hora", "eje_y": "valor",
                "titulo": f"Acumulado de la estación {estacion}"}

    def grafica_todas_estaciones(self, dias, frecuencia=True, media=True, estaciones=None):
        valores = self.ocupacion_todas_estaciones(dias, estaciones=estaciones, media=media)
        valores = _lista(valores)
        if frecuencia:
            cuentas, bordes = np.histogram(valores, bins=30)
            return {"tipo": "histograma", "valores": valores, "cuentas": cuentas.tolist(),
                    "bordes": bordes.tolist(), "eje_x": "valor", "eje_y": "frecuencia",
                    "titulo": "Histograma de valores de las estaciones"}
        return {"tipo": "barras", "x": list(range(len(valores))), "y": valores, "eje_x": "estación",
                "eje_y": "valor", "titulo": "Valor de cada estación"}

    def grafica_comparar_estaciones(self, estaciones, dias_por_estacion, media=True):
        series = []
        for e, dias in zip(estaciones, dias_por_estacion):
            nombre = f"Estación {e}" + (f" días {list(dias)}" if len(dias) <= 4 else "")
            series.append({"nombre": nombre, "y": _lista(self.horas_estacion(e, dias, media))})
        return {"tipo": "lineas", "x": list(range(24)), "series": series, "eje_x": "hora", "eje_y": "valor",
                "titulo": "Comparación de estaciones"}

    def grafica_comparar_matrices(self, matriz2: pd.DataFrame, delta2, estaciones1, estaciones2, media=True):
        """Compara estaciones de esta matriz con estaciones de otra (p. ej. la matriz personalizada)."""
        if delta2 != 60:
            matriz2 = agrupador.colapsar_media(matriz2, delta2, 60) if media else \
                agrupador.colapsar_acumulacion(matriz2, delta2, 60)
        dias1 = list(range(0, int(self.matriz.shape[0] / (24 * (60 / self.delta)))))
        dias2 = list(range(0, int(matriz2.shape[0] / 24)))
        otra = Estadisticas(matriz2, 60)
        series = [{"nombre": f"Estación {e} (matriz 1)", "y": _lista(self.horas_estacion(e, dias1, media))}
                  for e in estaciones1]
        series += [{"nombre": f"Estación {e} (matriz 2)", "y": _lista(otra.horas_estacion(e, dias2, media))}
                   for e in estaciones2]
        return {"tipo": "lineas", "x": list(range(24)), "series": series, "eje_x": "hora", "eje_y": "valor",
                "titulo": "Comparación de matrices"}


def _lista(v):
    return [float(x) for x in np.asarray(v, dtype=float).tolist()]
