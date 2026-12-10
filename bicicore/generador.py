"""Generador estadístico de deltas (port de OperacionesDeltas/SimuladorDeltasEstadistico.py).

Crea una matriz de deltas sintética a partir de los histogramas de peticiones de una matriz real.
``semilla`` hace reproducible la generación.
"""
import math
import random

import numpy as np
import pandas as pd

from . import agrupador
from .util import dia_a_delta


class GeneradorDeltas:
    def __init__(self, matriz_deltas: pd.DataFrame, delta, semilla=None):
        self.matrizDeltas = matriz_deltas.iloc[1:, :]
        self.primerMov = matriz_deltas.iloc[0, :]
        self.nEstaciones = matriz_deltas.shape[1]
        self.deltaTime = delta
        self.rng = random.Random(semilla)
        self.np_rng = np.random.RandomState(semilla)

    def _ruleta(self, pesos):
        p = np.array(pesos)
        p = p / p.sum()
        return self.np_rng.choice(range(len(p)), p=p)

    @staticmethod
    def separar_coger_soltar(m: pd.DataFrame):
        soltar = m[m > 0].fillna(0)
        coger = abs(m[m < 0].fillna(0))
        return soltar, coger

    def por_horas(self, dias):
        """Método "por horas": usa el histograma de cada hora concreta de la matriz original."""
        por_hora = round(60 / self.deltaTime)
        soltar, coger = self.separar_coger_soltar(self.matrizDeltas)
        soltar = soltar.reset_index(drop=True)
        coger = coger.reset_index(drop=True)
        soltar.insert(0, 'Utemporal', pd.Series(range(len(soltar))))
        coger.insert(0, 'Utemporal', pd.Series(range(len(coger))))
        cero = pd.DataFrame([0] * len(coger.columns), index=coger.columns).transpose()
        soltar = pd.concat([cero, soltar], ignore_index=True)
        coger = pd.concat([cero, coger], ignore_index=True)
        soltar_h = agrupador.colapsar_acumulacion(soltar, self.deltaTime, 60)
        coger_h = agrupador.colapsar_acumulacion(coger, self.deltaTime, 60)
        generadas = [self.primerMov.to_list()]
        for dia in dias:
            for hora in range(24):
                i = 24 * dia + hora
                n_hora = (soltar_h.iloc[i, 1:] + coger_h.iloc[i, 1:]).sum()
                h_coger = coger_h.iloc[i, 1:].tolist()
                h_soltar = soltar_h.iloc[i, 1:].tolist()
                for _ in range(por_hora):
                    if n_hora != 0:
                        p_coger = coger_h.iloc[i, 1:].sum() / n_hora
                        por_delta = round(n_hora / por_hora)
                    else:
                        p_coger, por_delta = 0, 0
                    fila = [0] * self.nEstaciones
                    for _ in range(por_delta):
                        if self.rng.uniform(0, 1) < p_coger:
                            fila[self._ruleta(h_coger)] -= 1
                        else:
                            fila[self._ruleta(h_soltar)] += 1
                    generadas.append(fila)
        return pd.DataFrame(generadas)

    def periodo_total(self, dias):
        """Método "ruleta": usa el histograma medio de cada hora de todo el periodo."""
        soltar, coger = self.separar_coger_soltar(self.matrizDeltas)
        s_col = self.colapsar_matriz(soltar, self.deltaTime)
        c_col = self.colapsar_matriz(coger, self.deltaTime)
        generadas = [self.primerMov.to_list()]
        por_hora = int(60 / self.deltaTime)
        for _ in range(dias):
            for hora in range(24):
                h_coger, h_soltar = c_col[hora], s_col[hora]
                p_coger = h_coger.sum() / (h_coger.sum() + h_soltar.sum())
                n_hora = h_coger.sum() + h_soltar.sum()
                por_delta = round(n_hora / por_hora)
                for _ in range(por_hora):
                    fila = [0] * self.nEstaciones
                    for _ in range(por_delta):
                        if self.rng.uniform(0, 1) < p_coger:
                            fila[self._ruleta(h_coger)] -= 1
                        else:
                            fila[self._ruleta(h_soltar)] += 1
                    generadas.append(fila)
        return pd.DataFrame(generadas)

    def colapsar_matriz(self, m: pd.DataFrame, delta):
        """Colapsa la matriz a un día medio (24 x estaciones)."""
        hora_delta = 60 / delta
        n = m.shape[1]
        dias = math.trunc((m.shape[0] / hora_delta) / 24)
        res = np.array([[0.0] * n] * 24)
        for dia in range(dias):
            ini, _ = dia_a_delta(dia, dia, delta)
            for hora in range(24):
                a = int(hora_delta * hora + ini)
                b = int(a + hora_delta)
                res[hora] += (m.iloc[a:b].sum()) / dias
        return res


def generar(matriz_deltas: pd.DataFrame, delta, dias, metodo="ruleta", semilla=None):
    """metodo: 'ruleta' (periodo total, opción 1 de la CLI original) o 'horas'."""
    g = GeneradorDeltas(matriz_deltas, delta, semilla)
    if metodo in ("ruleta", 1, "1", "periodo_total"):
        return g.periodo_total(int(dias))
    return g.por_horas(list(range(int(dias))))
