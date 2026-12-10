"""Datos de los mapas (densidad, Voronoi, círculos y desplazamientos) en formato GeoJSON.

Sustituye a los mapas de folium/plotly de la versión original: aquí solo se calculan los datos y los
colores; la webapp (MapLibre) o la exportación HTML (Leaflet) los dibujan.
"""
import numpy as np
import pandas as pd

from . import paletas

CENTRO_POR_DEFECTO = 172  # estación usada como centro en la versión original


def _fila_instante(matriz: pd.DataFrame, instante):
    f = matriz[matriz.iloc[:, 0] == instante]
    return None if f.empty else f.iloc[0, 1:].to_numpy(dtype=float)


def _centro(coordenadas):
    i = CENTRO_POR_DEFECTO if len(coordenadas) > CENTRO_POR_DEFECTO else len(coordenadas) // 2
    return [float(coordenadas[i][2]), float(coordenadas[i][1])]


def _punto(coord, props):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [float(coord[2]), float(coord[1])]},
            "properties": props}


def _n_unicos(valores: np.ndarray, condicion, hay_nan):
    """len(np.unique(df[cond])) tal y como lo calculaba la versión original (el NaN cuenta como un valor)."""
    return len(np.unique(valores[condicion])) + (1 if hay_nan else 0)


def densidad(matriz: pd.DataFrame, coordenadas, instante, estaciones=None):
    """Mapa de densidad (calor): valor de cada estación en el instante y máximo de toda la matriz."""
    coordenadas = np.asarray(coordenadas)
    datos = matriz.iloc[:, 1:]
    if estaciones:
        datos = datos.iloc[:, estaciones]
        coordenadas = coordenadas[estaciones]
        centro = [float(coordenadas[len(coordenadas) // 2][2]), float(coordenadas[len(coordenadas) // 2][1])]
    else:
        centro = _centro(coordenadas)
    sub = pd.concat([matriz.iloc[:, :1], datos], axis=1)
    fila = _fila_instante(sub, instante)
    vmax = float(np.nanmax(datos.to_numpy(dtype=float))) if datos.size else 0.0
    feats = [_punto(c, {"estacion": int(round(c[0])), "valor": None if fila is None else float(fila[i])})
             for i, c in enumerate(coordenadas)]
    return {"type": "FeatureCollection", "features": feats, "vmin": 0.0, "vmax": vmax, "centro": centro,
            "radio_px": 50, "opacidad": 0.0 if fila is None else 1.0, "instante": instante}


def poligonos_voronoi(coordenadas):
    """Regiones de Voronoi de las estaciones, recortadas al rectángulo que las contiene (como geovoronoi)."""
    from scipy.spatial import Voronoi
    from shapely.geometry import MultiPoint, Point, Polygon, box
    from shapely.ops import voronoi_diagram

    coordenadas = np.asarray(coordenadas, dtype=float)
    lat, lon = coordenadas[:, 1], coordenadas[:, 2]
    marco = box(lon.min(), lat.min(), lon.max(), lat.max())
    puntos = MultiPoint([(x, y) for x, y in zip(lon, lat)])
    diagrama = voronoi_diagram(puntos, envelope=marco.buffer(1.0))
    regiones = [None] * len(coordenadas)
    for celda in diagrama.geoms:
        recortada = celda.intersection(marco)
        for i in range(len(coordenadas)):
            if regiones[i] is None and celda.contains(Point(lon[i], lat[i])):
                regiones[i] = recortada
                break
    feats = []
    for i, r in enumerate(regiones):
        if r is None or r.is_empty:
            continue
        geom = r if r.geom_type == "Polygon" else max(r.geoms, key=lambda g: g.area)
        feats.append({"type": "Feature", "properties": {"estacion": int(round(coordenadas[i][0])), "indice": i},
                      "geometry": {"type": "Polygon",
                                   "coordinates": [[[float(x), float(y)] for x, y in geom.exterior.coords]]}})
    return {"type": "FeatureCollection", "features": feats,
            "marco": [float(lon.min()), float(lat.min()), float(lon.max()), float(lat.max())]}


def colores_voronoi(matriz: pd.DataFrame, indice, paleta_positiva=None, paleta_negativa=None):
    """Color de cada estación en la fila ``indice`` (posición, como en la versión original)."""
    todo = matriz.to_numpy(dtype=float)
    valores = todo[:, 1:]
    fila = valores[indice]
    vmax, vmin = fila.max(), fila.min()
    hay_neg = (todo < 0).any()
    n_pos = _n_unicos(todo, todo >= 0, hay_neg)
    n_neg = _n_unicos(todo, todo < 0, (todo >= 0).any())
    pal_neg = paletas.paleta(paleta_negativa, n_neg) if paleta_negativa else paletas.verdes(n_neg)
    pal_pos = paletas.paleta(paleta_positiva or "magma", n_pos)
    colores = []
    for v in fila:
        if v < 0:
            colores.append(pal_neg[round(abs(v) * (len(pal_neg) - 1) / abs(vmin))])
        elif vmax > 0:
            colores.append(pal_pos[round(v * (len(pal_pos) - 1) / vmax)])
        else:
            colores.append("#000000")
    return {"colores": colores, "valores": [float(v) for v in fila], "vmin": float(vmin), "vmax": float(vmax),
            "leyenda_positiva": pal_pos if vmax > 0 else [], "leyenda_negativa": pal_neg if vmin < 0 else []}


def circulos(matriz: pd.DataFrame, coordenadas, instante, estaciones=None):
    """Mapa de círculos: color azul (0) a rojo (máximo) y verdes para valores negativos."""
    coordenadas = np.asarray(coordenadas)
    vmax_global = None
    if estaciones:
        vmax_global = int(matriz.iloc[:, 1:].max().max())
        datos = pd.concat([matriz.iloc[:, :1], matriz.iloc[:, 1:].iloc[:, estaciones]], axis=1)
        coordenadas = coordenadas[estaciones]
    else:
        datos = matriz
    fila = _fila_instante(datos, instante)
    todo = datos.to_numpy(dtype=float)
    feats = []
    vmax = vmin = 0.0
    pal_neg = []
    if fila is not None:
        vmax = float(vmax_global if vmax_global is not None else np.nanmax(todo[:, 1:]))
        vmin = float(np.nanmin(todo))
        if vmin < 0:
            pal_neg = paletas.verdes(_n_unicos(todo, todo < 0, True))
    for i, c in enumerate(coordenadas):
        if fila is None:
            color, valor = paletas.lineal_azul_rojo(0, 0), None
        else:
            valor = float(fila[i])
            color = pal_neg[round(abs(valor) * (len(pal_neg) - 1) / abs(vmin))] if valor < 0 else \
                paletas.lineal_azul_rojo(valor, vmax)
        feats.append(_punto(c, {"estacion": int(round(c[0])), "valor": valor, "color": color}))
    return {"type": "FeatureCollection", "features": feats, "vmax": vmax, "vmin": vmin, "radio_m": 150,
            "centro": [float(coordenadas[len(coordenadas) // 2][2]), float(coordenadas[len(coordenadas) // 2][1])],
            "leyenda_negativa": pal_neg}


def desplazamientos(matriz_desp: pd.DataFrame, coordenadas, instante, accion=1, real=True):
    """Desplazamientos de un instante: accion 1 = dejar bici (en bici), -1 = coger bici (andando).

    Devuelve líneas rectas origen-destino; la webapp puede sustituirlas por rutas reales (openrouteservice).
    """
    coordenadas = np.asarray(coordenadas)
    m = matriz_desp
    t = m['Utemporal'] == instante
    a = m['tipo de peticion'].astype(str).astype(float).astype(int) == int(accion)
    r = m['RealFicticio'].astype(str).str.lower().isin(["true", "1", "1.0"]) == bool(real)
    f = m[t & a & r]
    f = f[f['Estacion origen'] != f['Estacion final']]
    feats = []
    for _, fila in f.iterrows():
        o, d = int(fila['Estacion origen']), int(fila['Estacion final'])
        feats.append({"type": "Feature", "properties": {"origen": o, "destino": d,
                                                        "cantidad": float(fila['Cantidad_peticiones']),
                                                        "grosor": round(5 * float(fila['Cantidad_peticiones']))},
                      "geometry": {"type": "LineString", "coordinates": [
                          [float(coordenadas[o][2]), float(coordenadas[o][1])],
                          [float(coordenadas[d][2]), float(coordenadas[d][1])]]}})
    return {"type": "FeatureCollection", "features": feats,
            "modo": "cycling-regular" if int(accion) == 1 else "foot-walking",
            "color": "red" if int(accion) == 1 else "blue", "centro": _centro(coordenadas)}


def voronoi(matriz: pd.DataFrame, coordenadas, indice, paleta_positiva=None, paleta_negativa=None, poligonos=None):
    """Polígonos de Voronoi con el color de cada estación en la fila ``indice``."""
    poligonos = poligonos or poligonos_voronoi(coordenadas)
    col = colores_voronoi(matriz, indice, paleta_positiva, paleta_negativa)
    feats = []
    for f in poligonos["features"]:
        i = f["properties"]["indice"]
        p = dict(f["properties"], color=col["colores"][i], valor=col["valores"][i])
        feats.append({"type": "Feature", "geometry": f["geometry"], "properties": p})
    return {"type": "FeatureCollection", "features": feats, "vmin": col["vmin"], "vmax": col["vmax"],
            "leyenda_positiva": col["leyenda_positiva"], "leyenda_negativa": col["leyenda_negativa"],
            "centro": _centro(coordenadas)}
