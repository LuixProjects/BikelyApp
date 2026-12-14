# BiciApp Web

**ES** · Simulación y análisis de sistemas de bicicletas compartidas (TFG), ahora multiplataforma y con interfaz web. **EN** · Bike-sharing simulation and analysis, now cross-platform with a web interface.

## Uso / Usage

| | ES | EN |
|---|---|---|
| Webapp sin Node (versión compilada) | `python3 tools/servir.py` (o `./run.sh`, `run.bat` en Windows) | same |
| Webapp para desarrollo | `cd web && npm ci && npm run dev` | same |
| Línea de comandos | `pip install -e .` y `biciapp simular ...`, `biciapp analizar ...` | same |
| Servidor opcional | `pip install -e .[servidor]` y `biciapp servidor` | same |

La webapp ejecuta el núcleo Python (`bicicore`) **en tu navegador** con Pyodide: no hay servidor y tus datos nunca salen de tu equipo.
Se publica en GitHub Pages con el flujo `.github/workflows/pages.yml` (activar Pages con origen «GitHub Actions»). **El sitio es público pero no incluye ningún dato**: cada persona abre sus propias carpetas de datos o resultados.
The web app runs the Python core in your browser (Pyodide): no server, your data never leaves your machine. The published site contains code only, no datasets.

Pestañas / Tabs: **Analizar** (panel lateral: carpeta, matriz, agrupar, estaciones, días, vista, filtros, paleta y exportar; mapas, gráficas y línea de tiempo), **Simular**, **Generar datos**, **Herramientas** (restar, entropía, lotes macroCSV). Idioma ES/EN en la barra superior.

Rutas por calle (opcional): clave propia de openrouteservice en Ajustes (⚙); se guarda solo en el navegador. Nunca incluyas claves en el repositorio.

## Contenido

- `bicicore/`: núcleo de cálculo en Python, sin interfaz gráfica.
- `web/`: webapp (Vite + TypeScript + MapLibre + Plotly + Pyodide).
- `legacy/`: código original de BiciApp, conservado como referencia.
- `tools/`: utilidades (generación de resultados de referencia con el código original).
- `tests/`: pruebas que comparan el núcleo nuevo con el original.

Los datos (`Datos/`, `Resultados_*`) **no** se incluyen en el repositorio.

## Resultados de referencia

Las pruebas comparan el núcleo nuevo con la salida exacta del código original. Para generarla hace falta el
entorno original (Python 3.9, pandas 1.5.1, numpy 1.23.4, matplotlib 3.6.2, sqlalchemy 1.4.43):

```bash
uv venv -p 3.9 .venv-legacy
VIRTUAL_ENV=.venv-legacy uv pip install pandas==1.5.1 numpy==1.23.4 matplotlib==3.6.2 sqlalchemy==1.4.43
.venv-legacy/bin/python tools/generar_referencias.py --datos ../BiciApp/Datos
```

Después:

```bash
pip install -e .[dev]
BICI_DATOS=../BiciApp/Datos pytest
```

La prueba extremo a extremo del navegador está en `web/e2e/` (Playwright; necesita datos y referencias locales).

## Equivalencia con la versión original

Los resultados numéricos son idénticos (comparación exacta) en 8 escenarios de simulación, selección/agrupación de matrices, filtros, estadísticas,
generador, resta de carpetas y entropía, también ejecutando el núcleo en Pyodide. Diferencias conocidas: el módulo de *clustering* de la versión original
estaba desactivado y su clase no existe en el código, por lo que no se ha podido portar; los vídeos MP4 se sustituyen por vídeo WebM y HTML animado.
