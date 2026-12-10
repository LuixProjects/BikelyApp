import io
import json
import zipfile

import pytest

from conftest import DATOS, requiere

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from bicicore.servidor import app  # noqa: E402


def test_simular_por_api():
    carpeta = requiere(DATOS / "Marzo_Euclideo")
    c = TestClient(app)
    files = [("ficheros", (p.name, p.read_bytes())) for p in carpeta.iterdir()]
    r = c.post("/api/simular", files=files, data={"parametros": json.dumps({"dias": "1;2"})})
    assert r.status_code == 200, r.text
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert any("ResumenEjecucion" in n for n in z.namelist())
    assert c.get("/api/estado").json()["ok"]
