"""Fachada para la webapp: funciones con entradas/salidas JSON, que mantienen el estado de la sesión.

La usa el Web Worker de la webapp (Pyodide) y también puede usarse desde Python/Jupyter.
Todas las funciones devuelven texto JSON (más rápido y seguro de pasar a JavaScript que objetos).
"""
import io
import json
import math
import zipfile

import numpy as np
import pandas as pd

from . import agrupador, analisis, constantes as C, generador, mapas
from .estadisticas import Estadisticas
from .filtrador import Filtrador, obtener_operador
from .fuentes import leer_csv
from .restar import restar_resultados
from .simulacion import ParametrosSimulacion, ejecutar_simulacion

_estado = {"bytes": {}, "res": None, "matriz": None, "delta": None, "voronoi": None, "desp": None}


def _json(x):
    def limpio(o):
        if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
            return None
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return limpio(float(o))
        if isinstance(o, np.ndarray):
            return [limpio(v) for v in o.tolist()]
        if isinstance(o, dict):
            return {k: limpio(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [limpio(v) for v in o]
        return o
    return json.dumps(limpio(x))


def _ficheros(d):
    """Convierte lo que llega de JavaScript (dict nombre -> bytes/memoryview) a dict nombre -> bytes."""
    if hasattr(d, "to_py"):
        d = d.to_py()
    r = {}
    for k, v in dict(d).items():
        if hasattr(v, "to_py"):
            v = v.to_py()
        r[str(k).split("/")[-1]] = bytes(v)
    if len(r) == 1 and next(iter(r)).lower().endswith(".zip"):
        z = zipfile.ZipFile(io.BytesIO(next(iter(r.values()))))
        r = {n.split("/")[-1]: z.read(n) for n in z.namelist() if not n.endswith("/")}
    return r


def _info():
    res = _estado["res"]
    return {"nombre": res.nombre, "delta": res.delta, "stress": res.stress, "n_estaciones": res.n_estaciones,
            "n_instantes": res.n_instantes, "resumen": res.resumen_dict(), "hay_custom": res.custom is not None,
            "matrices": C.LISTA_MATRICES, "nombres": C.NOMBRES,
            "estaciones": [{"id": int(round(c[0])), "lat": float(c[1]), "lon": float(c[2])} for c in res.coordenadas],
            "centro": mapas._centro(res.coordenadas),
            "n_desplazamientos": int(res.matrices[C.DESPLAZAMIENTOS].shape[0])}


def cargar_resultados(ficheros):
    """Carga una carpeta de resultados de simulación (dict de ficheros o un ZIP)."""
    f = _ficheros(ficheros)
    _estado.update(res=analisis.cargar_resultados(f), bytes=f, matriz=None, voronoi=None, desp=None)
    return _json(_info())


def cargar_custom(ficheros):
    f = _ficheros(ficheros)
    nombre = next(iter(f))
    _estado["res"].custom = analisis.cargar_matriz_custom(io.BytesIO(f[nombre]))
    return _json({"ok": True, "columnas": int(_estado["res"].custom.shape[1] - 1),
                  "filas": int(_estado["res"].custom.shape[0])})


def preparar(opciones_json):
    """Selecciona/agrega matrices y cambia el delta. opciones: ids, restar, delta_nuevo, media."""
    o = json.loads(opciones_json)
    res = _estado["res"]
    m = analisis.seleccionar_matriz(res, o.get("ids", [0]), restar=o.get("restar", False))
    delta = res.delta
    if o.get("delta_nuevo") and float(o["delta_nuevo"]) != float(delta):
        m = analisis.cambiar_delta(m, delta, int(o["delta_nuevo"]), media=o.get("media", True))
        delta = int(o["delta_nuevo"])
    _estado.update(matriz=m, delta=delta)
    v = m.iloc[:, 1:].to_numpy(dtype=float)
    por_dia = 24 * 60 / delta
    return _json({"filas": int(m.shape[0]), "delta": delta, "min": float(np.nanmin(v)) if v.size else 0,
                  "max": float(np.nanmax(v)) if v.size else 0, "instantes": m.iloc[:, 0].tolist(),
                  "dias": int(m.shape[0] / por_dia) if por_dia >= 1 else int(m.shape[0]),
                  "por_dia": por_dia})


def mapa(tipo, instante, opciones_json="{}"):
    o = json.loads(opciones_json)
    res, m = _estado["res"], _estado["matriz"]
    est = o.get("estaciones") or None
    if tipo == "densidad":
        return _json(mapas.densidad(m, res.coordenadas, instante, est))
    if tipo == "circulos":
        return _json(mapas.circulos(m, res.coordenadas, instante, est))
    if tipo == "voronoi":
        if _estado["voronoi"] is None:
            _estado["voronoi"] = mapas.poligonos_voronoi(res.coordenadas)
        idx = int(np.where(m.iloc[:, 0].to_numpy() == instante)[0][0]) if (m.iloc[:, 0] == instante).any() else 0
        d = mapas.voronoi(m, res.coordenadas, idx, o.get("paleta_positiva"), o.get("paleta_negativa"),
                          poligonos=_estado["voronoi"])
        for k in ("leyenda_positiva", "leyenda_negativa"):  # la leyenda no necesita miles de colores
            if len(d[k]) > 64:
                d[k] = [d[k][round(i * (len(d[k]) - 1) / 63)] for i in range(64)]
        return _json(d)
    if tipo == "desplazamientos":
        d = res.matrices[C.DESPLAZAMIENTOS]
        d_nuevo = o.get("delta_nuevo")
        if d_nuevo and float(d_nuevo) > float(res.delta):
            clave = float(d_nuevo)
            if not _estado["desp"] or _estado["desp"][0] != clave:
                _estado["desp"] = (clave, agrupador.colapsar_desplazamientos(d, res.delta, float(d_nuevo)))
            d = _estado["desp"][1]
        return _json(mapas.desplazamientos(d, res.coordenadas, instante, int(o.get("accion", 1)),
                                           bool(o.get("real", True))))
    raise ValueError(f"Mapa desconocido: {tipo}")


def serie_estacion(estacion):
    m = _estado["matriz"]
    return _json({"x": m.iloc[:, 0].tolist(), "y": m["estacion" + str(estacion)].tolist() if
                  ("estacion" + str(estacion)) in m.columns else []})


def grafica(tipo, opciones_json):
    o = json.loads(opciones_json)
    m, delta, res = _estado["matriz"], _estado["delta"], _estado["res"]
    if delta != 60 and tipo != "todas":
        if not o.get("convertir_a_60"):
            raise ValueError("Las gráficas por horas necesitan una matriz agrupada a 60 minutos.")
        if delta > 60 or 60 % delta:
            raise ValueError(f"La matriz está agrupada a {delta} minutos y no puede convertirse a 60.")
        # Solo para la gráfica: la matriz que se ve en los mapas no cambia.
        m = agrupador.colapsar_media(m, delta, 60) if o.get("media_conversion", True) else \
            agrupador.colapsar_acumulacion(m, delta, 60)
        delta = 60
    e = Estadisticas(m, delta)
    dias = o.get("dias") or list(range(int(m.shape[0] / (24 * 60 / delta))))
    if tipo == "media":
        return _json(e.grafica_media_estacion(int(o["estacion"]), dias))
    if tipo == "acumulada":
        return _json(e.grafica_acumulada_estacion(int(o["estacion"]), dias))
    if tipo == "todas":
        return _json(e.grafica_todas_estaciones(dias, frecuencia=o.get("frecuencia", True),
                                                media=o.get("media", True)))
    if tipo == "comparar_estaciones":
        ests = o["estaciones"]
        dpe = o.get("dias_por_estacion") or [dias] * len(ests)
        return _json(e.grafica_comparar_estaciones(ests, dpe, media=o.get("media", True)))
    if tipo == "comparar_matrices":
        if res.custom is None:
            raise ValueError("Carga primero una matriz personalizada.")
        return _json(e.grafica_comparar_matrices(res.custom, int(o.get("delta_custom", 60)), o["estaciones"],
                                                 o["estaciones_custom"], media=o.get("media", True)))
    raise ValueError(f"Gráfica desconocida: {tipo}")


def filtrar(tipo, opciones_json):
    o = json.loads(opciones_json)
    m, delta = _estado["matriz"], _estado["delta"]
    f = Filtrador(m, delta)
    op, valor, _ = obtener_operador(o.get("condicion", ">=0"))
    if tipo == "estaciones_valor":
        r = f.estaciones_superiores_a_valor(float(valor), int(o.get("veces", 0)), int(o.get("dia", 0)), operador=op)
    elif tipo == "estaciones_valor_dias":
        dias = o.get("dias") or list(range(math.trunc(m.shape[0] / ((60 / delta) * 24))))
        r = f.estaciones_superiores_a_valor_en_dias(float(valor), int(o.get("veces", 0)), dias,
                                                    dias_perdon=int(o.get("dias_perdon", 0)), operador=op)
    elif tipo == "horas_valor":
        r = f.horas_con_porcentaje_estaciones(int(float(valor)), int(o.get("porcentaje", 0)), operador=op)
    elif tipo == "porcentaje_tiempo":
        r = float(f.porcentaje_tiempo_estaciones(int(float(valor)), o["estaciones"], operador=op))
    else:
        raise ValueError(f"Filtro desconocido: {tipo}")
    return _json({"tipo": tipo, "resultado": r, "texto": str(r)})


def matriz_csv():
    return _estado["matriz"].to_csv(index=False)


def simular(ficheros, parametros_json, progreso=None):
    """Simula; deja los resultados cargados para analizarlos y devuelve el ZIP (bytes) y el resumen.

    ``progreso(fraccion, fase)`` cubre todo el proceso (leer, simular, matrices, escribir, empaquetar, cargar) y
    solo llega a 1.0 cuando ya está todo listo.
    """
    avisar = progreso or (lambda f, fase=None: None)
    p = ParametrosSimulacion.desde_dict(json.loads(parametros_json))
    _, resumen, salida = ejecutar_simulacion(_ficheros(ficheros), p, None, progreso=avisar)
    avisar(0.83, "zip")
    zip_bytes = salida.zip()
    avisar(0.87, "cargar")
    f = dict(salida.ficheros)
    _estado.update(res=analisis.cargar_resultados(f), bytes=f, matriz=None, voronoi=None, desp=None)
    avisar(0.98, "cargar")
    info = _json({"resumen": resumen, "info": _info(), "ficheros": sorted(salida.ficheros)})
    avisar(1.0, "fin")
    return zip_bytes, info


def generar_deltas(ficheros, parametros_json):
    o = json.loads(parametros_json)
    f = _ficheros(ficheros)
    nombre = next((n for n in f if "deltas" in n), None) or next((n for n in f if "Extraccion" in n), None) \
        or next(iter(f))
    r = generador.generar(leer_csv(io.BytesIO(f[nombre])), int(o.get("delta", 15)), int(o.get("dias", 1)),
                          metodo=o.get("metodo", "ruleta"), semilla=o.get("semilla"))
    return r.to_csv(index=False)


def restar(ficheros1, ficheros2):
    return restar_resultados(_ficheros(ficheros1), _ficheros(ficheros2), None).zip()


def entropia_resultados():
    """Entropía con las capacidades guardadas en la carpeta de resultados."""
    res = _estado["res"]
    if res.capacidades is None:
        raise ValueError("La carpeta de resultados no incluye capacidades.csv")
    return analisis.entropia(res.matrices[C.OCUPACION], res.capacidades).to_csv(index=False)


def mapa_html(tipo, instante, opciones_json="{}"):
    """Mapa HTML autónomo (Leaflet), equivalente a los ficheros HTML de la versión original."""
    from . import exportar
    return exportar.html_mapa(json.loads(mapa(tipo, instante, opciones_json)), tipo,
                              f"{tipo.capitalize()}, instante {instante}")


def grafica_html(grafica_json):
    from . import exportar
    return exportar.html_grafica(json.loads(grafica_json))


def video_html(inicio, fin, opciones_json="{}"):
    from . import exportar
    o = json.loads(opciones_json)
    return exportar.html_densidad_animada(_estado["matriz"], _estado["res"].coordenadas, int(inicio), int(fin),
                                          o.get("estaciones") or None)


def analizar_opciones(opciones_json):
    """Análisis completo con las 17 opciones de la versión original; devuelve un ZIP con los ficheros."""
    from .analizar import OpcionesAnalisis, analizar
    o = json.loads(opciones_json)
    _, salida, informe = analizar(None, OpcionesAnalisis(**o), None, res=_estado["res"])
    return salida.zip(), _json({"ficheros": sorted(salida.ficheros), "filtros": informe.get("filtros", {})})


def analizar_lote(texto_csv):
    """Lote de análisis (macroCSV): cada fila son los argumentos de la CLI original. Las dos primeras columnas
    (carpetas de entrada y salida) se ignoran: se usan los resultados cargados y cada fila va a su carpeta."""
    import csv
    from .analizar import NULO, OpcionesAnalisis, analizar
    filas = list(csv.reader(io.StringIO(texto_csv), delimiter=","))
    buf = io.BytesIO()
    resumen = []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, fila in enumerate(filas[1:], start=1):
            if not fila:
                continue
            args = [x if x != "" else NULO for x in fila[0].split(";")]
            _, salida, informe = analizar(None, OpcionesAnalisis.desde_lista(args[2:]), None, res=_estado["res"])
            for nombre, datos in salida.ficheros.items():
                z.writestr(f"fila{n}/{nombre}", datos if isinstance(datos, bytes) else str(datos))
            resumen.append({"fila": n, "ficheros": len(salida.ficheros), "filtros": informe.get("filtros", {})})
    return buf.getvalue(), _json(resumen)


def resultados_ficheros():
    """Nombres y tamaños de los ficheros de los resultados abiertos (para descargarlos uno a uno)."""
    return _json([{"nombre": k, "bytes": len(v)} for k, v in sorted(_estado["bytes"].items())])


def resultado_fichero(nombre):
    return bytes(_estado["bytes"][nombre])


def resultados_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in _estado["bytes"].items():
            z.writestr(k, bytes(v))
    return buf.getvalue()
