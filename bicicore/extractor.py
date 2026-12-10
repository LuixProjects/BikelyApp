"""Extracción de días y aplicación de estrés sobre una matriz de deltas (Backend/Auxiliares/Extractor)."""
import random

import numpy as np

from .util import dia_a_delta, rellenar_con_0


def extraer_dias(matriz: np.ndarray, delta, dias, mantener_primera_fila=False):
    origen = rellenar_con_0(matriz, delta)
    dias = list(dias)
    if mantener_primera_fila and dias[0] != 0:
        dias.insert(0, 0)
    filas = []
    for d in dias:
        ini, fin = dia_a_delta(d, d, delta)
        bloque = origen[int(ini):int(fin + 1), :]
        for j in range(bloque.shape[0]):
            filas.append(bloque[j, :])
    return filas, dias


def aplicar_stress(matriz: np.ndarray, stress, tipo_stress=3, estaciones=None, rng: random.Random = None):
    """Tipo 1: solo el estado inicial (bicicletas). Tipo 2: solo peticiones. Tipo 3: todo.

    Por cada movimiento se tira un dado y, si sale menor que ``stress``, se añade un movimiento más en el mismo
    sentido. ``rng`` permite fijar una semilla para obtener resultados reproducibles.
    """
    rng = rng or random.Random()
    salida = matriz.copy()
    comienzo, fin = 0, len(matriz)
    if tipo_stress == 1:
        comienzo, fin = 0, 0
    if tipo_stress == 2:
        comienzo, fin = 1, len(matriz)
    estaciones = list(range(len(matriz[0]))) if estaciones in (None, "All", "all") else list(estaciones)
    for row in range(len(matriz)):
        for est in estaciones:
            mov = matriz[row, est]
            if stress > 0 and comienzo <= row <= fin:
                for _ in range(int(abs(mov))):
                    if rng.uniform(0, 1) < stress:
                        if mov > 0:
                            salida[row, est] += 1
                        else:
                            salida[row, est] -= 1
    return salida
