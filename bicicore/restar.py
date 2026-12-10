"""Diferencia entre dos carpetas de resultados (port de EjecutadorCMD.restarDirectorios)."""
import numpy as np
import pandas as pd

from . import agrupador
from . import constantes as C
from .fuentes import Fuente, Salida
from .util import nombre_fichero


def restar_resultados(origen1, origen2, destino=None, delta=15, stress=0.0, coste=1):
    """Resta, matriz a matriz, los resultados de ``origen2`` a los de ``origen1``.

    Los parámetros delta/stress/coste solo se usan para nombrar los ficheros, como en la versión original
    (que usaba los valores por defecto: D15S0.0C1).
    """
    f1, f2, salida = Fuente(origen1), Fuente(origen2), Salida(destino)
    nf = lambda n, e: nombre_fichero(n, e, delta, stress, coste)
    salida.escribir("Desplazamientos.csv", f1.bytes(f1.buscar_uno("Desplazamientos")))
    salida.escribir("coordenadas.csv", f1.bytes(f1.buscar_uno("coordenadas")))
    r1 = list(map(float, f1.texto(f1.buscar_uno("ResumenEjecucion")).split(",")))
    r2 = list(map(float, f2.texto(f2.buscar_uno("ResumenEjecucion")).split(",")))
    dif = (np.array(r1)[2:] - np.array(r2)[2:]).tolist()
    salida.escribir("DIFERENCIA_ResumenEjecucion.txt", str(r1[:2] + dif)[1:-1])
    c1, c2 = f1.buscar_uno("capacidades", False), f2.buscar_uno("capacidades", False)
    if c1 and c2:
        salida.csv(nf("DIFERENCIA_CAPACIDADES", "csv"), (f1.csv(c1) - f2.csv(c2)).transpose())
    for m in C.MATRICES_RESTA:
        a, b = f1.csv(f1.buscar(m)[0]), f2.csv(f2.buscar(m)[0])
        salida.csv(nf("DIFERENCIA " + m, "csv"), agrupador.sustraer_matrices(a, b))
    return salida
