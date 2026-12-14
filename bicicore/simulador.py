"""Simulador del sistema de bicicletas (port fiel de bike_simulator5.py, sin estado global)."""
import numpy as np

from . import constantes as C
from .matrices import DataMatrix, DesplazamientosMatrix
from .util import rellenar_con_0


class Movimiento:
    __slots__ = ("index", "amount", "time", "real")

    def __init__(self, index, amount, time, real):
        self.index = index
        self.amount = amount
        self.time = int(time)
        self.real = real


def preparar_movimientos(deltas: np.ndarray, tendencia: np.ndarray, delta):
    """Convierte las matrices de deltas y tendencia en la lista ordenada de movimientos (load_data)."""
    deltas = rellenar_con_0(deltas, delta)
    tendencia = rellenar_con_0(tendencia, delta)
    movimientos = []
    n_t = tendencia.shape[0]
    for row in range(len(deltas)):
        for col in range(len(deltas[0])):
            if deltas[row, col] != 0:
                movimientos.append(Movimiento(col, int(deltas[row, col]), row, True))
            elif row == 0:
                movimientos.append(Movimiento(col, 0, row, True))
            if row < n_t and tendencia[row, col] != 0:
                movimientos.append(Movimiento(col, int(tendencia[row, col]), row, False))
    iniciales = movimientos[:len(deltas[0])]
    return iniciales, movimientos


def _estacion_cercana_con_capacidad(actual, dejar, capacidad, ocupacion, inicio, idx, kms):
    disponible = capacidad - ocupacion if dejar else ocupacion
    fila_idx = idx[actual]
    for i in range(inicio, len(fila_idx)):
        e = fila_idx[i]
        if disponible[e] > 0:
            return e, kms[actual, i], disponible[e]
    raise RuntimeError("No hay ninguna estación con bicis o huecos libres para atender la petición.")


def _col_float(valor, indice):
    """Columna (índice de estación + 1) cuyo valor no es un ``int`` de Python en la fila, o None."""
    return indice + 1 if type(valor) is not int else None


def simular(capacidad, iniciales, movimientos, idx, kms, coste_andar=1.0, andar_bici=False, progreso=None):
    """Ejecuta la simulación. Devuelve el diccionario de matrices de salida (claves de constantes.LISTA_MATRICES).

    ``idx``/``kms`` son las matrices de estaciones cercanas; si ``andar_bici`` es True, son tuplas
    (andar, bicicleta): andando para coger bici y en bici para dejarla.
    ``progreso`` es una función opcional ``progreso(fraccion, fase)``: el bucle ocupa de 0 a 0.65 (fase "simular") y la
    construcción de las matrices de salida de 0.65 a 1 (fase "matrices"); llega a 1.0 solo al terminar de verdad.
    """
    ocupacion = np.zeros(capacidad.shape)
    n = ocupacion.shape[0]
    m = {k: DataMatrix(n) for k in C.MATRICES_ESTACION}
    m[C.DESPLAZAMIENTOS] = DesplazamientosMatrix()

    hora_previa = 0
    total = len(movimientos)
    paso = max(1, total // 100)
    for k, mov in enumerate(movimientos):
        if progreso is not None and k % paso == 0:
            progreso(0.65 * k / total, "simular")
        hora_actual = mov.time
        tipo = C.PETICION_DEJAR_BICI if mov.amount > 0 else C.PETICION_SOLICITAR_BICI
        dejar = tipo == C.PETICION_DEJAR_BICI
        estacion_final = 0
        if andar_bici:
            e_idx, e_kms = (idx[0], kms[0]) if mov.amount < 0 else (idx[1], kms[1])
        else:
            e_idx, e_kms = idx, kms

        diferencia = hora_actual - hora_previa
        if diferencia > 1:  # instantes sin movimientos reales: se repite la ocupación
            for _ in range(1, diferencia):
                nueva = hora_previa + 1
                hora_previa = nueva
                m[C.OCUPACION].add_row_position(int(nueva), [int(nueva)] + ocupacion.tolist(), "todas")

        cantidad = abs(mov.amount)
        primera = True
        resueltas = no_resueltas = 0
        listakms = [0] * n
        while cantidad > 0:
            cercana, distancia, disponibles = _estacion_cercana_con_capacidad(
                mov.index, dejar, capacidad, ocupacion, estacion_final, e_idx, e_kms)
            asignadas = min(cantidad, disponibles)
            coste = distancia * asignadas
            if tipo == C.PETICION_SOLICITAR_BICI:
                coste *= coste_andar
            cantidad -= asignadas
            listakms[mov.index] += coste
            if primera:
                if mov.index == cercana:
                    resueltas, no_resueltas = asignadas, cantidad
                else:
                    resueltas, no_resueltas = 0, abs(mov.amount)
                primera = False
            m[C.DESPLAZAMIENTOS].add_row([mov.index, cercana, tipo, mov.time, abs(asignadas), mov.real])
            if mov.real:
                if dejar:
                    ocupacion[cercana] += asignadas
                else:
                    ocupacion[cercana] -= asignadas
            estacion_final += 1

        if mov.real:
            if resueltas + no_resueltas != abs(mov.amount):
                raise RuntimeError("Se han creado peticiones de la nada")
            claves = (C.PETICIONES_RESUELTAS_SOLTAR_BICI, C.PETICIONES_NORESUELTAS_SOLTAR_BICI, C.KMS_DEJAR_BICI) \
                if dejar else (C.PETICIONES_RESUELTAS_COGER_BICI, C.PETICIONES_NORESUELTAS_COGER_BICI, C.KMS_COGER_BICI)
        else:
            claves = (C.PETICIONES_RESUELTAS_FICTICIAS_DEJAR_BICI, C.PETICIONES_NORESUELTAS_FICTICIAS_DEJAR_BICI,
                      C.KMS_FICTICIOS_DEJAR) if dejar else \
                (C.PETICIONES_RESUELTAS_FICTICIAS_COGER_BICI, C.PETICIONES_NORESUELTAS_FICTICIAS_COGER_BICI,
                 C.KMS_FICTICIOS_COGER)
        t = int(mov.time)
        if resueltas > 0:
            fila = [0] * n
            fila[mov.index] = resueltas
            m[claves[0]].add_row([t] + fila, _col_float(resueltas, mov.index))
        if no_resueltas > 0:
            fila = [0] * n
            fila[mov.index] = no_resueltas
            m[claves[1]].add_row([t] + fila, _col_float(no_resueltas, mov.index))
        if listakms[mov.index] > 0:  # solo la estación de la petición acumula km
            m[claves[2]].add_row([t] + listakms, _col_float(listakms[mov.index], mov.index))
        if mov.real:
            m[C.OCUPACION].add_row_position(t, [t] + ocupacion.tolist(), "todas")
            hora_previa = hora_actual

    hechas = 0
    for k in C.LISTA_MATRICES:
        if k != C.OCUPACION_RELATIVA:
            m[k].create_Dataframe()
        hechas += 1
        if progreso is not None:
            progreso(0.65 + 0.2 * hechas / len(C.LISTA_MATRICES), "matrices")
    m[C.OCUPACION_RELATIVA].lista = np.insert(
        m[C.OCUPACION].matrix.iloc[:, 1:].to_numpy() * (100 / np.array(capacidad)), 0,
        list(range(0, m[C.OCUPACION].matrix.shape[0])), 1)
    m[C.OCUPACION_RELATIVA].create_Dataframe()
    por_colapsar = [k for k in C.MATRICES_ESTACION if k not in (C.OCUPACION, C.OCUPACION_RELATIVA)]
    for i, k in enumerate(por_colapsar):
        m[k].colapsarEnUTempDelta()
        if progreso is not None:
            progreso(0.85 + 0.15 * (i + 1) / len(por_colapsar), "matrices")
    if progreso is not None:
        progreso(1.0, "matrices")
    return m
