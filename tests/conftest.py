import os
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
DATOS = Path(os.environ.get("BICI_DATOS", RAIZ.parent / "BiciApp" / "Datos"))
REFERENCIAS = Path(os.environ.get("BICI_REFERENCIAS", RAIZ / "referencias"))


def requiere(ruta: Path):
    if not ruta.exists():
        pytest.skip(f"No existe {ruta}. Define BICI_DATOS / BICI_REFERENCIAS (ver README).")
    return ruta
