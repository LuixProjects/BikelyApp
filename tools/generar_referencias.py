"""Genera las salidas de referencia ejecutando el código original (carpeta legacy/).

Uso: python tools/generar_referencias.py [--datos RUTA_DATOS] [--salida referencias] [--python PY_LEGACY]

Debe ejecutarse con un intérprete que tenga las versiones originales
(Python 3.9, pandas 1.5.1, numpy 1.23.4, matplotlib 3.6.2, sqlalchemy 1.4.43), para que la referencia
sea exactamente lo que produce la versión actual del TFG.
"""
import argparse, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", default=os.environ.get("BICI_DATOS", str(RAIZ.parent / "BiciApp" / "Datos")))
    ap.add_argument("--salida", default=str(RAIZ / "referencias"))
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--solo", nargs="*")
    a = ap.parse_args()
    escenarios = json.loads((RAIZ / "tools" / "escenarios.json").read_text())
    if a.solo:
        escenarios = [e for e in escenarios if e["id"] in a.solo]

    def correr(e):
        salida = Path(a.salida) / e["id"]
        if salida.exists():
            for f in salida.iterdir():
                f.unlink()
        cmd = [a.python, str(RAIZ / "tools" / "legacy_simular.py"), str(RAIZ / "legacy"),
               str(Path(a.datos) / e["entrada"]), str(salida), e["stress"], str(e["tipo_stress"]),
               str(e["coste_andar"]), str(e["delta"]), e.get("dias", "_"), str(e.get("semilla", 0))]
        r = subprocess.run(cmd, capture_output=True, text=True)
        return e["id"], r.returncode, (r.stdout + r.stderr).strip().splitlines()[-2:]

    with ThreadPoolExecutor(4) as ex:
        for id_, rc, cola in ex.map(correr, escenarios):
            print(("OK " if rc == 0 else "ERROR ") + id_, *cola, sep="\n   ")

    if not a.solo:
        # Referencias de análisis: agregación, filtros, estadísticas, generador, resta y entropía
        r = subprocess.run([a.python, str(RAIZ / "tools" / "legacy_analisis.py"), str(RAIZ / "legacy"),
                            str(Path(a.salida) / "marzo_reales"), str(Path(a.salida) / "capacidad21_reales"),
                            str(Path(a.datos) / "Marzo_Reales"), str(Path(a.salida) / "analisis")],
                           capture_output=True, text=True)
        print(("OK " if r.returncode == 0 else "ERROR ") + "analisis", (r.stdout + r.stderr).strip()[-300:])

if __name__ == "__main__":
    main()
