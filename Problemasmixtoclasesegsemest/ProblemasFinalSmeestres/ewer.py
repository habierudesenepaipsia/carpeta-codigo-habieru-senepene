import requests

import sqlite3

from datetime import datetime

URLFINDIC = "https://findic.cl/api"

NAMEBD = "indicadores_bd"

TIMEOUT = 10

CODIGOSVALIDOS = {
    "uf"
    "dolar"
    "euro"
    "utm"
    "ipc"
    "imacec"
    "tpm"
    "ivp"
    "libra_cobre"
    "tasa_desempleo"
    "dolar_intercambio"
    "ipsa"
    "yen"
    "bitcoin"
    "ethereum"
    "monero"
    "solana"
}

HEADERS = {
    "User-Agent": "SistemaIndicadoresChile/1.0 (Python requests)",
    "Accept": "application/json",
}

def inicializar_bd():
    conn = None
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS indicadores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT NOT NULL,
                nombre TEXT NOT NULL,
                unidad_medida TEXT NOT NULL,
                fecha TEXT NOT NULL,
                valor REAL NOT NULL,
                UNIQUE(codigo, fecha)
            )
            """
        )
        conn.commit()
    except sqlite3.Error as e:
        print(f"[Error BD] No se pudo inicializar la base de datos: {e}")
        raise
    finally:
        if conn:
            conn.close()
    


codigo_limpio = codigo.strip().lower()

