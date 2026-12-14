"""Línea de comandos multiplataforma de BiciApp.

Mantiene los comandos y argumentos posicionales de la versión original (main.py):

    biciapp simular ENTRADA SALIDA STRESS TIPO_STRESS COSTE_ANDAR DELTA [DIAS] [--semilla N]
    biciapp analizar ENTRADA SALIDA MATRICES DELTA_MEDIA DELTA_ACUM ... (17 opciones, "_" = sin usar)
    biciapp simuladorDeltasEstadistico CARPETA_DELTAS SALIDA DELTA DIAS RULETA [--semilla N]
    biciapp auxiliar CARPETA1 CARPETA2 SALIDA          (resta de resultados)
    biciapp macroCSV simular|analizar FICHERO.csv
    biciapp entropia CARPETA_RESULTADOS CAPACIDADES.csv SALIDA.csv
    biciapp servidor [--puerto 8000]                    (API web opcional)
"""
import argparse
import csv
import sys
from pathlib import Path

NULO = "_"


def _simular(args, semilla=None):
    from .simulacion import ParametrosSimulacion, ejecutar_simulacion
    entrada, salida, stress_txt, tipo, coste, delta = args[:6]
    dias = args[6] if len(args) > 6 and args[-1] != NULO else None
    estaciones = None
    if "+" in stress_txt:
        stress_txt, est = stress_txt.split("+")
        estaciones = [int(x) for x in est.split(";")]
    p = ParametrosSimulacion(delta=int(delta), coste_andar=float(coste), stress=float(stress_txt),
                             tipo_stress=int(float(tipo)), estaciones_stress=estaciones,
                             dias=[int(x) for x in dias.split(";")] if dias and dias != NULO else None,
                             semilla=semilla)
    _, resumen, _ = ejecutar_simulacion(entrada, p, salida, progreso=_barra)
    print("\nResumen:", resumen)


def _barra(fr, fase=None):
    n = int(fr * 40)
    sys.stderr.write("\r[" + "#" * n + "." * (40 - n) + f"] {fr * 100:5.1f}%")
    sys.stderr.flush()


def _analizar(args):
    from .analizar import OpcionesAnalisis, analizar
    entrada, salida = args[0], args[1]
    opciones = OpcionesAnalisis.desde_lista(args[2:])
    _, sal, informe = analizar(entrada, opciones, salida)
    for k, v in informe.get("filtros", {}).items():
        print(k, v)
    print(f"{len(sal.ficheros) or 'Ficheros'} guardados en {salida}")


def _generador(args, semilla=None):
    from .fuentes import Fuente, Salida
    from .generador import generar
    from .util import nombre_fichero
    carpeta, salida, delta, dias, ruleta = args[:5]
    f = Fuente(carpeta)
    nombre = (f.buscar("deltas") or f.buscar("Extraccion"))[0]
    r = generar(f.csv(nombre), int(delta), int(dias), metodo="ruleta" if int(ruleta) == 1 else "horas", semilla=semilla)
    Salida(salida).csv(nombre_fichero("deltasGeneradosEstadistica", "csv", int(delta), 0.0, 1.0), r)


def _restar(args):
    from .restar import restar_resultados
    print(f"Restando las matrices de {args[0]} menos las de {args[1]}")
    restar_resultados(args[0], args[1], args[2])


def _macro(tipo, ruta):
    with open(ruta, newline="") as f:
        filas = list(csv.reader(f, delimiter=","))
    for n, fila in enumerate(filas[1:], start=1):
        args = [x if x != "" else NULO for x in fila[0].split(";")]
        if tipo.lower() == "simular":
            _simular(args)
        elif tipo.lower() == "analizar":
            _analizar(args)
        print(f"Fila {n} terminada")


def _entropia(args):
    from .analisis import cargar_resultados, entropia
    from .fuentes import leer_csv
    res = cargar_resultados(args[0])
    cap = leer_csv(args[1]).to_numpy()
    entropia(res.matrices["Ocupacion_Original"], cap).to_csv(args[2], index=False)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    semilla = None
    if "--semilla" in argv:
        i = argv.index("--semilla")
        semilla = int(argv[i + 1])
        del argv[i:i + 2]
    if not argv or argv[0] in ("-h", "--help", "ayuda"):
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    c = cmd.lower()
    if c == "simular":
        _simular(args, semilla)
    elif c == "analizar":
        _analizar(args)
    elif c in ("simuladordeltasestadistico", "generar"):
        _generador(args, semilla)
    elif c in ("auxiliar", "restar"):
        _restar(args)
    elif c == "macrocsv":
        _macro(args[0], args[1])
    elif c == "entropia":
        _entropia(args)
    elif c == "servidor":
        p = argparse.ArgumentParser(prog="biciapp servidor")
        p.add_argument("--puerto", type=int, default=8000)
        p.add_argument("--host", default="127.0.0.1")
        a = p.parse_args(args)
        import uvicorn
        uvicorn.run("bicicore.servidor:app", host=a.host, port=a.puerto)
    else:
        print(f"Comando desconocido: {cmd}\n{__doc__}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
