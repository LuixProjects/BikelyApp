#!/usr/bin/env python3
"""Sirve la webapp compilada (carpeta dist-local) con solo Python: no hace falta Node ni npm.

Uso:  python3 tools/servir.py [puerto]      ->  http://localhost:8000
Los mapas de fondo (OpenStreetMap) y las rutas por calle necesitan conexión a Internet.
"""
import http.server
import mimetypes
import os
import sys
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent / "dist-local"
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/javascript", ".js")


class Manejador(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(RAIZ), **k)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    if not (RAIZ / "index.html").exists():
        sys.exit(f"No existe {RAIZ}. Descomprime dist-local.tar.gz en la carpeta del proyecto (ver README).")
    puerto = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    url = f"http://localhost:{puerto}"
    print(f"BiciApp en {url}  (Ctrl+C para salir)")
    try:
        webbrowser.open(url)
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
