"""Fase 1: las referencias generadas con el código original son reproducibles."""
import json

import pytest

from conftest import RAIZ, REFERENCIAS, requiere
from comparar import ficheros_por_matriz, MATRICES

ESCENARIOS = json.loads((RAIZ / "tools" / "escenarios.json").read_text())


@pytest.mark.parametrize("esc", ESCENARIOS, ids=[e["id"] for e in ESCENARIOS])
def test_referencia_completa(esc):
    carpeta = requiere(REFERENCIAS / esc["id"])
    f = ficheros_por_matriz(carpeta)
    for m in MATRICES + ["Resumen"]:
        assert m in f, f"falta {m} en {carpeta}"
