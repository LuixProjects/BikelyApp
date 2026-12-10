"""Nombres de las matrices de salida y valores por defecto (mismos que la versión original)."""

PETICION_SOLICITAR_BICI = "-1"
PETICION_DEJAR_BICI = "1"

KMS_DEJAR_BICI = 'Kilometros_Dejar'
KMS_COGER_BICI = 'Kilometros_Coger'
PETICIONES_NORESUELTAS_COGER_BICI = 'Peticiones_NoResueltas_Coger'
PETICIONES_NORESUELTAS_SOLTAR_BICI = 'Peticiones_NoResueltas_Dejar'
PETICIONES_RESUELTAS_COGER_BICI = 'Peticiones_Resueltas_Coger'
PETICIONES_RESUELTAS_SOLTAR_BICI = 'Peticiones_Resueltas_Dejar'
OCUPACION = 'Ocupacion_Original'
OCUPACION_RELATIVA = 'Ocupacion_Relativa'
DESPLAZAMIENTOS = 'Desplazamientos'
KMS_FICTICIOS_COGER = 'Kilometros_Ficticios_Coger'
KMS_FICTICIOS_DEJAR = 'Kilometros_Ficticios_Dejar'
PETICIONES_NORESUELTAS_FICTICIAS_COGER_BICI = 'Peticiones_NoResueltas_Ficticia_Coger'
PETICIONES_NORESUELTAS_FICTICIAS_DEJAR_BICI = 'Peticiones_NoResueltas_Ficticia_Dejar'
PETICIONES_RESUELTAS_FICTICIAS_COGER_BICI = 'Peticiones_Resueltas_Ficticias_Coger'
PETICIONES_RESUELTAS_FICTICIAS_DEJAR_BICI = 'Peticiones_Resueltas_Ficticias_Dejar'

# El orden importa: el índice de cada matriz es el que usa la CLI (analizar 0;1;...).
LISTA_MATRICES = [OCUPACION, OCUPACION_RELATIVA, KMS_COGER_BICI, KMS_DEJAR_BICI, PETICIONES_RESUELTAS_COGER_BICI,
                  PETICIONES_RESUELTAS_SOLTAR_BICI, PETICIONES_NORESUELTAS_COGER_BICI,
                  PETICIONES_NORESUELTAS_SOLTAR_BICI, KMS_FICTICIOS_COGER, KMS_FICTICIOS_DEJAR,
                  PETICIONES_RESUELTAS_FICTICIAS_COGER_BICI, PETICIONES_RESUELTAS_FICTICIAS_DEJAR_BICI,
                  PETICIONES_NORESUELTAS_FICTICIAS_COGER_BICI, PETICIONES_NORESUELTAS_FICTICIAS_DEJAR_BICI,
                  DESPLAZAMIENTOS]

# Matrices "estación x instante" (todas menos desplazamientos).
MATRICES_ESTACION = LISTA_MATRICES[:-1]

COLUMNAS_DESPLAZAMIENTOS = ['Estacion origen', 'Estacion final', 'tipo de peticion', 'Utemporal',
                            'Cantidad_peticiones', 'RealFicticio']

CARACTER_NULO_CMD = "_"

# Matrices que se restan en "restar directorios" (mismo orden que la versión original).
MATRICES_RESTA = [OCUPACION, OCUPACION_RELATIVA, PETICIONES_RESUELTAS_COGER_BICI, PETICIONES_RESUELTAS_SOLTAR_BICI,
                  PETICIONES_RESUELTAS_FICTICIAS_COGER_BICI, PETICIONES_RESUELTAS_FICTICIAS_DEJAR_BICI,
                  PETICIONES_NORESUELTAS_COGER_BICI, PETICIONES_NORESUELTAS_SOLTAR_BICI,
                  PETICIONES_NORESUELTAS_FICTICIAS_COGER_BICI, PETICIONES_NORESUELTAS_FICTICIAS_DEJAR_BICI,
                  KMS_COGER_BICI, KMS_DEJAR_BICI, KMS_FICTICIOS_COGER, KMS_FICTICIOS_DEJAR]

NOMBRES = {
    "es": {
        OCUPACION: "Ocupación", OCUPACION_RELATIVA: "Ocupación relativa (%)",
        KMS_COGER_BICI: "Km para coger bici", KMS_DEJAR_BICI: "Km para dejar bici",
        PETICIONES_RESUELTAS_COGER_BICI: "Peticiones resueltas de coger",
        PETICIONES_RESUELTAS_SOLTAR_BICI: "Peticiones resueltas de dejar",
        PETICIONES_NORESUELTAS_COGER_BICI: "Peticiones no resueltas de coger",
        PETICIONES_NORESUELTAS_SOLTAR_BICI: "Peticiones no resueltas de dejar",
        KMS_FICTICIOS_COGER: "Km ficticios para coger", KMS_FICTICIOS_DEJAR: "Km ficticios para dejar",
        PETICIONES_RESUELTAS_FICTICIAS_COGER_BICI: "Peticiones ficticias resueltas de coger",
        PETICIONES_RESUELTAS_FICTICIAS_DEJAR_BICI: "Peticiones ficticias resueltas de dejar",
        PETICIONES_NORESUELTAS_FICTICIAS_COGER_BICI: "Peticiones ficticias no resueltas de coger",
        PETICIONES_NORESUELTAS_FICTICIAS_DEJAR_BICI: "Peticiones ficticias no resueltas de dejar",
        DESPLAZAMIENTOS: "Desplazamientos",
    },
    "en": {
        OCUPACION: "Occupancy", OCUPACION_RELATIVA: "Relative occupancy (%)",
        KMS_COGER_BICI: "Kilometers to pick a bicycle", KMS_DEJAR_BICI: "Kilometers to drop a bicycle",
        PETICIONES_RESUELTAS_COGER_BICI: "Solved petitions to pick a bicycle",
        PETICIONES_RESUELTAS_SOLTAR_BICI: "Solved petitions to drop a bicycle",
        PETICIONES_NORESUELTAS_COGER_BICI: "Not solved petitions to pick a bicycle",
        PETICIONES_NORESUELTAS_SOLTAR_BICI: "Not solved petitions to drop a bicycle",
        KMS_FICTICIOS_COGER: "Unreal kilometers to pick a bicycle",
        KMS_FICTICIOS_DEJAR: "Unreal kilometers to drop a bicycle",
        PETICIONES_RESUELTAS_FICTICIAS_COGER_BICI: "Solved unreal petitions to pick a bicycle",
        PETICIONES_RESUELTAS_FICTICIAS_DEJAR_BICI: "Solved unreal petitions to drop a bicycle",
        PETICIONES_NORESUELTAS_FICTICIAS_COGER_BICI: "Not solved unreal petitions to pick a bicycle",
        PETICIONES_NORESUELTAS_FICTICIAS_DEJAR_BICI: "Not solved unreal petitions to drop a bicycle",
        DESPLAZAMIENTOS: "Displacements",
    },
}
