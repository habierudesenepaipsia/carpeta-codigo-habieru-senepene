import requests 
import sqlite3
import json

URLUF = "https://findic.cl/api/uf/1-12-2026"
URLDOLAR = "https://findic.cl/api/dolar/1-12-2026"
URLEURO = "https://findic.cl/api/euro/1-12-2026"
URLUTM = "https://findic.cl/api/utm/1-12-2026"
URLIPC = "https://findic.cl/api/ipc/1-12-2026"
URLIMACEC = "https://findic.cl/api/imacec/1-12-2026"
URLTPM = "https://findic.cl/api/tpm/1-12-2026"
URLIVP = "https://findic.cl/api/ivp/1-12-2026"
URLLIBRACOB = "https://findic.cl/api/libra_cobre/1-12-2026"
URLTASADES = "https://findic.cl/api/tasa_desempleo/1-12-2026"
URLDOLINTERCAM = "https://findic.cl/api/dolar_intercambio/1-12-2026"
URLIPSA = "https://findic.cl/api/ipsa/1-12-2026"
URLYEN = "https://findic.cl/api/yen/1-12-2026"
URLBITCOIN = "https://findic.cl/api/bitcoin /1-12-2026"
URLETHEREUM = "https://findic.cl/api/ethereum/1-12-2026"
URLMONERO = "https://findic.cl/api/monero/1-12-2026"
URLSOLAN = "https://findic.cl/api/solana/1-12-2026"

ANSWERPICO = requests.get(URLUF)
ANSWERPICO = requests.get(URLDOLAR)
ANSWERPICO = requests.get(URLEURO)
ANSWERPICO = requests.get(URLUTM)
ANSWERPICO = requests.get(URLIPC)
ANSWERPICO = requests.get(URLIMACEC)
ANSWERPICO = requests.get(URLTPM)
ANSWERPICO = requests.get(URLIVP)
ANSWERPICO = requests.get(URLLIBRACOB)
ANSWERPICO = requests.get(URLTASADES)
ANSWERPICO = requests.get(URLDOLINTERCAM)
ANSWERPICO = requests.get(URLIPSA)
ANSWERPICO = requests.get(URLYEN)
ANSWERPICO = requests.get(URLBITCOIN)
ANSWERPICO = requests.get(URLETHEREUM)
ANSWERPICO = requests.get(URLMONERO)
ANSWERPICO = requests.get(URLSOLAN)

def inicializar_bd();
    connectiondb = sqlite3