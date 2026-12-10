"""Acceso uniforme a ficheros: una carpeta del disco o un diccionario {nombre: bytes} (navegador)."""
import io
import os
import re
from pathlib import Path

import pandas as pd


_E = [10.0 ** i for i in range(309)]


def precise_xstrtod(texto: str) -> float:
    """Convierte texto a float con el mismo algoritmo que pandas 1.5 (``precise_xstrtod`` de su tokenizer).

    Ese algoritmo solo usa los 17 primeros dígitos (contando ceros a la izquierda) y divide por una potencia
    de 10, así que a veces difiere en el último bit del valor exacto. El programa original leía así todos
    sus CSV; reproducirlo es necesario para obtener exactamente los mismos resultados.
    """
    p, n = 0, len(texto)
    while p < n and texto[p] == " ":
        p += 1
    negativo = False
    if p < n and texto[p] in "+-":
        negativo = texto[p] == "-"
        p += 1
    numero, exponente, digitos, decimales = 0.0, 0, 0, 0
    while p < n and texto[p].isdigit():
        if digitos < 17:
            numero = numero * 10.0 + (ord(texto[p]) - 48)
            digitos += 1
        else:
            exponente += 1
        p += 1
    if p < n and texto[p] == ".":
        p += 1
        while digitos < 17 and p < n and texto[p].isdigit():
            numero = numero * 10.0 + (ord(texto[p]) - 48)
            p += 1
            digitos += 1
            decimales += 1
        while p < n and texto[p].isdigit():
            p += 1
        exponente -= decimales
    if digitos == 0:
        return float(texto)
    if negativo:
        numero = -numero
    if p < n and texto[p] in "eE":
        q = texto[p + 1:].strip()
        exponente += int(q) if q else 0
    if exponente > 308:
        return float("inf") if not negativo else float("-inf")
    if exponente > 0:
        numero *= _E[exponente]
    elif exponente < -308:
        if exponente < -616:
            return 0.0
        numero /= _E[-308 - exponente]
        numero /= _E[308]
    else:
        numero /= _E[-exponente]
    return numero


def leer_csv(origen, **kw):
    """read_csv que reproduce cómo leía los decimales pandas 1.5 (la versión del programa original).

    Las versiones modernas de pandas leen los decimales de forma exacta, lo que cambia el último bit de
    algunas distancias y, con ello, los resultados. Aquí se vuelven a convertir las columnas decimales con
    ``precise_xstrtod`` para obtener exactamente los mismos números que la versión original.
    """
    if isinstance(origen, (bytes, bytearray)):
        origen = io.BytesIO(origen)
    datos = origen.read() if hasattr(origen, "read") else open(origen, "rb").read()
    if isinstance(datos, str):
        datos = datos.encode("utf-8")
    df = pd.read_csv(io.BytesIO(datos), **kw)
    flotantes = [c for c in df.columns if df[c].dtype.kind == "f"]
    if flotantes:
        crudo = pd.read_csv(io.BytesIO(datos), dtype=str, keep_default_na=False, **kw)
        cache = {}
        for c in flotantes:
            valores = df[c].to_numpy().copy()
            for i, t in enumerate(crudo[c].tolist()):
                if valores[i] == valores[i]:  # no NaN
                    v = cache.get(t)
                    if v is None:
                        v = cache[t] = precise_xstrtod(t)
                    valores[i] = v
            df[c] = valores
    return df


class Fuente:
    """Conjunto de ficheros de entrada o de resultados."""

    def __init__(self, origen):
        if isinstance(origen, Fuente):
            self._dir, self._ficheros = origen._dir, origen._ficheros
        elif isinstance(origen, dict):
            self._dir, self._ficheros = None, {Path(k).name: v for k, v in origen.items()}
        else:
            self._dir, self._ficheros = Path(origen), None
            if not self._dir.is_dir():
                raise FileNotFoundError(f"No existe la carpeta {self._dir}")

    @property
    def nombre(self):
        return self._dir.name if self._dir is not None else ""

    def nombres(self):
        if self._dir is not None:
            return sorted(os.listdir(self._dir))
        return sorted(self._ficheros)

    def buscar(self, patron):
        """Ficheros cuyo nombre contiene el patrón (expresión regular), en orden alfabético."""
        return [n for n in self.nombres() if re.search(patron, n)]

    def buscar_uno(self, patron, obligatorio=True):
        r = self.buscar(patron)
        if not r:
            if obligatorio:
                raise FileNotFoundError(f"No se encuentra ningún fichero que contenga '{patron}'")
            return None
        return r[0]

    def bytes(self, nombre):
        if self._dir is not None:
            return (self._dir / nombre).read_bytes()
        v = self._ficheros[nombre]
        return v.encode() if isinstance(v, str) else bytes(v)

    def texto(self, nombre):
        return self.bytes(nombre).decode("utf-8")

    def csv(self, nombre, **kw):
        return leer_csv(io.BytesIO(self.bytes(nombre)), **kw)


class Salida:
    """Destino de ficheros de salida: una carpeta o un diccionario en memoria."""

    def __init__(self, destino=None):
        self._dir = Path(destino) if destino is not None else None
        self.ficheros = {}
        if self._dir is not None:
            self._dir.mkdir(parents=True, exist_ok=True)

    def escribir(self, nombre, contenido):
        if isinstance(contenido, str):
            contenido = contenido.encode("utf-8")
        if self._dir is not None:
            (self._dir / nombre).write_bytes(contenido)
        else:
            self.ficheros[nombre] = contenido
        return nombre

    def csv(self, nombre, df, index=False):
        return self.escribir(nombre, df.to_csv(index=index))

    def zip(self):
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for k, v in self.ficheros.items():
                z.writestr(k, v)
        return buf.getvalue()
