"""Paletas de color de los mapas, idénticas a las que generaba seaborn/branca en la versión original."""
import colorsys

import numpy as np

from ._magma import MAGMA

PALETAS_POSITIVAS = ["magma", "verdes", "circulo"]
NOMBRES_PALETAS = {"magma": {"es": "Magma", "en": "Magma"},
                   "verdes": {"es": "Escala de verdes", "en": "Green scale"},
                   "circulo": {"es": "Círculo de colores", "en": "Circle of colors"}}
_ALIAS = {"magma": "magma", "escala de verdes": "verdes", "green scale": "verdes", "verdes": "verdes",
          "círculo de colores": "circulo", "circle of colors": "circulo", "circulo": "circulo"}


def _hex(rgb):
    return "#" + "".join(format(int(round(float(v) * 255)), "02x") for v in rgb)


def magma(n):
    """seaborn.color_palette("magma", n).as_hex()"""
    if n <= 0:
        return []
    bins = np.linspace(0, 1, int(n) + 2)[1:-1] * 256
    bins[bins == 256] = 255
    return [_hex(MAGMA[int(b)]) for b in bins]


def verdes(n):
    """Escala de verdes de la versión original (de verde oscuro a verde claro)."""
    gv = np.flip(np.linspace(1, 0.1, n).copy())
    return [_hex((0, r, 0)) for r in gv]


def circulo(_n=8):
    """seaborn.color_palette("hls", 8).as_hex()"""
    hues = np.linspace(0, 1, 9)[:-1] + 0.01
    hues %= 1
    hues -= hues.astype(int)
    return [_hex(colorsys.hls_to_rgb(h, 0.6, 0.65)) for h in hues]


def paleta(nombre, n):
    clave = _ALIAS.get(str(nombre).lower(), "magma") if nombre else "magma"
    return {"magma": magma, "verdes": verdes, "circulo": circulo}[clave](n)


def lineal_azul_rojo(valor, vmax, vmin=0.0):
    """branca LinearColormap(['blue', 'red'], vmin, vmax)(valor)"""
    if vmax == vmin:
        t = 0.0
    else:
        t = min(max((valor - vmin) / (vmax - vmin), 0.0), 1.0)
    rgb = (t, 0.0, 1.0 - t)
    return "#" + "".join(format(int(u * 255.9999999999), "02x") for u in rgb)
