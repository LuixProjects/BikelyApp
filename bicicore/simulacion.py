"""Flujo completo de simulación: leer entradas, extraer días, aplicar estrés, simular y guardar.

Reproduce EjecutadorCMD.simularCMD y VentanaSimulador de la versión original.
"""
import random
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from . import constantes as C
from .extractor import aplicar_stress, extraer_dias
from .fuentes import Fuente, Salida
from .simulador import preparar_movimientos, simular
from .util import ida_y_vuelta_csv, nombre_fichero, parse_lista_enteros


@dataclass
class ParametrosSimulacion:
    delta: int = 15                    # minutos por unidad temporal
    coste_andar: float = 1.0           # multiplicador del coste de ir andando a por una bici
    stress: float = 0.0                # probabilidad de duplicar cada movimiento
    tipo_stress: int = 3               # 1 bicicletas iniciales, 2 peticiones, 3 todo
    estaciones_stress: Optional[list] = None   # None = todas
    dias: Optional[list] = None        # días a extraer (None = todos)
    semilla: Optional[int] = None      # para que el estrés sea reproducible

    @classmethod
    def desde_dict(cls, d):
        d = dict(d)
        for k in ("estaciones_stress", "dias"):
            if k in d:
                d[k] = parse_lista_enteros(d[k])
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class Entrada:
    deltas: np.ndarray
    tendencia: np.ndarray
    capacidades: object  # DataFrame tal cual se lee
    coordenadas: np.ndarray
    idx: object
    kms: object
    andar_bici: bool
    nombres: dict = field(default_factory=dict)


def leer_entrada(origen) -> Entrada:
    """Lee una carpeta de datos (deltas, capacidades, coordenadas, tendencia y estaciones cercanas)."""
    f = Fuente(origen)
    nombres = {"deltas": f.buscar_uno("deltas"), "capacidades": f.buscar_uno("capacidad"),
               "coordenadas": f.buscar_uno("coordenadas"), "tendencia": f.buscar_uno("tendencia")}
    andar = [f.buscar_uno(p, obligatorio=False) for p in ("indices_andar", "kms_andar", "indices_bicicleta",
                                                          "kms_bicicleta")]
    if all(andar):
        a_idx, a_kms, b_idx, b_kms = (f.csv(n).to_numpy() for n in andar)
        idx, kms, andar_bici = (a_idx, b_idx), (a_kms, b_kms), True
        nombres.update(dict(zip(["indices_andar", "kms_andar", "indices_bicicleta", "kms_bicicleta"], andar)))
    else:
        nombres["indices"] = f.buscar_uno("indices")
        nombres["kms"] = f.buscar_uno("kms")
        idx, kms, andar_bici = f.csv(nombres["indices"]).to_numpy(), f.csv(nombres["kms"]).to_numpy(), False
    return Entrada(deltas=f.csv(nombres["deltas"]).to_numpy(), tendencia=f.csv(nombres["tendencia"]).to_numpy(),
                   capacidades=f.csv(nombres["capacidades"]), coordenadas=f.csv(nombres["coordenadas"]).to_numpy(),
                   idx=idx, kms=kms, andar_bici=andar_bici, nombres=nombres)


def resumen_ejecucion(m, delta, stress):
    """Texto de ResumenEjecucion*.txt (mismo orden y formato que la versión original)."""
    def s(k):
        return m[k].matrix.iloc[:, 1:].sum().sum()
    valores = [delta, stress, s(C.KMS_COGER_BICI), s(C.KMS_DEJAR_BICI), s(C.KMS_FICTICIOS_COGER),
               s(C.KMS_FICTICIOS_DEJAR), s(C.PETICIONES_RESUELTAS_COGER_BICI), s(C.PETICIONES_RESUELTAS_SOLTAR_BICI),
               s(C.PETICIONES_NORESUELTAS_COGER_BICI), s(C.PETICIONES_NORESUELTAS_SOLTAR_BICI),
               s(C.PETICIONES_RESUELTAS_FICTICIAS_COGER_BICI), s(C.PETICIONES_RESUELTAS_FICTICIAS_DEJAR_BICI),
               s(C.PETICIONES_NORESUELTAS_FICTICIAS_COGER_BICI), s(C.PETICIONES_NORESUELTAS_FICTICIAS_DEJAR_BICI)]
    return ",".join(str(v.item() if hasattr(v, "item") else v) for v in valores)


def ejecutar_simulacion(origen, parametros: ParametrosSimulacion, destino=None, progreso=None):
    """Simula y guarda los resultados con los mismos nombres de fichero que la versión original.

    ``destino`` puede ser una carpeta o None (los ficheros quedan en memoria, en ``Salida.ficheros``).
    Devuelve (matrices, resumen, salida).
    """
    p = parametros
    avisar = progreso or (lambda f, fase=None: None)   # progreso(fraccion 0..1, fase) sobre TODO el proceso
    avisar(0.0, "leer")
    entrada = leer_entrada(origen)
    salida = Salida(destino)
    nf = lambda nombre, ext: nombre_fichero(nombre, ext, p.delta, float(p.stress), float(p.coste_andar))

    deltas, tendencia = entrada.deltas, entrada.tendencia
    if p.dias:
        filas, _ = extraer_dias(deltas, p.delta, p.dias, mantener_primera_fila=True)
        deltas, texto = ida_y_vuelta_csv(filas)
        salida.escribir(nf("Extraccion_" + str(list(p.dias)), "csv"), texto)
    if p.stress > 0:
        rng = random.Random(p.semilla)
        estaciones = p.estaciones_stress if p.estaciones_stress else "All"
        deltas, texto = ida_y_vuelta_csv(aplicar_stress(deltas, p.stress, p.tipo_stress, estaciones, rng))
        salida.escribir(nf("Dstress", "csv"), texto)
        tendencia, texto = ida_y_vuelta_csv(aplicar_stress(tendencia, p.stress, p.tipo_stress, estaciones, rng))
        salida.escribir(nf("Tendencias_stress", "csv"), texto)

    avisar(0.03, "leer")
    iniciales, movimientos = preparar_movimientos(deltas, tendencia, p.delta)
    avisar(0.05, "simular")
    capacidad = entrada.capacidades.to_numpy().transpose()[0]
    m = simular(capacidad, iniciales, movimientos, entrada.idx, entrada.kms, coste_andar=float(p.coste_andar),
                andar_bici=entrada.andar_bici,
                progreso=lambda f, fase="simular": avisar(0.05 + 0.5 * f, fase))
    resumen = resumen_ejecucion(m, p.delta, float(p.stress))
    for i, k in enumerate(C.LISTA_MATRICES):
        avisar(0.55 + 0.27 * i / len(C.LISTA_MATRICES), "escribir")
        salida.csv(nf(k + "_Resultado", "csv"), m[k].matrix)
    salida.escribir(nf("ResumenEjecucion", "txt"), resumen)
    import pandas as pd
    salida.csv("coordenadas.csv", pd.DataFrame(entrada.coordenadas))
    salida.csv("capacidades.csv", entrada.capacidades)
    avisar(0.82, "escribir")
    return m, resumen, salida
