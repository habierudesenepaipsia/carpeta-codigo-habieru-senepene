
import sqlite3
from datetime import datetime

import requests

DB_NAME = "indicadores.db"
URL_BASE = "https://findic.cl/api"
TIMEOUT = 10  # segundos de espera máxima por la API

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ConsultaIndicadores/1.0)",
    "Accept": "application/json",
}

CODIGOS_VALIDOS = (
    "uf", "dolar", "euro", "utm", "ipc", "imacec", "tpm", "ivp",
    "libra_cobre", "tasa_desempleo", "dolar_intercambio", "ipsa",
    "yen", "bitcoin", "ethereum", "monero", "solana",
)


def inicializar_bd():

    conexion = sqlite3.connect(DB_NAME)  # crea el archivo si no existe
    try:
        conexion.execute(
            """
            CREATE TABLE IF NOT EXISTS indicadores (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo        TEXT NOT NULL,
                nombre        TEXT,
                unidad_medida TEXT,
                fecha         TEXT NOT NULL,   -- formato YYYY-MM-DD
                valor         REAL,
                UNIQUE(codigo, fecha)          -- evita duplicados
            )
            """
        )
        conexion.commit()
    finally:
        conexion.close() 


def validar_codigo(codigo):
    codigo_limpio = str(codigo).strip().lower()
    if codigo_limpio not in CODIGOS_VALIDOS:
        raise ValueError(
            f"Código '{codigo}' no soportado. Válidos: {', '.join(CODIGOS_VALIDOS)}"
        )
    return codigo_limpio


def validar_parametros(codigo, fecha_str):

    codigo_limpio = validar_codigo(codigo)

    try:
        fecha_dt = datetime.strptime(str(fecha_str).strip(), "%d-%m-%Y")
    except ValueError:
        raise ValueError(
            f"Fecha '{fecha_str}' inválida. Use el formato dd-mm-yyyy (ej: 23-09-2020)."
        )

    fecha_ddmmyyyy = fecha_dt.strftime("%d-%m-%Y")  
    fecha_iso = fecha_dt.strftime("%Y-%m-%d")   
    return codigo_limpio, fecha_ddmmyyyy, fecha_iso


def buscar_en_bd(codigo, fecha_iso):

    conexion = sqlite3.connect(DB_NAME)
    try:
        cursor = conexion.execute(
            "SELECT codigo, nombre, unidad_medida, fecha, valor "
            "FROM indicadores WHERE codigo = ? AND fecha = ?",
            (codigo, fecha_iso),
        )
        fila = cursor.fetchone()
        if fila is None:
            return None
        return {
            "codigo": fila[0],
            "nombre": fila[1],
            "unidad_medida": fila[2],
            "fecha": fila[3],
            "valor": fila[4],
        }
    finally:
        conexion.close()



def consultar_api(codigo, fecha_ddmmyyyy=None):

    if fecha_ddmmyyyy:
        url = f"{URL_BASE}/{codigo}/{fecha_ddmmyyyy}"
    else:
        url = f"{URL_BASE}/{codigo}"

    respuesta = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    respuesta.raise_for_status() 
    return respuesta.json()



def _armar_registro(datos, codigo, punto):

    try:
        return {
            "codigo": codigo,
            "nombre": datos.get("nombre"),
            "unidad_medida": datos.get("unidad_medida"),
            "fecha": str(punto["fecha"])[:10], 
            "valor": float(punto["valor"]),
        }
    except (KeyError, TypeError) as error:
        raise ValueError("La API devolvió datos con un formato inesperado.") from error


def extraer_registro(datos, codigo):

    serie = datos.get("serie", [])
    if not serie:  
        print(f"No hay registro de '{codigo}' para esa fecha (la API devolvió serie vacía).")
        return None
    return _armar_registro(datos, codigo, serie[0])


SQL_INSERT = (
    "INSERT OR IGNORE INTO indicadores (codigo, nombre, unidad_medida, fecha, valor) "
    "VALUES (?, ?, ?, ?, ?)"
)  


def guardar_en_bd(registro):

    conexion = sqlite3.connect(DB_NAME)
    try:
        cursor = conexion.execute(
            SQL_INSERT,
            (
                registro["codigo"],
                registro["nombre"],
                registro["unidad_medida"],
                registro["fecha"],
                registro["valor"],
            ),
        )
        conexion.commit()  
        return cursor.rowcount
    except sqlite3.Error:
        conexion.rollback()
        raise
    finally:
        conexion.close()


def obtener_indicador(codigo, fecha_str):
    codigo, fecha_ddmmyyyy, fecha_iso = validar_parametros(codigo, fecha_str)

    registro = buscar_en_bd(codigo, fecha_iso)
    if registro is not None:
        registro["origen"] = "Base de Datos"
        return registro

    datos = consultar_api(codigo, fecha_ddmmyyyy)
    registro = extraer_registro(datos, codigo)
    if registro is None: 
        return None

    guardar_en_bd(registro)
    registro["origen"] = "API REST"
    return registro


def cargar_ultimo_mes(codigo):

    codigo = validar_codigo(codigo)
    datos = consultar_api(codigo)
    serie = datos.get("serie", [])
    if not serie:
        print(f"La API no devolvió registros para '{codigo}'.")
        return 0

    conexion = sqlite3.connect(DB_NAME)
    try:
        nuevos = 0
        for punto in serie:
            r = _armar_registro(datos, codigo, punto)
            cursor = conexion.execute(
                SQL_INSERT,
                (r["codigo"], r["nombre"], r["unidad_medida"], r["fecha"], r["valor"]),
            )
            nuevos += cursor.rowcount 
        conexion.commit()  
    except (sqlite3.Error, ValueError):
        conexion.rollback()  
        raise
    finally:
        conexion.close()

    print(f"Se insertaron {nuevos} registros nuevos de {len(serie)} recibidos para '{codigo}'.")
    return nuevos


def historial_desde_bd(codigo):

    conexion = sqlite3.connect(DB_NAME)
    try:
        filas = conexion.execute(
            "SELECT fecha, valor FROM indicadores WHERE codigo = ? ORDER BY fecha DESC",
            (codigo,),
        ).fetchall()
        minimo, maximo, promedio = conexion.execute(
            "SELECT MIN(valor), MAX(valor), AVG(valor) FROM indicadores WHERE codigo = ?",
            (codigo,),
        ).fetchone()
        return filas, minimo, maximo, promedio
    finally:
        conexion.close()


def mostrar_historial(codigo):
    codigo = validar_codigo(codigo)
    filas, minimo, maximo, promedio = historial_desde_bd(codigo)
    if not filas:
        print(f"No hay registros guardados de '{codigo}'. Use la opción 1 o 2 primero.")
        return
    print(f"\nHistorial de '{codigo}' ({len(filas)} registros, fecha descendente):")
    for fecha, valor in filas:
        print(f"  {fecha}   {valor:,.2f}")
    print("-" * 40)
    print(f"  Mínimo  : {minimo:,.2f}")
    print(f"  Máximo  : {maximo:,.2f}")
    print(f"  Promedio: {promedio:,.2f}")


def mostrar_registro(r):
    print("-" * 40)
    print(f"Indicador: {r['nombre']} ({r['codigo']})")
    print(f"Fecha    : {r['fecha']}")
    print(f"Valor    : {r['valor']:,.2f} {r['unidad_medida']}")
    print(f"Origen   : {r['origen']}")
    print("-" * 40)


def mostrar_menu():
    print("\n===== INDICADORES ECONÓMICOS DE CHILE =====")
    print("1. Consultar indicador por fecha")
    print("2. Precargar últimos 31 días de un indicador")
    print("3. Ver historial guardado (mínimo, máximo y promedio)")
    print("4. Salir")


def menu():
    while True:
        mostrar_menu()
        opcion = input("Elija una opción (1-4): ").strip()

        if opcion == "4":
            print("Hasta luego.")
            break

        try:
            if opcion == "1":
                codigo = input("Código del indicador (ej: uf, dolar, euro): ")
                fecha = input("Fecha (dd-mm-yyyy): ")
                registro = obtener_indicador(codigo, fecha)
                if registro is not None: 
                    mostrar_registro(registro)
            elif opcion == "2":
                codigo = input("Código del indicador a precargar: ")
                cargar_ultimo_mes(codigo)
            elif opcion == "3":
                codigo = input("Código del indicador: ")
                mostrar_historial(codigo)
            else:
                print("Opción inválida. Ingrese un número entre 1 y 4.")

        except requests.exceptions.Timeout:
            print("Error de red: la API tardó demasiado en responder (timeout).")
        except requests.exceptions.ConnectionError:
            print("Error de red: no hay conexión con findic.cl. Revise su internet.")
        except requests.exceptions.HTTPError as error:
            print(f"Error HTTP devuelto por la API: {error}")
        except requests.exceptions.RequestException as error:
            print(f"Error al consultar la API: {error}")
        except sqlite3.Error as error:
            print(f"Error en la base de datos: {error}")
        except ValueError as error:
            print(f"Dato inválido: {error}")


def main():
    try:
        inicializar_bd()
    except sqlite3.Error as error:
        print(f"No se pudo inicializar la base de datos: {error}")
        return
    menu()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nPrograma interrumpido por el usuario.")
