"""Consultas sobre una matriz estaciones x tiempo (port de Backend/Manipuladores/Filtrador.py)."""
import operator
from itertools import compress

import pandas as pd

from .util import dia_a_delta

OPERADORES = {">=": (operator.ge, "MAYIGUAL"), "<=": (operator.le, "MENIGUAL"), ">": (operator.gt, "MAY"),
              "<": (operator.lt, "MEN"), "==": (operator.eq, "IGUAL"), "=": (operator.eq, "IGUAL")}


def obtener_operador(texto: str):
    """'>=80' -> (operator.ge, '80', 'MAYIGUAL'). Mismo criterio que EjecutadorCMD.__obtenerOperador."""
    for simbolo in (">=", "<=", ">", "<", "==", "="):
        if simbolo in texto:
            op, nombre = OPERADORES[simbolo]
            return op, texto.replace(simbolo, ""), nombre
    return operator.ge, texto, "MAYIGUAL"


class Filtrador:
    def __init__(self, datos: pd.DataFrame, u_temporal):
        self.datos = datos
        self.uTemporal = u_temporal

    def estaciones_superiores_a_valor(self, valor, veces, dia, operador=operator.ge):
        """Estaciones que cumplen la condición más de ``veces`` % de las unidades temporales de un día."""
        ini, fin = dia_a_delta(dia, dia, self.uTemporal)
        filtrado = self.datos.loc[self.datos[self.datos.columns[0]].between(ini, fin)].iloc[:, 1:]
        n = filtrado.shape[0]
        cumple = operador(filtrado, valor)
        necesario = n * veces / 100
        cond = (cumple.sum() > necesario).to_list()
        return list(compress(range(len(cond)), cond))

    def estaciones_superiores_a_valor_en_dias(self, valor, veces, dias, dias_perdon=0, operador=operator.ge):
        """Como la anterior, pero para todos los días indicados, permitiendo ``dias_perdon`` excepciones."""
        indices = list(range(0, self.datos.shape[1] - 1))
        contador = [0] * (self.datos.shape[1] - 1)
        eliminar = []
        for d in dias:
            aux = self.estaciones_superiores_a_valor(valor, veces, d, operador)
            for j in indices:
                if j not in aux:
                    if contador[j] >= dias_perdon:
                        if j not in eliminar:
                            eliminar.append(j)
                    else:
                        contador[j] += 1
        eliminar.sort(reverse=True)
        for i in eliminar:
            del indices[i]
        return indices

    def horas_con_porcentaje_estaciones(self, valor, porcentaje_estaciones, operador=operator.ge):
        """Unidades temporales en las que al menos un % de estaciones cumple la condición."""
        d = self.datos.iloc[:, 1:]
        suma = operador(d, valor).sum(axis=1)
        minimo = porcentaje_estaciones * d.shape[1] / 100
        cond = (suma >= minimo).to_list()
        return list(compress(range(len(cond)), cond))

    def porcentaje_tiempo_estaciones(self, valor, estaciones, operador=operator.ge):
        """% del tiempo en que TODAS las estaciones indicadas cumplen la condición."""
        d = self.datos.iloc[:, 1:].iloc[:, estaciones]
        cond = operador(d, valor).sum(axis=1) == len(estaciones)
        return cond.sum() * 100 / len(cond)

    # Nombres originales, por compatibilidad
    consultarEstacionesSuperioresAUnValor = estaciones_superiores_a_valor
    consultarEstacionesSuperioresAUnValorEnVariosDias = estaciones_superiores_a_valor_en_dias
    consultarHorasEstacionesSuperioresAUnValor = horas_con_porcentaje_estaciones
    consultarPorcentajeTiempoEstacionSuperiorAUnValor = porcentaje_tiempo_estaciones
