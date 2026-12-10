# BiciApp Web

Nueva versión multiplataforma de BiciApp (TFG): simulación y análisis de sistemas de bicicletas compartidas.

- `bicicore/`: núcleo de cálculo en Python, sin interfaz gráfica.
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
