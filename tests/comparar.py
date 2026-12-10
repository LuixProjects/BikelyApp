"""Utilidades para comparar una carpeta de resultados con la de referencia."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

MATRICES = ['Ocupacion_Original', 'Ocupacion_Relativa', 'Kilometros_Coger', 'Kilometros_Dejar',
            'Peticiones_Resueltas_Coger', 'Peticiones_Resueltas_Dejar', 'Peticiones_NoResueltas_Coger',
            'Peticiones_NoResueltas_Dejar', 'Kilometros_Ficticios_Coger', 'Kilometros_Ficticios_Dejar',
            'Peticiones_Resueltas_Ficticias_Coger', 'Peticiones_Resueltas_Ficticias_Dejar',
            'Peticiones_NoResueltas_Ficticia_Coger', 'Peticiones_NoResueltas_Ficticia_Dejar', 'Desplazamientos']


def ficheros_por_matriz(carpeta):
    carpeta = Path(carpeta)
    res = {}
    for f in carpeta.iterdir():
        for m in MATRICES:
            if re.search(r"_" + m + r"_Resultado", f.name):
                res[m] = f
        if "ResumenEjecucion" in f.name:
            res["Resumen"] = f
        if re.search(r"_Dstress", f.name):
            res["Dstress"] = f
        if re.search(r"_Tendencias_stress", f.name):
            res["Tendencias_stress"] = f
        if re.search(r"_Extraccion_", f.name):
            res["Extraccion"] = f
    return res


def diferencias(carpeta_a, carpeta_b):
    """Devuelve una lista de diferencias (vacía si los resultados numéricos son idénticos)."""
    a, b = ficheros_por_matriz(carpeta_a), ficheros_por_matriz(carpeta_b)
    errores = []
    if set(a) != set(b):
        errores.append(f"ficheros distintos: {sorted(set(a) ^ set(b))}")
    for k in sorted(set(a) & set(b)):
        if k == "Resumen":
            va = [float(x) if x else None for x in a[k].read_text().split(",")]
            vb = [float(x) if x else None for x in b[k].read_text().split(",")]
            if va != vb:
                errores.append(f"Resumen: {va} != {vb}")
            continue
        da, db = pd.read_csv(a[k]), pd.read_csv(b[k])
        if list(da.columns) != list(db.columns):
            errores.append(f"{k}: columnas distintas")
        elif da.shape != db.shape:
            errores.append(f"{k}: forma {da.shape} != {db.shape}")
        elif not np.array_equal(da.to_numpy(dtype=object), db.to_numpy(dtype=object)):
            na = da.to_numpy(dtype=float); nb = db.to_numpy(dtype=float)
            dif = np.argwhere(~((na == nb) | (np.isnan(na) & np.isnan(nb))))
            if len(dif):
                errores.append(f"{k}: {len(dif)} celdas distintas, p.ej. {tuple(dif[0])}: {na[tuple(dif[0])]} != {nb[tuple(dif[0])]}")
    return errores
