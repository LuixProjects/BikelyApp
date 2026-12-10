"""Análisis completo de una carpeta de resultados (equivalente a EjecutadorCMD.analizarCMD).

Recibe las mismas opciones que la CLI original (texto) y genera los mismos productos: la matriz deseada en
CSV, gráficas (PNG si hay matplotlib, y siempre HTML interactivo), mapas HTML y ficheros de filtrado.
"""
import math
from dataclasses import dataclass, fields
from typing import Optional

from . import analisis, exportar, mapas
from .estadisticas import Estadisticas
from .filtrador import Filtrador, obtener_operador
from .fuentes import Salida
from .util import nombre_fichero

NULO = "_"


@dataclass
class OpcionesAnalisis:
    matrices: str = "0"                         # "0;1" suma, "(-)0;6" resta, -1 = matriz custom
    delta_media: Optional[str] = None           # nuevo delta por media
    delta_acumulado: Optional[str] = None       # nuevo delta por acumulación
    grafica_media_estacion: Optional[str] = None       # "estacion-dias" (dias: "1;2" o "all")
    grafica_acumulada_estacion: Optional[str] = None   # "estacion-dias"
    grafica_dias: Optional[str] = None                 # "dias-M|A[-Frec]"
    grafica_comparar_estaciones: Optional[str] = None  # "e1;e2-dias1#dias2"
    grafica_comparar_matrices: Optional[str] = None    # "delta-e1;e2-e3;e4-M|A"
    mapa_densidad: Optional[str] = None         # "i1;i2[+est1;est2]"
    mapa_densidad_video: Optional[str] = None   # "inicio:fin|end[+est1;est2]"
    mapa_voronoi: Optional[str] = None          # "i1;i2"
    mapa_circulos: Optional[str] = None         # "i1;i2[+est][-L]"
    mapa_desplazamientos: Optional[str] = None  # "instante;deltaOrigen;deltaNuevo;accion;tipo"
    filtro_estaciones_valor: Optional[str] = None        # ">=80;veces;dia"
    filtro_estaciones_valor_dias: Optional[str] = None   # ">=80;veces;dias|all;diasPerdon"
    filtro_horas_valor: Optional[str] = None             # ">=80;porcentajeEstaciones"
    filtro_porcentaje_tiempo: Optional[str] = None       # ">=80-est1;est2"

    @classmethod
    def desde_lista(cls, args):
        """Lista posicional de la CLI original (a partir de la ruta de salida)."""
        nombres = [f.name for f in fields(cls)]
        vals = {}
        for n, v in zip(nombres, args):
            vals[n] = None if v in (None, "", NULO) else v
        return cls(**vals)


def _dias(texto, total):
    return list(range(total)) if texto == "all" else list(map(int, texto.split(";")))


def analizar(origen, opciones: OpcionesAnalisis, destino=None, res=None):
    """Ejecuta el análisis y devuelve (matriz_deseada, salida, informe)."""
    o = opciones
    res = res or analisis.cargar_resultados(origen)
    salida = Salida(destino)
    delta = res.delta
    nf = lambda n, e: nombre_fichero(n, e, delta, res.stress, res.coste_andar)
    informe = {}

    sel = o.matrices
    restar = "(-)" in sel
    if restar:
        sel = sel.split(")")[1]
    ids = list(map(int, sel.split(";")))
    m = analisis.seleccionar_matriz(res, ids, restar=restar)

    if o.delta_media:
        m = analisis.cambiar_delta(m, delta, int(o.delta_media), media=True)
        delta = int(o.delta_media)
    if o.delta_acumulado:
        m = analisis.cambiar_delta(m, delta, int(o.delta_acumulado), media=False)
        delta = int(o.delta_acumulado)
    dias_matriz = int(m.shape[0] / 24)
    salida.csv(nf("ficheroMatrizDeseada", "csv"), m)
    informe["matriz"] = {"filas": int(m.shape[0]), "delta": delta}

    filtrador = Filtrador(m, delta)
    est = Estadisticas(m, delta)
    graficas = []
    if o.grafica_media_estacion:
        e, d = o.grafica_media_estacion.split("-")
        graficas.append(("GraficaMedia_Estacion" + e, est.grafica_media_estacion(int(e), _dias(d, dias_matriz))))
    if o.grafica_acumulada_estacion:
        e, d = o.grafica_acumulada_estacion.split("-")
        graficas.append(("GraficaAcumulado_Estacion" + e, est.grafica_acumulada_estacion(int(e), _dias(d, dias_matriz))))
    if o.grafica_dias:
        partes = o.grafica_dias.split("-")
        media = partes[1] == "M"
        frecuencia = "Frec" in o.grafica_dias
        dias = list(range(0, int(m.shape[0] / 24))) if "all" in partes[0] else list(map(int, partes[0].split(";")))
        graficas.append(("Grafica_Dias_" + str(dias), est.grafica_todas_estaciones(dias, frecuencia=frecuencia, media=media)))
    if o.grafica_comparar_estaciones:
        partes = o.grafica_comparar_estaciones.split("-")
        ests = list(map(int, partes[0].split(";")))
        dias = [_dias(x, int(m.shape[0] / 24)) for x in partes[1].split("#")[:len(ests)]]
        graficas.append(("Grafica_Comparacion_Estaciones_" + str(ests),
                         est.grafica_comparar_estaciones(ests, dias, media=bool(o.delta_media))))
    if o.grafica_comparar_matrices and res.custom is not None:
        c = o.grafica_comparar_matrices.split("-")
        graficas.append(("Grafica_CompararMatrices_", est.grafica_comparar_matrices(
            res.custom, int(c[0]), list(map(int, c[1].split(";"))), list(map(int, c[2].split(";"))), media=c[3] == "M")))
    for nombre, g in graficas:
        salida.escribir(nf(nombre, "html"), exportar.html_grafica(g))
        png = exportar.png_grafica(g)
        if png:
            salida.escribir(nf(nombre, "png"), png)
    informe["graficas"] = [g for _, g in graficas]

    def estaciones_de(texto):
        if "+" in texto:
            a, b = texto.split("+")
            return a, list(map(int, b.split(";")))
        return texto, []

    if o.mapa_densidad:
        cad, ests = estaciones_de(o.mapa_densidad)
        for i in map(int, cad.split(";")):
            datos = mapas.densidad(m, res.coordenadas, i, ests or None)
            salida.escribir(nf("MapaDensidad_instante" + str(i), "html"), exportar.html_mapa(datos, "densidad", f"Densidad, instante {i}"))
    if o.mapa_densidad_video:
        cad, ests = estaciones_de(o.mapa_densidad_video)
        a, b = cad.split(":")
        fin = len(m) - 1 if b == "end" else int(b)
        texto = str(ests) if ests else "TODAS"
        salida.escribir(nf(f"video_densidad{a}__{fin}_{texto}", "html"),
                        exportar.html_densidad_animada(m, res.coordenadas, int(a), fin, ests or None))
    if o.mapa_voronoi:
        pol = mapas.poligonos_voronoi(res.coordenadas)
        for i in map(int, o.mapa_voronoi.split(";")):
            datos = mapas.voronoi(m, res.coordenadas, i, poligonos=pol)
            salida.escribir(nf("MapaVoronoi_instante" + str(i), "html"), exportar.html_mapa(datos, "voronoi", f"Voronoi, instante {i}"))
    if o.mapa_circulos:
        cad = o.mapa_circulos.split("-")[0]
        cad, ests = estaciones_de(cad)
        for i in map(int, cad.split(";")):
            datos = mapas.circulos(m, res.coordenadas, i, ests or None)
            salida.escribir(nf("MapaCirculos_instante" + str(i), "html"), exportar.html_mapa(datos, "circulos", f"Círculos, instante {i}"))
    if o.mapa_desplazamientos:
        p = o.mapa_desplazamientos.split(";")
        d = res.matrices["Desplazamientos"]
        if int(p[1]) < int(p[2]):
            from .agrupador import colapsar_desplazamientos
            d = colapsar_desplazamientos(d, int(p[1]), int(p[2]))
        datos = mapas.desplazamientos(d, res.coordenadas, int(p[0]), int(p[3]), bool(int(p[4])))
        salida.escribir(nf("MapaDesplazamientos_instante" + p[0], "html"),
                        exportar.html_mapa(datos, "desplazamientos", f"Desplazamientos, instante {p[0]}"))

    filtros = {}
    if o.filtro_estaciones_valor:
        p = o.filtro_estaciones_valor.split(";")
        op, valor, n = obtener_operador(p[0])
        r = filtrador.estaciones_superiores_a_valor(float(valor), int(p[1]), int(p[2]), operador=op)
        salida.escribir(nf("Filtrado_Estaciones" + n + "Valor_" + n + str(valor) + "_" + p[1] + "_" + p[2], "txt"), str(r))
        filtros["estaciones_valor"] = r
    if o.filtro_estaciones_valor_dias:
        p = o.filtro_estaciones_valor_dias.split(";")
        op, valor, n = obtener_operador(p[0])
        if p[2] != "all":
            # En la versión original los días iban separados por ';' (que choca con el separador de campos y solo
            # permitía un día); aquí también se aceptan varios días separados por '#' o ','.
            dias = list(map(int, p[2].replace(",", "#").split("#")))
            perdon = int(p[3])
        else:
            dias = list(range(0, math.trunc(m.shape[0] / ((60 / delta) * 24))))
            perdon = int(p[3])
        r = filtrador.estaciones_superiores_a_valor_en_dias(float(valor), int(p[1]), dias, dias_perdon=perdon, operador=op)
        salida.escribir(nf("Filtrado_Estaciones" + n + "Valor_" + n + str(valor) + "_" + p[1] + "_" + str(dias) + "_" + str(perdon), "txt"), str(r))
        filtros["estaciones_valor_dias"] = r
    if o.filtro_horas_valor:
        p = o.filtro_horas_valor.split(";")
        op, valor, n = obtener_operador(p[0])
        r = filtrador.horas_con_porcentaje_estaciones(int(valor), int(p[1]), operador=op)
        salida.escribir(nf("Filtrado_Horas" + n + "PorcEstaciones_" + n + str(valor) + "_" + p[1], "txt"), str(r))
        filtros["horas_valor"] = r
    if o.filtro_porcentaje_tiempo:
        c = o.filtro_porcentaje_tiempo.split("-")
        op, valor, n = obtener_operador(c[0])
        ests = list(map(int, c[1].split(";")))
        r = filtrador.porcentaje_tiempo_estaciones(int(valor), ests, operador=op)
        salida.escribir(nf("Filtrado_PorcentajeTiempo_" + n + str(valor) + "-" + str(ests), "txt"), str(r))
        filtros["porcentaje_tiempo"] = float(r)
    informe["filtros"] = filtros
    return m, salida, informe
