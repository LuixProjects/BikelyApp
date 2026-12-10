"""Suma, resta y cambio de unidad temporal de matrices (port de Backend/Manipuladores/Agrupador.py)."""
import numpy as np
import pandas as pd

from .matrices import _kahan_por_grupo


def _suma_agrupada(valores: pd.DataFrame, etiquetas) -> pd.DataFrame:
    """``valores.groupby(etiquetas).sum()`` con la suma compensada de pandas 1.5 (resultados idénticos)."""
    etiquetas = np.asarray(etiquetas)
    grupos, inv = np.unique(etiquetas, return_inverse=True)
    cols = {}
    for c in valores.columns:
        v = valores[c].to_numpy()
        if v.dtype.kind in "iub":
            acc = np.zeros(len(grupos), dtype=np.int64)
            np.add.at(acc, inv, v.astype(np.int64))
            cols[c] = acc
        else:
            cols[c] = _kahan_por_grupo(v.astype(np.float64), inv, len(grupos))
    return pd.DataFrame(cols, index=grupos)


def agrupar_matrices(m1: pd.DataFrame, m2: pd.DataFrame) -> pd.DataFrame:
    """Suma dos matrices por unidad temporal (no por posición). Deben tener el mismo delta."""
    if m1.empty:
        return m2
    if m2.empty:
        return m1
    nuevo = m1.to_numpy().copy()
    deltas1 = m1.iloc[:, 0].to_numpy()
    for i in range(m2.shape[0]):
        d = m2.iloc[i, 0]
        f = deltas1 == d
        if f.any():
            k = np.where(f)[0][0]
            nuevo[k, 1:] = nuevo[k, 1:] + m2.iloc[i, 1:].to_numpy()
        else:
            nuevo = np.vstack([nuevo, m2.iloc[i, :].to_numpy().copy()])
            nuevo = nuevo[np.argsort(nuevo[:, 0], kind="stable")]
    return pd.DataFrame(nuevo, columns=m1.columns)


def sustraer_matrices(m1: pd.DataFrame, m2: pd.DataFrame) -> pd.DataFrame:
    """Resta m2 a m1 por unidad temporal."""
    if m1.empty:
        m2 = m2.copy()
        m2.iloc[:, 1:] = -m2.iloc[:, 1:]
        return m2
    if m2.empty:
        return m1
    nuevo = m1.to_numpy().copy()
    deltas1 = m1.iloc[:, 0].to_numpy()
    for i in range(m2.shape[0]):
        d = m2.iloc[i, 0]
        f = deltas1 == d
        if f.any():
            k = np.where(f)[0][0]
            nuevo[k, 1:] = nuevo[k, 1:] - m2.iloc[i, 1:].to_numpy()
        else:
            fila = m2.iloc[i, :].to_numpy().copy()
            fila[1:] = -fila[1:]
            nuevo = np.vstack([nuevo, fila])
            nuevo = nuevo[np.argsort(nuevo[:, 0], kind="stable")]
    return pd.DataFrame(nuevo, columns=m1.columns)


def colapsar_media(m: pd.DataFrame, delta_actual, delta_deseado) -> pd.DataFrame:
    """Pasa de un delta a otro mayor haciendo la media (p. ej. 15 min -> 60 min)."""
    k = delta_deseado / delta_actual
    r = _suma_agrupada(m.iloc[:, 1:], m.index // k) / k
    r.insert(0, "UTemporal", range(r.shape[0]), True)
    return r.reset_index(drop=True)


def colapsar_acumulacion(m: pd.DataFrame, delta_actual, delta_deseado) -> pd.DataFrame:
    """Pasa de un delta a otro mayor sumando (acumulado)."""
    k = delta_deseado / delta_actual
    r = _suma_agrupada(m.iloc[:, 1:], m.index // k)
    r.insert(0, "UTemporal", range(r.shape[0]), True)
    return r.reset_index(drop=True)


def colapsar_desplazamientos(m: pd.DataFrame, delta_actual, delta_deseado) -> pd.DataFrame:
    k = delta_deseado / delta_actual
    m = m.copy()
    m.iloc[:, 3] = m.iloc[:, 3] // k
    c = m.columns.to_list()
    r = m.groupby([c[0], c[1], c[2], c[3], c[5]]).agg({c[4]: 'sum'}).reset_index()
    r = r.sort_values(c[3], ascending=True, kind="stable")
    return r[c]
