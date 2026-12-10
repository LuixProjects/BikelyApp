"""API web opcional (FastAPI). La webapp funciona sin ella (Pyodide); sirve para:

- Simulaciones largas en un ordenador potente: POST /api/simular (ficheros + parámetros) -> ZIP.
- Rutas reales de openrouteservice sin exponer la clave en el navegador: GET /api/ruta.

Arranque:  ORS_API_KEY=... biciapp servidor --puerto 8000
"""
import io
import json
import os

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from .simulacion import ParametrosSimulacion, ejecutar_simulacion

app = FastAPI(title="BiciApp API")
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get("BICI_ORIGENES", "*").split(","),
                   allow_methods=["*"], allow_headers=["*"])


@app.get("/api/estado")
def estado():
    return {"ok": True, "rutas": bool(os.environ.get("ORS_API_KEY"))}


@app.post("/api/simular")
async def api_simular(ficheros: list[UploadFile] = File(...), parametros: str = Form("{}")):
    datos = {f.filename: await f.read() for f in ficheros}
    p = ParametrosSimulacion.desde_dict(json.loads(parametros))
    try:
        _, resumen, salida = ejecutar_simulacion(datos, p, None)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return Response(salida.zip(), media_type="application/zip",
                    headers={"X-Resumen": resumen, "Content-Disposition": "attachment; filename=resultados.zip"})


@app.get("/api/ruta")
def api_ruta(origen: str, destino: str, modo: str = "cycling-regular"):
    """origen/destino: "lon,lat". Devuelve la geometría GeoJSON de la ruta de openrouteservice."""
    clave = os.environ.get("ORS_API_KEY")
    if not clave:
        raise HTTPException(503, "Falta la variable de entorno ORS_API_KEY")
    if modo not in ("cycling-regular", "foot-walking"):
        raise HTTPException(400, "modo no válido")
    import requests
    r = requests.post(f"https://api.openrouteservice.org/v2/directions/{modo}/geojson",
                      json={"coordinates": [list(map(float, origen.split(","))), list(map(float, destino.split(",")))]},
                      headers={"Authorization": clave}, timeout=30)
    if r.status_code != 200:
        raise HTTPException(r.status_code, r.text[:300])
    return r.json()["features"][0]["geometry"]
