import requests
import sqlite3
from datetime import datetime 

URL_FINDIC = "https://findic.cl/api/"

BASE_DATOS = "indicadores.db"

TIMEOUT = 10

CODIGOS_VALIDOS = {
"uf",
"dolar",
"euro",
"utm",
"ipc",
"imacec",
"tpm",
"ivp",
"libra_cobre",
"tasa_desempleo",
"dolar_intercambio",
"ipsa",
"yen",
"bitcoin",
"ethereum",
"monero",
"solana",
""
}

HEADERS = {"User-Agent": "findic-docs-python/1.0",
"Accept": "application/json",
}

respuestaapi = requests.get(URL_FINDIC)

#codigo = 

datos = respuestaapi.json()

def consultar_api(codigo: str, fecha_str: str) -> dict:
    url = f"https://findic.cl/api/{codigo}/{fecha_str}"
    try:
        respuesta = requests.get(
            url,
            headers=HEADERS,
            timeout=TIMEOUT,
        )
        respuesta.raise_for_status()
        datos = respuesta.json()
        
    except requests.RequestException as e:
       print(f"Error al consultar API; {e}") 



inputapi = input("")
inputfecha = input("")

consultar_api(inputapi, inputfecha)

