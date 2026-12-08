import sqlite3
from datetime import datetime
import requests

DB_NAME = "indicadores.db"
BASE_URL = "https://findic.cl/api"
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
}

HEADERS = {
    "User-Agent": "SistemaIndicadoresChile/1.0 (Python requests)",
    "Accept": "application/json",
}


# ==============================================================================
# ÍTEM 1: Creación del esquema y conexión a SQLite
# ==============================================================================
def inicializar_bd() -> None:
    """Crea la base de datos indicadores.db y la tabla indicadores si no existen."""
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


# ==============================================================================
# ÍTEM 2: Validación de código y normalización de fechas
# ==============================================================================
def validar_codigo(codigo: str) -> str:
    """Normaliza a minúsculas y valida que el código esté soportado."""
    codigo_limpio = codigo.strip().lower()
    if codigo_limpio not in CODIGOS_VALIDOS:
        codigos_str = ", ".join(sorted(CODIGOS_VALIDOS))
        raise ValueError(
            f"Código '{codigo}' no válido. Códigos soportados: {codigos_str}"
        )
    return codigo_limpio


def validar_parametros(codigo: str, fecha_str: str) -> tuple[str, str, str]:
    """
    Valida el código y la fecha en formato estricto dd-mm-yyyy.
    Retorna: (codigo_limpio, fecha_ddmmyyyy, fecha_iso).
    """
    codigo_limpio = validar_codigo(codigo)
    fecha_limpia = fecha_str.strip()
    try:
        fecha_dt = datetime.strptime(fecha_limpia, "%d-%m-%Y")
    except ValueError as e:
        raise ValueError(
            f"Fecha '{fecha_str}' inválida. Debe usar el formato dd-mm-yyyy (ej: 23-09-2020)."
        ) from e

    # Validación estricta para asegurar dos dígitos en día/mes y cuatro en año
    if fecha_dt.strftime("%d-%m-%Y") != fecha_limpia:
        raise ValueError(
            f"Fecha '{fecha_str}' debe respetar estrictamente dd-mm-yyyy (ej: 05-03-2024)."
        )

    fecha_ddmmyyyy = fecha_dt.strftime("%d-%m-%Y")
    fecha_iso = fecha_dt.strftime("%Y-%m-%d")
    return codigo_limpio, fecha_ddmmyyyy, fecha_iso


# ==============================================================================
# ÍTEM 3: Consulta local en SQLite
# ==============================================================================
def buscar_en_bd(codigo: str, fecha_iso: str) -> dict | None:
    """Busca un indicador por código y fecha (YYYY-MM-DD) en SQLite."""
    conn = None
    try:
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT codigo, nombre, unidad_medida, fecha, valor
            FROM indicadores
            WHERE codigo = ? AND fecha = ?
            """,
            (codigo, fecha_iso),
        )
        fila = cursor.fetchone()
        if fila:
            return dict(fila)
        return None
    except sqlite3.Error as e:
        print(f"[Error BD] Fallo al consultar la base de datos: {e}")
        return None
    finally:
        if conn:
            conn.close()


# ==============================================================================
# ÍTEMS 4 y 5: Consumo de la API REST findic.cl, parseo y manejo de serie vacía
# ==============================================================================
def consultar_api(codigo: str, fecha_ddmmyyyy: str) -> dict | None:
    """
    Consulta https://findic.cl/api/{codigo}/{dd-mm-yyyy}.
    Retorna un diccionario con los datos o None si no hay registro o falla la red.
    """
    url = f"{BASE_URL}/{codigo}/{fecha_ddmmyyyy}"
    try:
        with requests.Session() as session:
            respuesta = session.get(url, headers=HEADERS, timeout=TIMEOUT)
            respuesta.raise_for_status()
            datos = respuesta.json()
    except requests.RequestException as e:
        print(f"[Error API] No se pudo conectar con findic.cl: {e}")
        return None
    except ValueError as e:
        print(f"[Error JSON] La respuesta de la API no es un JSON válido: {e}")
        return None

    serie = datos.get("serie", [])
    if not serie:
        print(
            f"[Aviso] No existe registro para '{codigo}' en la fecha {fecha_ddmmyyyy} "
            "(posible fin de semana, feriado o día sin publicación)."
        )
        return None

    primer_registro = serie[0]
    return {
        "codigo": datos.get("codigo", codigo),
        "nombre": datos.get("nombre", ""),
        "unidad_medida": datos.get("unidad_medida", ""),
        "fecha": primer_registro["fecha"],
        "valor": float(primer_registro["valor"]),
    }


# ==============================================================================
# ÍTEM 6: Persistencia de registros en SQLite
# ==============================================================================
def guardar_en_bd(registro: dict) -> bool:
    """Inserta un registro en SQLite ignorando duplicados por (codigo, fecha)."""
    conn = None
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR IGNORE INTO indicadores (codigo, nombre, unidad_medida, fecha, valor)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                registro["codigo"],
                registro["nombre"],
                registro["unidad_medida"],
                registro["fecha"],
                registro["valor"],
            ),
        )
        conn.commit()
        return cursor.rowcount > 0
    except sqlite3.Error as e:
        print(f"[Error BD] No se pudo guardar el registro: {e}")
        return False
    finally:
        if conn:
            conn.close()


# ==============================================================================
# ÍTEM 7: Flujo principal Cache-Aside (BD primero, luego API)
# ==============================================================================
def obtener_indicador(codigo: str, fecha_str: str) -> dict | None:
    """
    Ejecuta el patrón Cache-Aside:
    1. Valida parámetros.
    2. Busca primero en SQLite.
    3. Si no existe, consulta la API, guarda en SQLite y retorna con el origen.
    """
    try:
        codigo_limpio, fecha_ddmmyyyy, fecha_iso = validar_parametros(codigo, fecha_str)
    except ValueError as e:
        print(f"[Error Validación] {e}")
        return None

    # 1. Consultar caché local (SQLite)
    registro_bd = buscar_en_bd(codigo_limpio, fecha_iso)
    if registro_bd:
        registro_bd["origen"] = "Base de Datos"
        return registro_bd

    # 2. Si no está en caché, consultar API REST
    registro_api = consultar_api(codigo_limpio, fecha_ddmmyyyy)
    if registro_api:
        guardar_en_bd(registro_api)
        registro_api["origen"] = "API REST"
        return registro_api

    return None


# ==============================================================================
# ÍTEM 8: Carga del último mes de un indicador (31 registros en una transacción)
# ==============================================================================
def cargar_ultimo_mes(codigo: str) -> int:
    """
    Consume https://findic.cl/api/{codigo} e inserta todos los registros
    en una única transacción. Retorna la cantidad de registros nuevos insertados.
    """
    try:
        codigo_limpio = validar_codigo(codigo)
    except ValueError as e:
        print(f"[Error Validación] {e}")
        return 0

    url = f"{BASE_URL}/{codigo_limpio}"
    try:
        with requests.Session() as session:
            respuesta = session.get(url, headers=HEADERS, timeout=TIMEOUT)
            respuesta.raise_for_status()
            datos = respuesta.json()
    except requests.RequestException as e:
        print(f"[Error API] No se pudo obtener la serie mensual: {e}")
        return 0
    except ValueError as e:
        print(f"[Error JSON] Respuesta inválida de la API: {e}")
        return 0

    serie = datos.get("serie", [])
    if not serie:
        print(f"[Aviso] La API no devolvió registros para '{codigo_limpio}'.")
        return 0

    nombre = datos.get("nombre", "")
    unidad_medida = datos.get("unidad_medida", "")

    conn = None
    nuevos_insertados = 0
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()

        # Inserción iterativa dentro de una única transacción
        for item in serie:
            cursor.execute(
                """
                INSERT OR IGNORE INTO indicadores (codigo, nombre, unidad_medida, fecha, valor)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    codigo_limpio,
                    nombre,
                    unidad_medida,
                    item["fecha"],
                    float(item["valor"]),
                ),
            )
            nuevos_insertados += cursor.rowcount

        conn.commit()
        print(
            f"[Éxito] Se procesaron {len(serie)} registros de '{codigo_limpio}'. "
            f"Nuevos insertados en BD: {nuevos_insertados}."
        )
        return nuevos_insertados
    except sqlite3.Error as e:
        if conn:
            conn.rollback()
        print(f"[Error BD] Fallo durante la carga masiva: {e}")
        return 0
    finally:
        if conn:
            conn.close()


# ==============================================================================
# ÍTEM 10 (soporte): Reporte e historial desde SQLite con MIN, MAX, AVG
# ==============================================================================
def ver_historial_y_estadisticas(codigo: str) -> None:
    """Muestra el historial ordenado por fecha descendente y estadísticas SQL."""
    try:
        codigo_limpio = validar_codigo(codigo)
    except ValueError as e:
        print(f"[Error Validación] {e}")
        return

    conn = None
    try:
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT fecha, valor, nombre, unidad_medida
            FROM indicadores
            WHERE codigo = ?
            ORDER BY fecha DESC
            """,
            (codigo_limpio,),
        )
        registros = cursor.fetchall()

        if not registros:
            print(f"[Aviso] No hay registros almacenados en SQLite para '{codigo_limpio}'.")
            return

        cursor.execute(
            """
            SELECT COUNT(*) AS total, MIN(valor) AS minimo, MAX(valor) AS maximo, AVG(valor) AS promedio
            FROM indicadores
            WHERE codigo = ?
            """,
            (codigo_limpio,),
        )
        stats = cursor.fetchone()

        nombre = registros[0]["nombre"]
        unidad = registros[0]["unidad_medida"]

        print(f"\n--- Historial en SQLite: {nombre} ({codigo_limpio}) ---")
        print(f"Unidad de medida: {unidad}")
        print(f"{'Fecha':<14} | {'Valor':>15}")
        print("-" * 32)
        for fila in registros:
            print(f"{fila['fecha']:<14} | {fila['valor']:>15,.2f}")

        print("-" * 32)
        print(f"Registros guardados : {stats['total']}")
        print(f"Valor Mínimo (MIN)  : {stats['minimo']:,.2f}")
        print(f"Valor Máximo (MAX)  : {stats['maximo']:,.2f}")
        print(f"Promedio (AVG)      : {stats['promedio']:,.2f}")
    except sqlite3.Error as e:
        print(f"[Error BD] No se pudo generar el reporte: {e}")
    finally:
        if conn:
            conn.close()


# ==============================================================================
# ÍTEM 10: Menú interactivo CLI
# ==============================================================================
def mostrar_menu() -> None:
    print("\n==============================================")
    print("  SISTEMA DE INDICADORES ECONÓMICOS (CHILE)")
    print("==============================================")
    print("1. Consultar indicador por fecha (Cache-Aside)")
    print("2. Precargar últimos 31 días de un indicador")
    print("3. Ver historial guardado y estadísticas (SQL)")
    print("4. Salir")
    print("----------------------------------------------")


def main() -> None:
    try:
        inicializar_bd()
    except sqlite3.Error:
        print("No se puede iniciar la aplicación sin acceso a la base de datos.")
        return

    while True:
        mostrar_menu()
        opcion = input("Seleccione una opción (1-4): ").strip()

        if opcion == "1":
            print(f"Códigos válidos: {', '.join(sorted(CODIGOS_VALIDOS))}")
            codigo = input("Ingrese el código del indicador (ej: uf, dolar): ")
            fecha = input("Ingrese la fecha (dd-mm-yyyy, ej: 23-09-2020): ")

            resultado = obtener_indicador(codigo, fecha)
            if resultado:
                print("\n--- Resultado de la Consulta ---")
                print(f"Indicador : {resultado['nombre']} ({resultado['codigo']})")
                print(f"Fecha     : {resultado['fecha']}")
                print(f"Valor     : {resultado['valor']:,.2f} {resultado['unidad_medida']}")
                print(f"Origen    : {resultado['origen']}")

        elif opcion == "2":
            print(f"Códigos válidos: {', '.join(sorted(CODIGOS_VALIDOS))}")
            codigo = input("Ingrese el código del indicador a precargar: ")
            cargar_ultimo_mes(codigo)

        elif opcion == "3":
            print(f"Códigos válidos: {', '.join(sorted(CODIGOS_VALIDOS))}")
            codigo = input("Ingrese el código del indicador para ver historial: ")
            ver_historial_y_estadisticas(codigo)

        elif opcion == "4":
            print("Saliendo del sistema. ¡Hasta pronto!")
            break

        else:
            print("[Error] Opción inválida. Por favor ingrese un número del 1 al 4.")


if __name__ == "__main__":
    main()