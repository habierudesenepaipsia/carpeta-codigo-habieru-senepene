import requests
import sqlite3

URL_FINDIC = "https://findic.cl/"

data = requests.get(URLFINDIC)


inicializarbd = inicializar_bd()