"""Fase 2: el núcleo nuevo produce exactamente los mismos resultados que el código original."""
import json

import pytest

from bicicore.simulacion import ParametrosSimulacion, ejecutar_simulacion
from comparar import diferencias
from conftest import DATOS, RAIZ, REFERENCIAS, requiere

ESCENARIOS = json.loads((RAIZ / "tools" / "escenarios.json").read_text())


def parametros(e):
    stress = e["stress"]
    estaciones = None
    if "+" in stress:
        stress, est = stress.split("+")
        estaciones = [int(x) for x in est.split(";")]
    return ParametrosSimulacion(delta=e["delta"], coste_andar=e["coste_andar"], stress=float(stress),
                                tipo_stress=e["tipo_stress"], estaciones_stress=estaciones,
                                dias=[int(x) for x in e["dias"].split(";")] if "dias" in e else None,
                                semilla=e.get("semilla", 0))


@pytest.mark.parametrize("esc", ESCENARIOS, ids=[e["id"] for e in ESCENARIOS])
def test_simulacion_identica(esc, tmp_path):
    ref = requiere(REFERENCIAS / esc["id"])
    ejecutar_simulacion(requiere(DATOS / esc["entrada"]), parametros(esc), tmp_path)
    assert diferencias(tmp_path, ref) == []
